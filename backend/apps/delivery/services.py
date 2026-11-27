from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.access_control.services import employee_has_permission
from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.delivery.models import DeliveryAssignment
from apps.orders.models import Order, OrderStatusEvent

MONEY_STEP = Decimal("0.01")
DRIVER_PERMISSIONS = (
    "delivery.view_assigned",
    "delivery.update_status",
    "delivery.collect",
)


def _money(value: Decimal | int | str, field: str) -> Decimal:
    try:
        raw = Decimal(str(value))
        normalized = raw.quantize(MONEY_STEP, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValidationError({field: "Enter a valid amount."}) from exc
    if raw != normalized:
        raise ValidationError({field: "Amount supports at most two decimal places."})
    if normalized < 0:
        raise ValidationError({field: "Amount cannot be negative."})
    return normalized


def _validate_actor(assignment: DeliveryAssignment, actor: EmployeeProfile) -> None:
    if actor.organization_id != assignment.organization_id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})


def _validate_driver(driver: EmployeeProfile) -> None:
    if not driver.is_active or not driver.user.is_active:
        raise ValidationError({"driver": "The delivery employee is inactive."})
    missing = [code for code in DRIVER_PERMISSIONS if not employee_has_permission(driver, code)]
    if missing:
        raise ValidationError(
            {"driver": "The employee does not have all required delivery permissions."}
        )


def eligible_delivery_drivers(organization_id: UUID) -> list[EmployeeProfile]:
    candidates = (
        EmployeeProfile.objects.filter(
            organization_id=organization_id,
            is_active=True,
            user__is_active=True,
        )
        .select_related("user", "branch")
        .order_by("employee_code", "id")
    )
    return [
        employee
        for employee in candidates
        if all(employee_has_permission(employee, code) for code in DRIVER_PERMISSIONS)
    ]


def _assignment_values(assignment: DeliveryAssignment) -> dict[str, object]:
    return {
        "order_id": assignment.order_id,
        "driver_id": assignment.driver_id,
        "status": assignment.status,
        "amount_due_syp": assignment.amount_due_syp,
        "collected_amount_syp": assignment.collected_amount_syp,
        "collection_note": assignment.collection_note,
        "failure_reason": assignment.failure_reason,
    }


def _create_order_status_event(
    order: Order,
    *,
    previous_status: str,
    actor: EmployeeProfile,
    reason: str = "",
) -> None:
    event = OrderStatusEvent(
        organization=order.organization,
        order=order,
        from_status=previous_status,
        to_status=order.status,
        reason=reason,
        actor=actor,
    )
    event.full_clean()
    event.save(force_insert=True)


@transaction.atomic
def assign_order_delivery(
    order: Order,
    *,
    driver: EmployeeProfile,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> DeliveryAssignment:
    locked_order = Order.objects.select_for_update().select_related("organization").get(pk=order.pk)
    if performed_by.organization_id != locked_order.organization_id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})
    locked_driver = (
        EmployeeProfile.objects.select_for_update().select_related("user").get(pk=driver.pk)
    )
    if locked_driver.organization_id != locked_order.organization_id:
        raise ValidationError({"driver": "The driver belongs to another organization."})
    _validate_driver(locked_driver)
    assignment = (
        DeliveryAssignment.objects.select_for_update()
        .select_related("order", "driver")
        .filter(order=locked_order)
        .first()
    )
    now = timezone.now()
    if assignment is None:
        if locked_order.status != Order.Status.READY or locked_order.final_total_syp is None:
            raise ValidationError({"order": "Only a ready invoiced order can be assigned."})
        assignment = DeliveryAssignment(
            organization=locked_order.organization,
            order=locked_order,
            driver=locked_driver,
            status=DeliveryAssignment.Status.ASSIGNED,
            amount_due_syp=locked_order.final_total_syp,
            assigned_by=performed_by,
            assigned_at=now,
        )
        assignment.full_clean()
        assignment.save(force_insert=True)
        action = "delivery.assignment.created"
        old_values: dict[str, object] = {}
    else:
        _validate_actor(assignment, performed_by)
        if assignment.status == DeliveryAssignment.Status.DELIVERED:
            raise ValidationError({"status": "A delivered order cannot be reassigned."})
        if assignment.status == DeliveryAssignment.Status.OUT_FOR_DELIVERY:
            raise ValidationError(
                {"status": "Return or fail the active delivery before reassigning."}
            )
        if (
            assignment.status == DeliveryAssignment.Status.ASSIGNED
            and assignment.driver_id == locked_driver.id
        ):
            return assignment
        old_values = _assignment_values(assignment)
        if assignment.status == DeliveryAssignment.Status.FAILED:
            previous_status = locked_order.status
            locked_order.status = Order.Status.READY
            locked_order.full_clean()
            locked_order.save(update_fields=("status", "updated_at"))
            _create_order_status_event(
                locked_order,
                previous_status=previous_status,
                actor=performed_by,
                reason="Delivery reassigned after a failed attempt",
            )
        elif locked_order.status != Order.Status.READY:
            raise ValidationError({"order": "The order is not ready for assignment."})
        assignment.order = locked_order
        assignment.driver = locked_driver
        assignment.status = DeliveryAssignment.Status.ASSIGNED
        assignment.assigned_by = performed_by
        assignment.assigned_at = now
        assignment.started_by = None
        assignment.started_at = None
        assignment.completed_by = None
        assignment.completed_at = None
        assignment.failed_by = None
        assignment.failed_at = None
        assignment.collected_amount_syp = None
        assignment.collection_note = ""
        assignment.failure_reason = ""
        assignment.full_clean()
        assignment.save()
        action = "delivery.assignment.reassigned"
    record_audit_event(
        organization=locked_order.organization,
        actor=performed_by,
        action=action,
        resource_type="delivery.assignment",
        resource_id=assignment.id,
        old_values=old_values,
        new_values=_assignment_values(assignment),
        context=audit_context,
    )
    return assignment


@transaction.atomic
def start_delivery(
    assignment: DeliveryAssignment,
    *,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> DeliveryAssignment:
    locked = (
        DeliveryAssignment.objects.select_for_update()
        .select_related("organization", "order", "driver")
        .get(pk=assignment.pk)
    )
    _validate_actor(locked, performed_by)
    if locked.driver_id != performed_by.id:
        raise ValidationError({"driver": "Only the assigned driver can start this delivery."})
    if locked.status == DeliveryAssignment.Status.OUT_FOR_DELIVERY:
        return locked
    if locked.status != DeliveryAssignment.Status.ASSIGNED:
        raise ValidationError({"status": "Only an assigned delivery can be started."})
    order = Order.objects.select_for_update().get(pk=locked.order_id)
    if order.status != Order.Status.READY:
        raise ValidationError({"order": "The order is not ready for delivery."})
    previous_status = order.status
    old_values = _assignment_values(locked)
    now = timezone.now()
    order.status = Order.Status.OUT_FOR_DELIVERY
    order.full_clean()
    order.save(update_fields=("status", "updated_at"))
    locked.order = order
    locked.status = DeliveryAssignment.Status.OUT_FOR_DELIVERY
    locked.started_by = performed_by
    locked.started_at = now
    locked.full_clean()
    locked.save(update_fields=("status", "started_by", "started_at", "updated_at"))
    _create_order_status_event(order, previous_status=previous_status, actor=performed_by)
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="delivery.assignment.started",
        resource_type="delivery.assignment",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_assignment_values(locked),
        context=audit_context,
    )
    return locked


@transaction.atomic
def complete_delivery(
    assignment: DeliveryAssignment,
    *,
    collected_amount_syp: Decimal | int | str,
    collection_note: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> DeliveryAssignment:
    locked = (
        DeliveryAssignment.objects.select_for_update()
        .select_related("organization", "order", "driver")
        .get(pk=assignment.pk)
    )
    _validate_actor(locked, performed_by)
    if locked.driver_id != performed_by.id:
        raise ValidationError({"driver": "Only the assigned driver can complete this delivery."})
    amount = _money(collected_amount_syp, "collected_amount_syp")
    note = collection_note.strip()
    if locked.status == DeliveryAssignment.Status.DELIVERED:
        if locked.collected_amount_syp == amount and locked.collection_note == note:
            return locked
        raise ValidationError({"status": "The delivery was already completed with other values."})
    if locked.status != DeliveryAssignment.Status.OUT_FOR_DELIVERY:
        raise ValidationError({"status": "Start the delivery before completing it."})
    if amount != locked.amount_due_syp and not note:
        raise ValidationError({"collection_note": "Explain any collection amount difference."})
    order = Order.objects.select_for_update().get(pk=locked.order_id)
    if order.status != Order.Status.OUT_FOR_DELIVERY:
        raise ValidationError({"order": "The order is not out for delivery."})
    previous_status = order.status
    old_values = _assignment_values(locked)
    now = timezone.now()
    order.status = Order.Status.DELIVERED
    order.full_clean()
    order.save(update_fields=("status", "updated_at"))
    locked.order = order
    locked.status = DeliveryAssignment.Status.DELIVERED
    locked.collected_amount_syp = amount
    locked.collection_note = note
    locked.completed_by = performed_by
    locked.completed_at = now
    locked.full_clean()
    locked.save(
        update_fields=(
            "status",
            "collected_amount_syp",
            "collection_note",
            "completed_by",
            "completed_at",
            "updated_at",
        )
    )
    _create_order_status_event(order, previous_status=previous_status, actor=performed_by)
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="delivery.assignment.completed",
        resource_type="delivery.assignment",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_assignment_values(locked),
        context=audit_context,
    )
    return locked


@transaction.atomic
def fail_delivery(
    assignment: DeliveryAssignment,
    *,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> DeliveryAssignment:
    locked = (
        DeliveryAssignment.objects.select_for_update()
        .select_related("organization", "order", "driver")
        .get(pk=assignment.pk)
    )
    _validate_actor(locked, performed_by)
    if locked.driver_id != performed_by.id:
        raise ValidationError({"driver": "Only the assigned driver can fail this delivery."})
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise ValidationError({"reason": "A failure reason is required."})
    if locked.status == DeliveryAssignment.Status.FAILED:
        if locked.failure_reason == normalized_reason:
            return locked
        raise ValidationError({"status": "The delivery attempt is already closed."})
    if locked.status not in {
        DeliveryAssignment.Status.ASSIGNED,
        DeliveryAssignment.Status.OUT_FOR_DELIVERY,
    }:
        raise ValidationError({"status": "This delivery can no longer fail."})
    order = Order.objects.select_for_update().get(pk=locked.order_id)
    if order.status not in {Order.Status.READY, Order.Status.OUT_FOR_DELIVERY}:
        raise ValidationError({"order": "The order is not in an active delivery state."})
    previous_status = order.status
    old_values = _assignment_values(locked)
    now = timezone.now()
    order.status = Order.Status.DELIVERY_FAILED
    order.full_clean()
    order.save(update_fields=("status", "updated_at"))
    locked.order = order
    locked.status = DeliveryAssignment.Status.FAILED
    locked.failure_reason = normalized_reason
    locked.failed_by = performed_by
    locked.failed_at = now
    locked.full_clean()
    locked.save(
        update_fields=(
            "status",
            "failure_reason",
            "failed_by",
            "failed_at",
            "updated_at",
        )
    )
    _create_order_status_event(
        order,
        previous_status=previous_status,
        actor=performed_by,
        reason=normalized_reason,
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="delivery.assignment.failed",
        resource_type="delivery.assignment",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_assignment_values(locked),
        metadata={"reason": normalized_reason},
        context=audit_context,
    )
    return locked
