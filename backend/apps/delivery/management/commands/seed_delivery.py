from argparse import ArgumentParser
from io import StringIO
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.access_control.models import Role
from apps.access_control.services import (
    assign_role,
    create_role,
    employee_has_permission,
    set_role_permissions,
)
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.delivery.models import DeliveryAssignment
from apps.delivery.services import assign_order_delivery
from apps.orders.models import Order
from apps.organizations.models import Branch, Organization

DRIVER_PERMISSION_CODES = (
    "delivery.view_assigned",
    "delivery.update_status",
    "delivery.collect",
)


class Command(BaseCommand):
    help = "Create a safe demo delivery driver and assigned ready order."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=organization_slug).first()
        if organization is None:
            raise CommandError(
                f"Organization '{organization_slug}' does not exist. Run bootstrap_store first."
            )
        permission_output = StringIO()
        call_command("seed_permissions", stdout=permission_output)
        branch = (
            Branch.objects.filter(organization=organization, is_active=True)
            .order_by("-is_default", "id")
            .first()
        )
        if branch is None:
            raise CommandError("The organization needs an active branch.")

        user, user_created = User.objects.get_or_create(
            phone_number="+963933000002",
            defaults={
                "full_name": "Demo Delivery Driver",
                "is_phone_verified": True,
                "is_active": True,
            },
        )
        user_changes: list[str] = []
        if not user.is_phone_verified:
            user.is_phone_verified = True
            user_changes.append("is_phone_verified")
        if not user.is_active:
            user.is_active = True
            user_changes.append("is_active")
        if user_changes:
            user.save(update_fields=tuple(user_changes))
        driver = EmployeeProfile.objects.filter(
            organization=organization,
            user=user,
        ).first()
        driver_created = False
        if driver is None:
            driver = create_employee_profile(
                user=user,
                organization=organization,
                branch=branch,
                employee_code="DRIVER-001",
                job_title_ar="موظف توصيل",
                job_title_en="Delivery driver",
            )
            driver_created = True

        role = Role.objects.filter(
            organization=organization,
            name_en="Delivery Driver",
        ).first()
        role_created = False
        if role is None:
            role = create_role(
                organization=organization,
                name_ar="موظف توصيل",
                name_en="Delivery Driver",
                permission_codes=DRIVER_PERMISSION_CODES,
            )
            role_created = True
        else:
            existing_codes = set(
                role.role_permissions.filter(permission__is_active=True).values_list(
                    "permission__code",
                    flat=True,
                )
            )
            set_role_permissions(role, existing_codes | set(DRIVER_PERMISSION_CODES))
        assign_role(employee=driver, role=role)

        prerequisite_output = StringIO()
        call_command(
            "seed_orders",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        has_demo_assignment = DeliveryAssignment.objects.filter(
            organization=organization,
            driver=driver,
        ).exists()
        order = None
        if not has_demo_assignment:
            order = (
                Order.objects.filter(
                    organization=organization,
                    status=Order.Status.READY,
                    delivery_assignment__isnull=True,
                )
                .order_by("ready_at", "id")
                .first()
            )
        assignment_created = False
        if order is not None:
            actor = next(
                (
                    employee
                    for employee in EmployeeProfile.objects.filter(
                        organization=organization,
                        is_active=True,
                        user__is_active=True,
                    )
                    .select_related("user")
                    .order_by("employee_code", "id")
                    if employee_has_permission(employee, "orders.assign_delivery")
                ),
                driver,
            )
            assign_order_delivery(order, driver=driver, performed_by=actor)
            assignment_created = True

        self.stdout.write(
            self.style.SUCCESS(
                f"Delivery seed complete for '{organization_slug}': "
                f"{int(user_created or driver_created)} drivers created, "
                f"{int(role_created)} roles created, "
                f"{int(assignment_created)} ready orders assigned, "
                f"{DeliveryAssignment.objects.filter(organization=organization).count()} "
                f"assignments available."
            )
        )
