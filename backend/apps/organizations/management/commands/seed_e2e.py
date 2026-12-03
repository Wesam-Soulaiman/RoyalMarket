from argparse import ArgumentParser
from decimal import Decimal
from io import StringIO
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.access_control.models import Permission, Role
from apps.access_control.services import (
    activate_role,
    assign_role,
    create_role,
    set_role_permissions,
)
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile, get_or_create_customer_profile
from apps.inventory.models import InventoryBalance
from apps.inventory.services import adjust_on_hand
from apps.orders.models import DeliveryZone
from apps.orders.services import upsert_customer_address
from apps.organizations.models import Branch, Organization

E2E_CUSTOMER_PHONE = "+963944000901"
E2E_ADMIN_PHONE = "+963944000902"
E2E_DRIVER_PHONE = "+963944000903"
E2E_ADMIN_CODE = "E2E-ADMIN"
E2E_DRIVER_CODE = "E2E-DRIVER"
E2E_ACCESS_ROLE_NAME_EN = "E2E Access Management"
E2E_DRIVER_PERMISSIONS = (
    "delivery.view_assigned",
    "delivery.update_status",
    "delivery.collect",
)
E2E_ACCESS_ROLE_PERMISSIONS = ("catalog.view",)


class Command(BaseCommand):
    help = "Prepare dedicated local accounts and reference data for Playwright E2E tests."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")
        parser.add_argument("--password", required=True)

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.E2E_SEED_ENABLED:
            raise CommandError(
                "E2E seeding is disabled. Set E2E_SEED_ENABLED=true only in an isolated "
                "development or test environment."
            )

        password = str(options["password"])
        if len(password) < 12:
            raise CommandError("The E2E password must contain at least 12 characters.")

        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(
            slug=organization_slug,
            is_active=True,
        ).first()
        if organization is None:
            raise CommandError(
                f"Active organization '{organization_slug}' does not exist. "
                "Run bootstrap_store first."
            )
        branch = (
            Branch.objects.filter(
                organization=organization,
                is_active=True,
            )
            .order_by("-is_default", "id")
            .first()
        )
        if branch is None:
            raise CommandError("The organization needs an active branch.")

        call_command("seed_permissions", stdout=StringIO())
        admin_user, admin_user_created = _ensure_test_user(
            phone_number=E2E_ADMIN_PHONE,
            full_name="مدير اختبار E2E",
            password=password,
        )
        admin, admin_created = _ensure_employee(
            user=admin_user,
            organization=organization,
            branch=branch,
            employee_code=E2E_ADMIN_CODE,
            job_title_ar="مدير اختبار آلي",
            job_title_en="E2E test administrator",
        )
        permission_codes = tuple(
            Permission.objects.filter(is_active=True)
            .order_by("code")
            .values_list("code", flat=True)
        )
        admin_role, admin_role_created = _ensure_role(
            organization=organization,
            name_ar="مدير اختبار E2E",
            name_en="E2E Administrator",
            permission_codes=permission_codes,
        )
        assign_role(employee=admin, role=admin_role)

        # This creates the delivery zone, exchange rate, catalog, and stocked variants
        # through the same safe seeders used by the application demo data.
        call_command(
            "seed_orders",
            organization_slug=organization_slug,
            stdout=StringIO(),
        )
        call_command(
            "seed_promotions",
            organization_slug=organization_slug,
            stdout=StringIO(),
        )
        call_command(
            "seed_banners",
            organization_slug=organization_slug,
            stdout=StringIO(),
        )
        call_command(
            "seed_pos",
            organization_slug=organization_slug,
            stdout=StringIO(),
        )
        inventory_adjustments = 0
        balances = InventoryBalance.objects.filter(
            organization=organization,
            warehouse__is_active=True,
            variant__is_active=True,
            variant__product__is_active=True,
        ).order_by("variant__product__sort_order", "variant__sort_order", "id")
        for balance in balances:
            if balance.available >= Decimal("50.000"):
                continue
            adjust_on_hand(
                balance,
                new_on_hand=balance.reserved + Decimal("100.000"),
                reason="E2E test stock threshold",
                performed_by=admin,
            )
            inventory_adjustments += 1

        customer_user, customer_user_created = _ensure_test_user(
            phone_number=E2E_CUSTOMER_PHONE,
            full_name="زبون اختبار E2E",
            password=password,
        )
        customer, customer_created = get_or_create_customer_profile(
            user=customer_user,
            organization=organization,
        )
        zone = (
            DeliveryZone.objects.filter(organization=organization, is_active=True)
            .order_by("sort_order", "id")
            .first()
        )
        if zone is None:
            raise CommandError("The organization needs an active delivery zone.")
        address_created = not hasattr(customer, "address")
        upsert_customer_address(
            customer=customer,
            delivery_zone=zone,
            latitude=Decimal("34.802075"),
            longitude=Decimal("38.996815"),
            description="عنوان مخصص لاختبارات E2E الآلية",
            floor_or_landmark="قرب الفرع الرئيسي",
        )

        driver_user, driver_user_created = _ensure_test_user(
            phone_number=E2E_DRIVER_PHONE,
            full_name="سائق اختبار E2E",
            password=password,
        )
        driver, driver_created = _ensure_employee(
            user=driver_user,
            organization=organization,
            branch=branch,
            employee_code=E2E_DRIVER_CODE,
            job_title_ar="سائق اختبار آلي",
            job_title_en="E2E test driver",
        )
        driver_role, driver_role_created = _ensure_role(
            organization=organization,
            name_ar="سائق اختبار E2E",
            name_en="E2E Delivery Driver",
            permission_codes=E2E_DRIVER_PERMISSIONS,
        )
        assign_role(employee=driver, role=driver_role)

        _access_role, access_role_created = _ensure_role(
            organization=organization,
            name_ar="دور اختبار إدارة الصلاحيات",
            name_en=E2E_ACCESS_ROLE_NAME_EN,
            permission_codes=E2E_ACCESS_ROLE_PERMISSIONS,
        )

        users_created = sum((admin_user_created, customer_user_created, driver_user_created))
        profiles_created = sum((admin_created, customer_created, driver_created, address_created))
        roles_created = sum((admin_role_created, driver_role_created, access_role_created))
        self.stdout.write(
            self.style.SUCCESS(
                f"E2E seed complete for '{organization_slug}': "
                f"{users_created} users created, {profiles_created} profiles created, "
                f"{roles_created} roles created, "
                f"{inventory_adjustments} inventory balances replenished."
            )
        )


def _ensure_test_user(
    *,
    phone_number: str,
    full_name: str,
    password: str,
) -> tuple[User, bool]:
    user, created = User.objects.get_or_create(
        phone_number=phone_number,
        defaults={"full_name": full_name},
    )
    user.full_name = full_name
    user.is_active = True
    user.is_phone_verified = True
    user.preferred_language = User.Language.ARABIC
    user.set_password(password)
    user.full_clean(exclude=("password",))
    user.save(
        update_fields=(
            "full_name",
            "is_active",
            "is_phone_verified",
            "preferred_language",
            "password",
        )
    )
    return user, created


def _ensure_employee(
    *,
    user: User,
    organization: Organization,
    branch: Branch,
    employee_code: str,
    job_title_ar: str,
    job_title_en: str,
) -> tuple[EmployeeProfile, bool]:
    employee = EmployeeProfile.objects.filter(
        user=user,
        organization=organization,
    ).first()
    if employee is not None:
        changes: list[str] = []
        if not employee.is_active:
            employee.is_active = True
            changes.append("is_active")
        if employee.branch_id != branch.id:
            employee.branch = branch
            changes.append("branch")
        if changes:
            employee.save(update_fields=(*changes, "updated_at"))
        return employee, False
    return (
        create_employee_profile(
            user=user,
            organization=organization,
            branch=branch,
            employee_code=employee_code,
            job_title_ar=job_title_ar,
            job_title_en=job_title_en,
        ),
        True,
    )


def _ensure_role(
    *,
    organization: Organization,
    name_ar: str,
    name_en: str,
    permission_codes: tuple[str, ...],
) -> tuple[Role, bool]:
    role = Role.objects.filter(organization=organization, name_en=name_en).first()
    if role is None:
        return (
            create_role(
                organization=organization,
                name_ar=name_ar,
                name_en=name_en,
                permission_codes=permission_codes,
            ),
            True,
        )
    activate_role(role)
    set_role_permissions(role, permission_codes)
    return role, False
