from datetime import timedelta
from io import StringIO

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.utils import timezone

from apps.access_control.catalog import PERMISSION_CATALOG
from apps.access_control.models import EmployeeRole, Permission, RolePermission
from apps.access_control.services import (
    assign_role,
    create_role,
    deactivate_role,
    employee_has_permission,
    get_effective_permission_codes,
    revoke_role_assignment,
    set_role_permissions,
)
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.organizations.models import Organization
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _store(slug: str) -> OrganizationSetup:
    return create_organization_with_defaults(
        organization_name_ar=f"متجر {slug}",
        organization_name_en=f"Store {slug}",
        organization_slug=slug,
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


def _employee(
    store: OrganizationSetup,
    *,
    sequence: int,
) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number=f"+96394430{sequence:04d}",
        full_name=f"Employee {sequence}",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code=f"EMP-{sequence:04d}",
    )


def _seed_permissions() -> None:
    call_command("seed_permissions", stdout=StringIO())


@pytest.mark.django_db
def test_permission_seed_is_idempotent() -> None:
    _seed_permissions()
    _seed_permissions()

    assert Permission.objects.count() == len(PERMISSION_CATALOG)
    assert Permission.objects.get(code="roles.manage").is_active


@pytest.mark.django_db
def test_dynamic_role_grants_effective_permissions() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, sequence=1)
    role = create_role(
        organization=store.organization,
        name_ar="مسؤول المنتجات",
        name_en="Product operator",
        permission_codes=("products.view", "products.update"),
    )

    assignment = assign_role(employee=employee, role=role, assigned_by=employee.user)

    assert assignment.is_active
    assert get_effective_permission_codes(employee) == {
        "products.update",
        "products.view",
    }
    assert employee_has_permission(employee, " PRODUCTS.UPDATE ")
    assert not employee_has_permission(employee, "products.change_price")


@pytest.mark.django_db
def test_role_assignment_rejects_cross_organization_access() -> None:
    _seed_permissions()
    first_store = _store("first-store")
    second_store = _store("second-store")
    employee = _employee(first_store, sequence=1)
    role = create_role(
        organization=second_store.organization,
        name_ar="موظف",
        name_en="Employee",
        permission_codes=("products.view",),
    )

    with pytest.raises(ValidationError, match="same organization"):
        assign_role(employee=employee, role=role)

    assert not EmployeeRole.objects.exists()


@pytest.mark.django_db
def test_expired_and_inactive_assignments_grant_nothing() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, sequence=1)
    role = create_role(
        organization=store.organization,
        name_ar="مشاهد التقارير",
        name_en="Report viewer",
        permission_codes=("reports.view_sales",),
    )
    assignment = assign_role(
        employee=employee,
        role=role,
        expires_at=timezone.now() + timedelta(hours=1),
    )

    assert not get_effective_permission_codes(
        employee,
        at=timezone.now() + timedelta(hours=2),
    )
    assignment.is_active = False
    assignment.save(update_fields=("is_active", "updated_at"))
    assert not get_effective_permission_codes(employee)


@pytest.mark.django_db(transaction=True)
def test_cannot_revoke_last_roles_manager() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, sequence=1)
    role = create_role(
        organization=store.organization,
        name_ar="مدير الصلاحيات",
        name_en="Access manager",
        permission_codes=("roles.manage",),
    )
    assignment = assign_role(employee=employee, role=role)

    with pytest.raises(ValidationError, match="last active employee"):
        revoke_role_assignment(assignment)

    assignment.refresh_from_db()
    assert assignment.is_active


@pytest.mark.django_db
def test_manager_can_be_revoked_when_another_manager_remains() -> None:
    _seed_permissions()
    store = _store("royal-market")
    first_employee = _employee(store, sequence=1)
    second_employee = _employee(store, sequence=2)
    role = create_role(
        organization=store.organization,
        name_ar="مدير الصلاحيات",
        name_en="Access manager",
        permission_codes=("roles.manage",),
    )
    first_assignment = assign_role(employee=first_employee, role=role)
    assign_role(employee=second_employee, role=role)

    revoke_role_assignment(first_assignment)

    first_assignment.refresh_from_db()
    assert not first_assignment.is_active
    assert employee_has_permission(second_employee, "roles.manage")


@pytest.mark.django_db(transaction=True)
def test_cannot_remove_manage_permission_from_last_manager_role() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, sequence=1)
    role = create_role(
        organization=store.organization,
        name_ar="مدير الصلاحيات",
        name_en="Access manager",
        permission_codes=("roles.manage", "roles.view"),
    )
    assign_role(employee=employee, role=role)

    with pytest.raises(ValidationError, match="last active employee"):
        set_role_permissions(role, ("roles.view",))

    assert RolePermission.objects.filter(
        role=role,
        permission__code="roles.manage",
    ).exists()


@pytest.mark.django_db(transaction=True)
def test_cannot_deactivate_last_manager_role() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, sequence=1)
    role = create_role(
        organization=store.organization,
        name_ar="مدير الصلاحيات",
        name_en="Access manager",
        permission_codes=("roles.manage",),
    )
    assign_role(employee=employee, role=role)

    with pytest.raises(ValidationError, match="last active employee"):
        deactivate_role(role)

    role.refresh_from_db()
    assert role.is_active


@pytest.mark.django_db
def test_same_role_names_are_allowed_in_different_organizations() -> None:
    first_store = _store("first-store")
    second_store = _store("second-store")

    first = create_role(
        organization=first_store.organization,
        name_ar="موظف",
        name_en="Employee",
    )
    second = create_role(
        organization=second_store.organization,
        name_ar="موظف",
        name_en="Employee",
    )

    assert first.organization != second.organization
    assert Organization.objects.count() == 2
