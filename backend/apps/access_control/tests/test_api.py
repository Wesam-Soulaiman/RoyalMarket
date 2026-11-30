import json
from io import StringIO
from uuid import UUID, uuid4

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.access_control.models import EmployeeRole, Role
from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_event
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults

MANAGER_PERMISSIONS = (
    "audit.view",
    "employees.assign_roles",
    "employees.manage",
    "employees.view",
    "roles.manage",
    "roles.view",
)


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
    sequence: int,
) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number=f"+96396610{sequence:04d}",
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


def _manager(store: OrganizationSetup, sequence: int = 1) -> tuple[EmployeeProfile, Role]:
    employee = _employee(store, sequence)
    role = create_role(
        organization=store.organization,
        name_ar="مدير النظام",
        name_en="System manager",
        permission_codes=MANAGER_PERMISSIONS,
    )
    assign_role(employee=employee, role=role)
    return employee, role


def _json_request(
    client: Client,
    method: str,
    url: str,
    data: dict[str, object],
    **headers: str,
) -> object:
    request_method = getattr(client, method)
    return request_method(
        url,
        data=json.dumps(data),
        content_type="application/json",
        **headers,
    )


@pytest.mark.django_db
def test_access_api_requires_authentication_and_active_membership() -> None:
    _seed_permissions()
    first_store = _store("first-store")
    second_store = _store("second-store")
    manager, _role = _manager(first_store)
    url = reverse(
        "access-control-api:role-list",
        kwargs={"organization_id": first_store.organization.id},
    )
    second_url = reverse(
        "access-control-api:role-list",
        kwargs={"organization_id": second_store.organization.id},
    )
    client = Client()

    assert client.get(url).status_code == 403

    client.force_login(manager.user)
    assert client.get(second_url).status_code == 403
    assert client.get(url).status_code == 200


@pytest.mark.django_db
def test_current_user_returns_trusted_employee_membership_and_permissions() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager, _role = _manager(store)
    client = Client()
    client.force_login(manager.user)

    response = client.get(reverse("accounts-api:me"))

    assert response.status_code == 200
    membership = response.json()["employee_memberships"][0]
    assert membership["employee_id"] == str(manager.id)
    assert membership["organization"]["id"] == str(store.organization.id)
    assert membership["organization"]["slug"] == "royal-market"
    assert membership["permission_codes"] == sorted(MANAGER_PERMISSIONS)


@pytest.mark.django_db
def test_unsafe_access_api_requires_csrf_for_browser_session() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager, _role = _manager(store)
    client = Client(enforce_csrf_checks=True)
    client.force_login(manager.user)
    url = reverse(
        "access-control-api:role-list",
        kwargs={"organization_id": store.organization.id},
    )

    response = _json_request(
        client,
        "post",
        url,
        {"name_ar": "موظف", "name_en": "Employee"},
    )

    assert response.status_code == 403  # type: ignore[attr-defined]
    assert not Role.objects.filter(organization=store.organization, name_en="Employee").exists()


@pytest.mark.django_db
def test_access_api_checks_permission_codes_not_role_names() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, 1)
    misleading_role = create_role(
        organization=store.organization,
        name_ar="مدير النظام",
        name_en="System manager",
        permission_codes=("products.view",),
    )
    assign_role(employee=employee, role=misleading_role)
    client = Client()
    client.force_login(employee.user)
    url = reverse(
        "access-control-api:role-list",
        kwargs={"organization_id": store.organization.id},
    )

    assert client.get(url).status_code == 403


@pytest.mark.django_db
def test_role_api_manages_role_lifecycle_and_audits_request() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager, _manager_role = _manager(store)
    client = Client()
    client.force_login(manager.user)
    request_id = uuid4()
    list_url = reverse(
        "access-control-api:role-list",
        kwargs={"organization_id": store.organization.id},
    )

    create_response = _json_request(
        client,
        "post",
        list_url,
        {
            "name_ar": "مسؤول المنتجات",
            "name_en": "Product operator",
            "permission_codes": ["products.view"],
        },
        HTTP_X_REQUEST_ID=str(request_id),
    )

    assert create_response.status_code == 201  # type: ignore[attr-defined]
    role_id = UUID(create_response.json()["id"])  # type: ignore[attr-defined]
    assert client.get(list_url).json()["count"] == 2

    detail_url = reverse(
        "access-control-api:role-detail",
        kwargs={"organization_id": store.organization.id, "role_id": role_id},
    )
    patch_response = _json_request(
        client,
        "patch",
        detail_url,
        {"name_en": "Catalog operator"},
    )
    assert patch_response.status_code == 200  # type: ignore[attr-defined]
    assert patch_response.json()["name_en"] == "Catalog operator"  # type: ignore[attr-defined]

    permissions_url = reverse(
        "access-control-api:role-permissions",
        kwargs={"organization_id": store.organization.id, "role_id": role_id},
    )
    permissions_response = _json_request(
        client,
        "put",
        permissions_url,
        {"permission_codes": ["products.update", "products.view"]},
    )
    assert permissions_response.status_code == 200  # type: ignore[attr-defined]
    assert permissions_response.json()["permission_codes"] == [  # type: ignore[attr-defined]
        "products.update",
        "products.view",
    ]

    status_url = reverse(
        "access-control-api:role-status",
        kwargs={"organization_id": store.organization.id, "role_id": role_id},
    )
    status_response = _json_request(client, "put", status_url, {"is_active": False})
    assert status_response.status_code == 200  # type: ignore[attr-defined]
    assert status_response.json()["is_active"] is False  # type: ignore[attr-defined]

    assert AuditLog.objects.filter(
        organization=store.organization,
        actor=manager,
        resource_id=str(role_id),
        action="access.role.created",
        request_id=request_id,
    ).exists()


@pytest.mark.django_db
def test_employee_role_api_assigns_and_revokes_tenant_role() -> None:
    _seed_permissions()
    store = _store("royal-market")
    other_store = _store("other-store")
    manager, _manager_role = _manager(store)
    worker = _employee(store, 2)
    role = create_role(
        organization=store.organization,
        name_ar="موظف المنتجات",
        name_en="Product employee",
        permission_codes=("products.view",),
    )
    foreign_role = create_role(
        organization=other_store.organization,
        name_ar="دور خارجي",
        name_en="Foreign role",
    )
    client = Client()
    client.force_login(manager.user)
    list_url = reverse(
        "access-control-api:employee-role-list",
        kwargs={
            "organization_id": store.organization.id,
            "employee_id": worker.id,
        },
    )

    foreign_response = _json_request(
        client,
        "post",
        list_url,
        {"role_id": str(foreign_role.id)},
    )
    assert foreign_response.status_code == 404  # type: ignore[attr-defined]

    response = _json_request(
        client,
        "post",
        list_url,
        {"role_id": str(role.id)},
    )
    assert response.status_code == 201  # type: ignore[attr-defined]
    assignment_id = UUID(response.json()["id"])  # type: ignore[attr-defined]
    assert response.json()["role"] == str(role.id)  # type: ignore[attr-defined]

    detail_url = reverse(
        "access-control-api:employee-role-detail",
        kwargs={
            "organization_id": store.organization.id,
            "employee_id": worker.id,
            "assignment_id": assignment_id,
        },
    )
    assert client.delete(detail_url).status_code == 204
    assert not EmployeeRole.objects.get(id=assignment_id).is_active
    assert AuditLog.objects.filter(
        actor=manager,
        resource_id=str(assignment_id),
        action="access.employee_role.revoked",
    ).exists()


@pytest.mark.django_db
def test_employee_api_creates_updates_and_changes_status() -> None:
    _seed_permissions()
    store = _store("royal-market")
    other_store = _store("other-store")
    manager, _manager_role = _manager(store)
    client = Client()
    client.force_login(manager.user)
    list_url = reverse(
        "access-control-api:employee-list",
        kwargs={"organization_id": store.organization.id},
    )

    foreign_branch_response = _json_request(
        client,
        "post",
        list_url,
        {
            "phone_number": "+963944880001",
            "full_name": "Warehouse Employee",
            "employee_code": "EMP-100",
            "branch_id": str(other_store.branch.id),
        },
    )
    assert foreign_branch_response.status_code == 404  # type: ignore[attr-defined]

    create_response = _json_request(
        client,
        "post",
        list_url,
        {
            "phone_number": "00963 944 880 001",
            "full_name": "Warehouse Employee",
            "employee_code": " emp-100 ",
            "job_title_en": "Warehouse operator",
        },
    )
    assert create_response.status_code == 201  # type: ignore[attr-defined]
    employee_id = UUID(create_response.json()["id"])  # type: ignore[attr-defined]
    assert create_response.json()["employee_code"] == "EMP-100"  # type: ignore[attr-defined]
    assert create_response.json()["phone_number"] == "+963944880001"  # type: ignore[attr-defined]

    duplicate_response = _json_request(
        client,
        "post",
        list_url,
        {
            "phone_number": "+963944880001",
            "full_name": "Duplicate",
            "employee_code": "EMP-101",
        },
    )
    assert duplicate_response.status_code == 400  # type: ignore[attr-defined]

    detail_url = reverse(
        "access-control-api:employee-detail",
        kwargs={
            "organization_id": store.organization.id,
            "employee_id": employee_id,
        },
    )
    patch_response = _json_request(
        client,
        "patch",
        detail_url,
        {"employee_code": "WH-100", "job_title_ar": "مسؤول مستودع"},
    )
    assert patch_response.status_code == 200  # type: ignore[attr-defined]
    assert patch_response.json()["employee_code"] == "WH-100"  # type: ignore[attr-defined]

    status_url = reverse(
        "access-control-api:employee-status",
        kwargs={
            "organization_id": store.organization.id,
            "employee_id": employee_id,
        },
    )
    deactivate_response = _json_request(
        client,
        "put",
        status_url,
        {"is_active": False},
    )
    assert deactivate_response.status_code == 200  # type: ignore[attr-defined]
    assert deactivate_response.json()["is_active"] is False  # type: ignore[attr-defined]
    activate_response = _json_request(
        client,
        "put",
        status_url,
        {"is_active": True},
    )
    assert activate_response.status_code == 200  # type: ignore[attr-defined]
    assert activate_response.json()["is_active"] is True  # type: ignore[attr-defined]

    assert AuditLog.objects.filter(
        actor=manager,
        resource_id=str(employee_id),
        action="accounts.employee.updated",
    ).exists()
    assert AuditLog.objects.filter(
        actor=manager,
        resource_id=str(employee_id),
        action="accounts.employee.deactivated",
    ).exists()


@pytest.mark.django_db
def test_role_copy_api_copies_permissions_and_audits_source() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager, _manager_role = _manager(store)
    source_role = create_role(
        organization=store.organization,
        name_ar="موظف المنتجات",
        name_en="Product employee",
        permission_codes=("products.update", "products.view"),
    )
    client = Client()
    client.force_login(manager.user)
    url = reverse(
        "access-control-api:role-copy",
        kwargs={
            "organization_id": store.organization.id,
            "role_id": source_role.id,
        },
    )

    response = _json_request(
        client,
        "post",
        url,
        {"name_ar": "نسخة موظف المنتجات", "name_en": "Product employee copy"},
    )

    assert response.status_code == 201  # type: ignore[attr-defined]
    copied_role_id = UUID(response.json()["id"])  # type: ignore[attr-defined]
    assert response.json()["permission_codes"] == [  # type: ignore[attr-defined]
        "products.update",
        "products.view",
    ]
    assert AuditLog.objects.filter(
        actor=manager,
        action="access.role.copied",
        resource_id=str(copied_role_id),
        metadata__source_role_id=str(source_role.id),
    ).exists()


@pytest.mark.django_db
def test_audit_api_is_paginated_filtered_and_tenant_scoped() -> None:
    _seed_permissions()
    store = _store("royal-market")
    other_store = _store("other-store")
    manager, _manager_role = _manager(store)
    local_event = record_audit_event(
        organization=store.organization,
        actor=manager,
        action="orders.order.cancelled",
        resource_type="orders.order",
        resource_id=uuid4(),
    )
    record_audit_event(
        organization=other_store.organization,
        action="orders.order.cancelled",
        resource_type="orders.order",
        resource_id=uuid4(),
    )
    client = Client()
    client.force_login(manager.user)
    url = reverse(
        "audit-api:audit-log-list",
        kwargs={"organization_id": store.organization.id},
    )

    response = client.get(
        url,
        {
            "search": "orders.order",
            "action": "ORDERS.ORDER.CANCELLED",
            "event_source": "system",
        },
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["results"][0]["id"] == str(local_event.id)
    assert response.json()["results"][0]["actor_name"] == manager.user.full_name

    invalid_range = client.get(
        url,
        {
            "created_from": "2026-11-30T12:00:00Z",
            "created_to": "2026-11-29T12:00:00Z",
        },
    )
    assert invalid_range.status_code == 400


@pytest.mark.django_db
def test_api_cannot_deactivate_last_roles_manager() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager, manager_role = _manager(store)
    client = Client()
    client.force_login(manager.user)
    url = reverse(
        "access-control-api:role-status",
        kwargs={
            "organization_id": store.organization.id,
            "role_id": manager_role.id,
        },
    )

    response = _json_request(client, "put", url, {"is_active": False})

    assert response.status_code == 400  # type: ignore[attr-defined]
    manager_role.refresh_from_db()
    assert manager_role.is_active


@pytest.mark.django_db
def test_api_cannot_deactivate_last_manager_employee() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager, _manager_role = _manager(store)
    client = Client()
    client.force_login(manager.user)
    url = reverse(
        "access-control-api:employee-status",
        kwargs={
            "organization_id": store.organization.id,
            "employee_id": manager.id,
        },
    )

    response = _json_request(client, "put", url, {"is_active": False})

    assert response.status_code == 400  # type: ignore[attr-defined]
    manager.refresh_from_db()
    assert manager.is_active
