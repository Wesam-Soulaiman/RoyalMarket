from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import Category
from apps.inventory.models import (
    InventoryBalance,
    StockCountLine,
    StockCountSession,
    StockMovement,
)
from apps.inventory.services import apply_stock_movement
from apps.organizations.models import Organization, Warehouse

QUANTITY_STEP = Decimal("0.001")


@dataclass(frozen=True, slots=True)
class StockCountLineInput:
    line_id: UUID
    counted_quantity: Decimal | None
    reason: str = ""


def _quantity(value: Decimal | int | str, field: str) -> Decimal:
    try:
        raw_value = Decimal(str(value))
        normalized = raw_value.quantize(QUANTITY_STEP)
    except InvalidOperation as exc:
        raise ValidationError({field: "Enter a valid quantity."}) from exc
    if raw_value != normalized:
        raise ValidationError({field: "Quantity supports at most three decimal places."})
    if normalized < 0:
        raise ValidationError({field: "Quantity cannot be negative."})
    return normalized


def _validate_actor(
    organization: Organization,
    employee: EmployeeProfile | None,
) -> None:
    if employee is not None and employee.organization_id != organization.id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})


def _category_and_descendant_ids(category: Category) -> set[UUID]:
    rows = list(
        Category.objects.filter(organization_id=category.organization_id).values_list(
            "id",
            "parent_id",
        )
    )
    children: dict[UUID | None, list[UUID]] = {}
    for category_id, parent_id in rows:
        children.setdefault(parent_id, []).append(category_id)
    result: set[UUID] = set()
    pending = [category.id]
    while pending:
        category_id = pending.pop()
        if category_id in result:
            continue
        result.add(category_id)
        pending.extend(children.get(category_id, ()))
    return result


def _scope_balances(
    *,
    organization: Organization,
    warehouse: Warehouse,
    scope: str,
    category: Category | None,
    variant_ids: Iterable[UUID],
) -> QuerySet[InventoryBalance]:
    balances = (
        InventoryBalance.objects.select_for_update()
        .filter(organization=organization, warehouse=warehouse)
        .select_related("variant", "variant__product")
    )
    selected_ids = set(variant_ids)
    if scope == StockCountSession.Scope.ALL:
        if category is not None or selected_ids:
            raise ValidationError(
                {"scope": "All-product counts cannot specify a category or products."}
            )
    elif scope == StockCountSession.Scope.CATEGORY:
        if category is None:
            raise ValidationError({"category_id": "A category is required."})
        if category.organization_id != organization.id or not category.is_active:
            raise ValidationError({"category_id": "The category is unavailable."})
        if selected_ids:
            raise ValidationError({"variant_ids": "Category counts cannot specify products."})
        balances = balances.filter(
            variant__product__category_id__in=_category_and_descendant_ids(category)
        )
    elif scope == StockCountSession.Scope.SELECTED:
        if category is not None:
            raise ValidationError(
                {"category_id": "Selected-product counts cannot have a category."}
            )
        if not selected_ids:
            raise ValidationError({"variant_ids": "Select at least one product variant."})
        balances = balances.filter(variant_id__in=selected_ids)
    else:
        raise ValidationError({"scope": "Unknown stock count scope."})
    return balances.order_by(
        "variant__product__sort_order",
        "variant__product__name_ar",
        "variant__sort_order",
        "id",
    )


def _session_values(session: StockCountSession) -> dict[str, object]:
    return {
        "code": session.code,
        "title": session.title,
        "warehouse_id": session.warehouse_id,
        "category_id": session.category_id,
        "scope": session.scope,
        "status": session.status,
        "snapshot_at": session.snapshot_at,
        "completed_at": session.completed_at,
        "cancelled_at": session.cancelled_at,
        "cancellation_reason": session.cancellation_reason,
    }


def _new_code(organization: Organization) -> str:
    date_part = timezone.localdate().strftime("%Y%m%d")
    for _attempt in range(10):
        candidate = f"CNT-{date_part}-{uuid4().hex[:6].upper()}"
        if not StockCountSession.objects.filter(
            organization=organization,
            code=candidate,
        ).exists():
            return candidate
    raise ValidationError({"code": "Could not generate a unique stock count code."})


@transaction.atomic
def create_stock_count_session(
    *,
    organization: Organization,
    warehouse: Warehouse,
    title: str,
    scope: str,
    category: Category | None = None,
    variant_ids: Iterable[UUID] = (),
    notes: str = "",
    code: str | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> StockCountSession:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    locked_warehouse = Warehouse.objects.select_for_update().get(pk=warehouse.pk)
    _validate_actor(locked_organization, performed_by)
    if locked_warehouse.organization_id != locked_organization.id or not locked_warehouse.is_active:
        raise ValidationError({"warehouse_id": "The warehouse is unavailable."})
    if StockCountSession.objects.filter(
        organization=locked_organization,
        warehouse=locked_warehouse,
        status=StockCountSession.Status.DRAFT,
    ).exists():
        raise ValidationError({"warehouse_id": "This warehouse already has an open stock count."})

    selected_variant_ids = tuple(variant_ids)
    balances = list(
        _scope_balances(
            organization=locked_organization,
            warehouse=locked_warehouse,
            scope=scope,
            category=category,
            variant_ids=selected_variant_ids,
        )
    )
    if not balances:
        raise ValidationError({"scope": "No inventory balances match this stock count scope."})
    if scope == StockCountSession.Scope.SELECTED:
        selected_ids = set(selected_variant_ids)
        found_ids = {balance.variant_id for balance in balances}
        if found_ids != selected_ids:
            raise ValidationError({"variant_ids": "One or more selected products are unavailable."})

    snapshot_at = timezone.now()
    session = StockCountSession(
        organization=locked_organization,
        warehouse=locked_warehouse,
        category=category,
        code=(code or _new_code(locked_organization)),
        title=title,
        scope=scope,
        snapshot_at=snapshot_at,
        notes=notes,
        created_by=performed_by,
    )
    session.full_clean()
    session.save(force_insert=True)
    for sort_order, balance in enumerate(balances):
        line = StockCountLine(
            organization=locked_organization,
            session=session,
            balance=balance,
            variant=balance.variant,
            expected_on_hand=balance.on_hand,
            reserved_at_snapshot=balance.reserved,
            product_name_ar=balance.variant.product.name_ar,
            product_name_en=balance.variant.product.name_en,
            variant_name_ar=balance.variant.name_ar,
            variant_name_en=balance.variant.name_en,
            sku=balance.variant.sku,
            barcode=balance.variant.barcode,
            unit=balance.variant.unit,
            unit_value=balance.variant.unit_value,
            sort_order=sort_order,
        )
        line.full_clean()
        line.save(force_insert=True)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="inventory.stock_count.created",
        resource_type="inventory.stock_count_session",
        resource_id=session.id,
        new_values=_session_values(session),
        metadata={"line_count": len(balances)},
        context=audit_context,
    )
    return session


@transaction.atomic
def update_stock_count_lines(
    session: StockCountSession,
    *,
    lines: Iterable[StockCountLineInput],
    performed_by: EmployeeProfile | None,
    audit_context: AuditContext | None = None,
) -> list[StockCountLine]:
    locked_session = (
        StockCountSession.objects.select_for_update()
        .select_related("organization")
        .get(pk=session.pk)
    )
    _validate_actor(locked_session.organization, performed_by)
    if locked_session.status != StockCountSession.Status.DRAFT:
        raise ValidationError({"status": "Only draft stock counts can be edited."})
    inputs = list(lines)
    if not inputs:
        raise ValidationError({"lines": "Provide at least one stock count line."})
    line_ids = [item.line_id for item in inputs]
    if len(line_ids) != len(set(line_ids)):
        raise ValidationError({"lines": "A stock count line cannot appear more than once."})
    locked_lines = {
        line.id: line
        for line in StockCountLine.objects.select_for_update().filter(
            session=locked_session,
            id__in=line_ids,
        )
    }
    if len(locked_lines) != len(line_ids):
        raise ValidationError({"lines": "One or more stock count lines are unavailable."})

    updated: list[StockCountLine] = []
    counted_at = timezone.now()
    for item in inputs:
        line = locked_lines[item.line_id]
        normalized_reason = item.reason.strip()
        if item.counted_quantity is None:
            line.counted_quantity = None
            line.reason = ""
            line.counted_by = None
            line.counted_at = None
        else:
            counted_quantity = _quantity(item.counted_quantity, "counted_quantity")
            if counted_quantity != line.expected_on_hand and not normalized_reason:
                raise ValidationError(
                    {"reason": f"A reason is required for variance on line {line.id}."}
                )
            line.counted_quantity = counted_quantity
            line.reason = normalized_reason
            line.counted_by = performed_by
            line.counted_at = counted_at
        line.full_clean()
        line.save(
            update_fields=(
                "counted_quantity",
                "reason",
                "counted_by",
                "counted_at",
                "updated_at",
            )
        )
        updated.append(line)
    record_audit_event(
        organization=locked_session.organization,
        actor=performed_by,
        action="inventory.stock_count.lines_updated",
        resource_type="inventory.stock_count_session",
        resource_id=locked_session.id,
        metadata={"line_ids": [str(line.id) for line in updated]},
        context=audit_context,
    )
    return updated


@transaction.atomic
def complete_stock_count_session(
    session: StockCountSession,
    *,
    performed_by: EmployeeProfile | None,
    audit_context: AuditContext | None = None,
) -> StockCountSession:
    locked_session = (
        StockCountSession.objects.select_for_update()
        .select_related("organization", "warehouse")
        .get(pk=session.pk)
    )
    _validate_actor(locked_session.organization, performed_by)
    if locked_session.status == StockCountSession.Status.COMPLETED:
        return locked_session
    if locked_session.status != StockCountSession.Status.DRAFT:
        raise ValidationError({"status": "Only draft stock counts can be completed."})
    lines = list(
        StockCountLine.objects.select_for_update()
        .filter(session=locked_session)
        .order_by("balance_id", "id")
    )
    if not lines:
        raise ValidationError({"lines": "The stock count has no lines."})
    missing_count = sum(line.counted_quantity is None for line in lines)
    if missing_count:
        raise ValidationError({"lines": f"{missing_count} stock count lines are still uncounted."})
    missing_reasons = [
        line.id
        for line in lines
        if line.counted_quantity != line.expected_on_hand and not line.reason.strip()
    ]
    if missing_reasons:
        raise ValidationError({"lines": "Every stock variance requires a reason."})

    balances = {
        balance.id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(id__in=[line.balance_id for line in lines])
        .order_by("id")
    }
    conflicts: list[str] = []
    reserved_conflicts: list[str] = []
    for line in lines:
        balance = balances.get(line.balance_id)
        if balance is None or balance.on_hand != line.expected_on_hand:
            conflicts.append(str(line.id))
        elif line.counted_quantity is not None and line.counted_quantity < balance.reserved:
            reserved_conflicts.append(str(line.id))
    if conflicts:
        raise ValidationError(
            {
                "lines": (
                    "Inventory changed after this count started. Cancel it and create a new "
                    "session before applying variances."
                )
            }
        )
    if reserved_conflicts:
        raise ValidationError(
            {"lines": "A counted quantity cannot be lower than the currently reserved quantity."}
        )

    old_values = _session_values(locked_session)
    adjusted_count = 0
    net_change = Decimal("0.000")
    for line in lines:
        counted_quantity = line.counted_quantity
        if counted_quantity is None:
            continue
        difference = counted_quantity - line.expected_on_hand
        if difference == 0:
            continue
        balance = balances[line.balance_id]
        apply_stock_movement(
            balance,
            movement_type=StockMovement.Type.COUNT_ADJUSTMENT,
            reason=f"Stock count {locked_session.code}: {line.reason}",
            performed_by=performed_by,
            reference_type="inventory.stock_count_session",
            reference_id=str(locked_session.id),
            audit_context=audit_context,
            target_on_hand=counted_quantity,
        )
        adjusted_count += 1
        net_change += difference

    locked_session.status = StockCountSession.Status.COMPLETED
    locked_session.completed_by = performed_by
    locked_session.completed_at = timezone.now()
    locked_session.full_clean()
    locked_session.save(update_fields=("status", "completed_by", "completed_at", "updated_at"))
    record_audit_event(
        organization=locked_session.organization,
        actor=performed_by,
        action="inventory.stock_count.completed",
        resource_type="inventory.stock_count_session",
        resource_id=locked_session.id,
        old_values=old_values,
        new_values=_session_values(locked_session),
        metadata={
            "line_count": len(lines),
            "adjusted_count": adjusted_count,
            "net_change": net_change,
        },
        context=audit_context,
    )
    return locked_session


@transaction.atomic
def cancel_stock_count_session(
    session: StockCountSession,
    *,
    reason: str,
    performed_by: EmployeeProfile | None,
    audit_context: AuditContext | None = None,
) -> StockCountSession:
    locked = (
        StockCountSession.objects.select_for_update()
        .select_related("organization")
        .get(pk=session.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status != StockCountSession.Status.DRAFT:
        raise ValidationError({"status": "Only draft stock counts can be cancelled."})
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise ValidationError({"reason": "A cancellation reason is required."})
    old_values = _session_values(locked)
    locked.status = StockCountSession.Status.CANCELLED
    locked.cancelled_by = performed_by
    locked.cancelled_at = timezone.now()
    locked.cancellation_reason = normalized_reason
    locked.full_clean()
    locked.save(
        update_fields=(
            "status",
            "cancelled_by",
            "cancelled_at",
            "cancellation_reason",
            "updated_at",
        )
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="inventory.stock_count.cancelled",
        resource_type="inventory.stock_count_session",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_session_values(locked),
        context=audit_context,
    )
    return locked
