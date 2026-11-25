from io import StringIO

import pytest
from django.core.management import call_command

from apps.access_control.models import EmployeeRole, Permission, Role
from apps.accounts.models import EmployeeProfile, User
from apps.organizations.services import create_organization_with_defaults


def _store() -> None:
    create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


@pytest.mark.django_db
def test_bootstrap_owner_is_idempotent_and_grants_full_catalog() -> None:
    _store()
    first_output = StringIO()
    second_output = StringIO()
    sync_output = StringIO()

    call_command(
        "bootstrap_owner",
        phone_number="+963944777001",
        full_name="Royal Owner",
        stdout=first_output,
    )
    role = Role.objects.get()
    role.name_ar = "المالك"
    role.name_en = "Owner"
    role.full_clean()
    role.save()
    call_command(
        "bootstrap_owner",
        phone_number="+963944777001",
        full_name="Royal Owner",
        stdout=second_output,
    )
    role.role_permissions.filter(permission__code="catalog.manage").delete()
    call_command(
        "bootstrap_owner",
        phone_number="+963944777001",
        full_name="Royal Owner",
        sync_permissions=True,
        stdout=sync_output,
    )

    assert User.objects.count() == 1
    assert EmployeeProfile.objects.count() == 1
    assert Role.objects.count() == 1
    assert EmployeeRole.objects.count() == 1
    assert role.role_permissions.count() == Permission.objects.filter(is_active=True).count()
    assert "Owner bootstrapped" in first_output.getvalue()
    assert "Owner already bootstrapped" in second_output.getvalue()
    assert "Owner permissions synchronized" in sync_output.getvalue()
