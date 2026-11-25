from typing import Any

from django.core.management import CommandError, call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.access_control.models import EmployeeRole, Permission, Role
from apps.access_control.services import (
    activate_role,
    assign_role,
    create_role,
    set_role_permissions,
)
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.accounts.validators import normalize_phone_number, phone_number_validator
from apps.organizations.models import Branch, Organization


class Command(BaseCommand):
    help = "Create the first full-access owner employee for an organization."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--phone-number", required=True)
        parser.add_argument("--full-name", default="System Owner")
        parser.add_argument("--employee-code", default="OWNER-001")
        parser.add_argument("--organization-slug", default="royal-market")
        parser.add_argument("--sync-permissions", action="store_true")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        phone_number = normalize_phone_number(str(options["phone_number"]))
        phone_number_validator(phone_number)
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = (
            Organization.objects.select_for_update()
            .filter(
                slug=organization_slug,
                is_active=True,
            )
            .first()
        )
        if organization is None:
            raise CommandError(f"Active organization not found: {organization_slug}")

        call_command("seed_permissions", stdout=self.stdout)
        user, user_created = User.objects.get_or_create(
            phone_number=phone_number,
            defaults={"full_name": str(options["full_name"]).strip()},
        )
        if not user_created and not user.full_name.strip():
            user.full_name = str(options["full_name"]).strip()
            user.save(update_fields=("full_name",))

        employee = EmployeeProfile.objects.filter(
            organization=organization,
            user=user,
        ).first()
        if employee is None:
            default_branch = Branch.objects.filter(
                organization=organization,
                is_default=True,
                is_active=True,
            ).first()
            if default_branch is None:
                raise CommandError("The organization has no active default branch.")
            employee = create_employee_profile(
                user=user,
                organization=organization,
                branch=default_branch,
                employee_code=str(options["employee_code"]),
                job_title_ar="مالك النظام",
                job_title_en="System Owner",
            )

        existing_manager_assignment = (
            EmployeeRole.objects.filter(
                organization=organization,
                employee=employee,
                employee__is_active=True,
                role__is_active=True,
                is_active=True,
                role__role_permissions__permission__code="roles.manage",
                role__role_permissions__permission__is_active=True,
            )
            .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
            .first()
        )
        if existing_manager_assignment is not None:
            if bool(options["sync_permissions"]):
                permission_codes = list(
                    Permission.objects.filter(is_active=True)
                    .order_by("code")
                    .values_list("code", flat=True)
                )
                set_role_permissions(
                    existing_manager_assignment.role,
                    permission_codes,
                )
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Owner permissions synchronized: {len(permission_codes)} permissions."
                    )
                )
                return
            self.stdout.write(
                self.style.WARNING(
                    f"Owner already bootstrapped: {employee.employee_code} "
                    f"with role {existing_manager_assignment.role.name_en}."
                )
            )
            return

        permission_codes = list(
            Permission.objects.filter(is_active=True)
            .order_by("code")
            .values_list("code", flat=True)
        )
        if not permission_codes:
            raise CommandError("The permission catalog is empty.")

        owner_role = (
            Role.objects.filter(organization=organization)
            .filter(Q(name_ar="مالك النظام") | Q(name_en="System Owner"))
            .first()
        )
        if owner_role is None:
            owner_role = create_role(
                organization=organization,
                name_ar="مالك النظام",
                name_en="System Owner",
                description_ar="دور التهيئة الأولي بكامل صلاحيات النظام",
                description_en="Initial bootstrap role with full system access",
                permission_codes=permission_codes,
            )
        else:
            activate_role(owner_role)
            set_role_permissions(owner_role, permission_codes)

        assign_role(employee=employee, role=owner_role)
        self.stdout.write(
            self.style.SUCCESS(
                f"Owner bootstrapped: {employee.employee_code} with "
                f"{len(permission_codes)} permissions."
            )
        )
