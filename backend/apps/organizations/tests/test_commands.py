from io import StringIO

import pytest
from django.core.management import call_command

from apps.access_control.models import EmployeeRole, Role
from apps.accounts.models import CustomerProfile, EmployeeProfile, User
from apps.inventory.models import StockMovement
from apps.orders.models import CustomerAddress
from apps.organizations.management.commands.seed_e2e import (
    E2E_ACCESS_ROLE_NAME_EN,
    E2E_ADMIN_CODE,
    E2E_ADMIN_PHONE,
    E2E_CUSTOMER_PHONE,
    E2E_DRIVER_CODE,
    E2E_DRIVER_PHONE,
)
from apps.organizations.models import Branch, Organization, Warehouse


@pytest.mark.django_db
def test_bootstrap_store_is_idempotent() -> None:
    first_output = StringIO()
    second_output = StringIO()

    call_command("bootstrap_store", stdout=first_output)
    call_command("bootstrap_store", stdout=second_output)

    assert Organization.objects.count() == 1
    assert Branch.objects.count() == 1
    assert Warehouse.objects.count() == 1
    assert Organization.objects.get().slug == "royal-market"
    assert Branch.objects.get().is_default
    assert Warehouse.objects.get().is_default
    assert "Store created" in first_output.getvalue()
    assert "Store already exists" in second_output.getvalue()


@pytest.mark.django_db
def test_e2e_seeder_is_idempotent_and_prepares_dedicated_accounts() -> None:
    password = "RoyalMarket-E2E#2026"
    call_command("bootstrap_store", stdout=StringIO())

    call_command("seed_e2e", password=password, stdout=StringIO())
    first_counts = (
        User.objects.filter(
            phone_number__in=(E2E_CUSTOMER_PHONE, E2E_ADMIN_PHONE, E2E_DRIVER_PHONE)
        ).count(),
        CustomerProfile.objects.count(),
        EmployeeProfile.objects.filter(employee_code__in=(E2E_ADMIN_CODE, E2E_DRIVER_CODE)).count(),
        Role.objects.filter(
            name_en__in=("E2E Administrator", "E2E Delivery Driver", E2E_ACCESS_ROLE_NAME_EN)
        ).count(),
        CustomerAddress.objects.filter(customer__user__phone_number=E2E_CUSTOMER_PHONE).count(),
        StockMovement.objects.filter(movement_type=StockMovement.Type.ADMIN_ADJUSTMENT).count(),
    )

    call_command("seed_e2e", password=password, stdout=StringIO())
    second_counts = (
        User.objects.filter(
            phone_number__in=(E2E_CUSTOMER_PHONE, E2E_ADMIN_PHONE, E2E_DRIVER_PHONE)
        ).count(),
        CustomerProfile.objects.count(),
        EmployeeProfile.objects.filter(employee_code__in=(E2E_ADMIN_CODE, E2E_DRIVER_CODE)).count(),
        Role.objects.filter(
            name_en__in=("E2E Administrator", "E2E Delivery Driver", E2E_ACCESS_ROLE_NAME_EN)
        ).count(),
        CustomerAddress.objects.filter(customer__user__phone_number=E2E_CUSTOMER_PHONE).count(),
        StockMovement.objects.filter(movement_type=StockMovement.Type.ADMIN_ADJUSTMENT).count(),
    )

    assert first_counts == second_counts
    assert first_counts[0] == 3
    assert first_counts[2:5] == (2, 3, 1)
    assert first_counts[5] > 0
    for phone_number in (E2E_CUSTOMER_PHONE, E2E_ADMIN_PHONE, E2E_DRIVER_PHONE):
        user = User.objects.get(phone_number=phone_number)
        assert user.is_active
        assert user.is_phone_verified
        assert user.check_password(password)
    assert EmployeeRole.objects.filter(
        employee__employee_code=E2E_ADMIN_CODE,
        role__role_permissions__permission__code="orders.accept",
        is_active=True,
    ).exists()
    assert Role.objects.filter(
        name_en=E2E_ACCESS_ROLE_NAME_EN,
        role_permissions__permission__code="catalog.view",
        is_active=True,
    ).exists()
    assert EmployeeRole.objects.filter(
        employee__employee_code=E2E_DRIVER_CODE,
        role__role_permissions__permission__code="delivery.collect",
        is_active=True,
    ).exists()
