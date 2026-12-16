from datetime import UTC, datetime
from io import StringIO
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import DatabaseError, transaction

from apps.access_control.services import (
    assign_role,
    create_role,
    revoke_role_assignment,
    set_role_permissions,
)
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.audit.services import AuditContext, record_audit_event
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


def _employee(store: OrganizationSetup, sequence: int) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number=f"+96395510{sequence:04d}",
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
def test_seed_audit_is_idempotent() -> None:
    store = _store("royal-market")

    call_command("seed_audit", stdout=StringIO())
    call_command("seed_audit", stdout=StringIO())

    assert (
        AuditLog.objects.filter(
            organization=store.organization,
            action="system.audit.demo_created",
            resource_id="royalmarket-audit-demo",
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_records_context_actor_snapshot_and_json_safe_values() -> None:
    store = _store("royal-market")
    employee = _employee(store, 1)
    request_id = uuid4()
    occurred_at = datetime(2026, 11, 25, 10, 30, tzinfo=UTC)

    entry = record_audit_event(
        organization=store.organization,
        actor=employee,
        action="orders.order.cancelled",
        resource_type="orders.order",
        resource_id=uuid4(),
        old_values={"status": "accepted"},
        new_values={"status": "cancelled", "occurred_at": occurred_at},
        context=AuditContext(
            source=AuditLog.Source.API,
            request_id=request_id,
            ip_address="127.0.0.1",
            user_agent=" Test Agent ",
        ),
    )

    assert entry.actor == employee
    assert entry.actor_employee_code == "EMP-0001"
    assert entry.new_values["occurred_at"] == "2026-11-25T10:30:00Z"
    assert entry.request_id == request_id
    assert entry.source == AuditLog.Source.API
    assert entry.user_agent == "Test Agent"


@pytest.mark.django_db
def test_rejects_actor_from_another_organization() -> None:
    first_store = _store("first-store")
    second_store = _store("second-store")
    employee = _employee(first_store, 1)

    with pytest.raises(ValidationError, match="same organization"):
        record_audit_event(
            organization=second_store.organization,
            actor=employee,
            action="access.role.created",
            resource_type="access.role",
            resource_id=uuid4(),
        )

    assert not AuditLog.objects.filter(
        organization=second_store.organization,
        action="access.role.created",
    ).exists()


@pytest.mark.django_db
def test_rejects_sensitive_values_recursively() -> None:
    store = _store("royal-market")

    with pytest.raises(ValidationError, match="credentials.otp_code"):
        record_audit_event(
            organization=store.organization,
            action="accounts.authentication.failed",
            resource_type="accounts.user",
            resource_id=uuid4(),
            metadata={"credentials": {"otp_code": "123456"}},
        )

    assert not AuditLog.objects.filter(action="accounts.authentication.failed").exists()


@pytest.mark.django_db(transaction=True)
def test_audit_entries_are_append_only_at_model_and_database_levels() -> None:
    store = _store("royal-market")
    entry = record_audit_event(
        organization=store.organization,
        action="access.role.created",
        resource_type="access.role",
        resource_id=uuid4(),
    )

    entry.action = "access.role.deactivated"
    with pytest.raises(ValidationError, match="immutable"):
        entry.save()
    with pytest.raises(ValidationError, match="cannot be deleted"):
        entry.delete()

    with pytest.raises(DatabaseError, match="append-only"), transaction.atomic():
        AuditLog.objects.filter(pk=entry.pk).update(action="access.role.deactivated")
    with pytest.raises(DatabaseError, match="append-only"), transaction.atomic():
        AuditLog.objects.filter(pk=entry.pk).delete()

    entry.refresh_from_db()
    assert entry.action == "access.role.created"


@pytest.mark.django_db
def test_access_control_workflow_writes_transactional_audit_events() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, 1)
    context = AuditContext(source=AuditLog.Source.API, request_id=uuid4())

    role = create_role(
        organization=store.organization,
        name_ar="مسؤول المنتجات",
        name_en="Product operator",
        permission_codes=("products.view", "products.update"),
        performed_by=employee,
        audit_context=context,
    )
    assignment = assign_role(
        employee=employee,
        role=role,
        performed_by=employee,
        audit_context=context,
    )
    revoke_role_assignment(
        assignment,
        performed_by=employee,
        audit_context=context,
    )

    events = AuditLog.objects.filter(
        organization=store.organization,
        resource_id__in=(str(role.id), str(assignment.id)),
    )
    assert set(events.values_list("action", flat=True)) == {
        "access.role.created",
        "access.role.permissions_changed",
        "access.employee_role.assigned",
        "access.employee_role.revoked",
    }
    assert not events.exclude(actor=employee).exists()
    assert not events.exclude(source=AuditLog.Source.API).exists()
    assert not events.exclude(request_id=context.request_id).exists()


@pytest.mark.django_db(transaction=True)
def test_failed_last_manager_change_does_not_write_audit_event() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, 1)
    role = create_role(
        organization=store.organization,
        name_ar="مدير الصلاحيات",
        name_en="Access manager",
        permission_codes=("roles.manage",),
        performed_by=employee,
    )
    assign_role(employee=employee, role=role, performed_by=employee)
    event_count = AuditLog.objects.filter(organization=store.organization).count()

    with pytest.raises(ValidationError, match="last active employee"):
        set_role_permissions(role, (), performed_by=employee)

    assert AuditLog.objects.filter(organization=store.organization).count() == event_count
