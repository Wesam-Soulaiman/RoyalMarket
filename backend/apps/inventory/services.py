from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import ProductVariant
from apps.inventory.models import InventoryBalance, StockMovement
from apps.organizations.models import Warehouse

QUANTITY_STEP = Decimal("0.001")


def _quantity(value: Decimal | int | str, field: str) -> Decimal:
    try:
        raw_quantity = Decimal(str(value))
        quantity = raw_quantity.quantize(QUANTITY_STEP)
    except InvalidOperation as exc:
        raise ValidationError({field: "Enter a valid quantity."}) from exc
    if raw_quantity != quantity:
        raise ValidationError({field: "Quantity supports at most three decimal places."})
    return quantity


def _balance_values(balance: InventoryBalance) -> dict[str, object]:
    return {
        "on_hand": balance.on_hand,
        "reserved": balance.reserved,
        "available": balance.available,
        "low_stock_threshold": balance.low_stock_threshold,
        "nearest_expiry_date": balance.nearest_expiry_date,
    }


def ensure_variant_balances(variant: ProductVariant) -> list[InventoryBalance]:
    balances: list[InventoryBalance] = []
    warehouses = Warehouse.objects.filter(
        organization_id=variant.organization_id,
        is_active=True,
    ).order_by("id")
    for warehouse in warehouses:
        balance, _created = InventoryBalance.objects.get_or_create(
            organization_id=variant.organization_id,
            warehouse=warehouse,
            variant=variant,
        )
        balances.append(balance)
    return balances


@transaction.atomic
def apply_stock_movement(
    balance: InventoryBalance,
    *,
    movement_type: str,
    on_hand_delta: Decimal | int | str = Decimal("0"),
    reserved_delta: Decimal | int | str = Decimal("0"),
    reason: str,
    performed_by: EmployeeProfile | None = None,
    reference_type: str = "",
    reference_id: str = "",
    audit_context: AuditContext | None = None,
    target_on_hand: Decimal | None = None,
) -> tuple[InventoryBalance, StockMovement]:
    locked = (
        InventoryBalance.objects.select_for_update()
        .select_related("warehouse", "variant", "variant__product")
        .get(pk=balance.pk)
    )
    if performed_by is not None and performed_by.organization_id != locked.organization_id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})

    normalized_on_hand_delta = (
        target_on_hand - locked.on_hand
        if target_on_hand is not None
        else _quantity(on_hand_delta, "on_hand_delta")
    )
    normalized_reserved_delta = _quantity(reserved_delta, "reserved_delta")
    if normalized_on_hand_delta == 0 and normalized_reserved_delta == 0:
        raise ValidationError({"quantity": "The movement must change the stock balance."})
    on_hand_after = locked.on_hand + normalized_on_hand_delta
    reserved_after = locked.reserved + normalized_reserved_delta
    if on_hand_after < 0:
        raise ValidationError({"on_hand": "Stock cannot become negative."})
    if reserved_after < 0:
        raise ValidationError({"reserved": "Reserved stock cannot become negative."})
    if reserved_after > on_hand_after:
        raise ValidationError({"reserved": "There is not enough available stock."})

    movement = StockMovement(
        organization_id=locked.organization_id,
        balance=locked,
        warehouse=locked.warehouse,
        variant=locked.variant,
        movement_type=movement_type,
        on_hand_before=locked.on_hand,
        on_hand_delta=normalized_on_hand_delta,
        on_hand_after=on_hand_after,
        reserved_before=locked.reserved,
        reserved_delta=normalized_reserved_delta,
        reserved_after=reserved_after,
        unit=locked.variant.unit,
        unit_value=locked.variant.unit_value,
        reason=reason,
        reference_type=reference_type,
        reference_id=reference_id,
        actor=performed_by,
    )
    movement.full_clean()

    old_values = _balance_values(locked)
    locked.on_hand = on_hand_after
    locked.reserved = reserved_after
    locked.full_clean()
    locked.save(update_fields=("on_hand", "reserved", "updated_at"))
    movement.save(force_insert=True)
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="inventory.balance.changed",
        resource_type="inventory.balance",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_balance_values(locked),
        metadata={
            "movement_id": movement.id,
            "movement_type": movement.movement_type,
            "reason": movement.reason,
            "reference_type": movement.reference_type,
            "reference_id": movement.reference_id,
        },
        context=audit_context,
    )
    return locked, movement


def set_opening_balance(
    balance: InventoryBalance,
    *,
    quantity: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> tuple[InventoryBalance, StockMovement] | None:
    normalized_quantity = _quantity(quantity, "quantity")
    if balance.on_hand != 0 or balance.reserved != 0 or normalized_quantity == 0:
        return None
    return apply_stock_movement(
        balance,
        movement_type=StockMovement.Type.OPENING,
        on_hand_delta=normalized_quantity,
        reason=reason,
        performed_by=performed_by,
        audit_context=audit_context,
    )


def adjust_on_hand(
    balance: InventoryBalance,
    *,
    new_on_hand: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> tuple[InventoryBalance, StockMovement]:
    normalized_on_hand = _quantity(new_on_hand, "new_on_hand")
    return apply_stock_movement(
        balance,
        movement_type=StockMovement.Type.ADMIN_ADJUSTMENT,
        reason=reason,
        performed_by=performed_by,
        audit_context=audit_context,
        target_on_hand=normalized_on_hand,
    )


@transaction.atomic
def update_inventory_settings(
    balance: InventoryBalance,
    *,
    low_stock_threshold: Decimal | int | str,
    nearest_expiry_date: date | None,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> InventoryBalance:
    locked = InventoryBalance.objects.select_for_update().get(pk=balance.pk)
    if performed_by.organization_id != locked.organization_id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})
    old_values = _balance_values(locked)
    locked.low_stock_threshold = _quantity(low_stock_threshold, "low_stock_threshold")
    locked.nearest_expiry_date = nearest_expiry_date
    locked.full_clean()
    locked.save(update_fields=("low_stock_threshold", "nearest_expiry_date", "updated_at"))
    new_values = _balance_values(locked)
    if old_values != new_values:
        record_audit_event(
            organization=locked.organization,
            actor=performed_by,
            action="inventory.balance.settings_updated",
            resource_type="inventory.balance",
            resource_id=locked.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked


def reserve_stock(
    balance: InventoryBalance,
    *,
    quantity: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile | None = None,
    reference_type: str = "orders.order",
    reference_id: str = "",
    audit_context: AuditContext | None = None,
) -> tuple[InventoryBalance, StockMovement]:
    normalized_quantity = _quantity(quantity, "quantity")
    if normalized_quantity <= 0:
        raise ValidationError({"quantity": "Reservation quantity must be greater than zero."})
    return apply_stock_movement(
        balance,
        movement_type=StockMovement.Type.RESERVATION,
        reserved_delta=normalized_quantity,
        reason=reason,
        performed_by=performed_by,
        reference_type=reference_type,
        reference_id=reference_id,
        audit_context=audit_context,
    )


def release_stock(
    balance: InventoryBalance,
    *,
    quantity: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile | None = None,
    reference_type: str = "orders.order",
    reference_id: str = "",
    audit_context: AuditContext | None = None,
) -> tuple[InventoryBalance, StockMovement]:
    normalized_quantity = _quantity(quantity, "quantity")
    if normalized_quantity <= 0:
        raise ValidationError({"quantity": "Release quantity must be greater than zero."})
    return apply_stock_movement(
        balance,
        movement_type=StockMovement.Type.RESERVATION_RELEASE,
        reserved_delta=-normalized_quantity,
        reason=reason,
        performed_by=performed_by,
        reference_type=reference_type,
        reference_id=reference_id,
        audit_context=audit_context,
    )


def commit_reserved_sale(
    balance: InventoryBalance,
    *,
    quantity: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile | None = None,
    reference_type: str = "orders.order",
    reference_id: str = "",
    audit_context: AuditContext | None = None,
) -> tuple[InventoryBalance, StockMovement]:
    normalized_quantity = _quantity(quantity, "quantity")
    if normalized_quantity <= 0:
        raise ValidationError({"quantity": "Sale quantity must be greater than zero."})
    return apply_stock_movement(
        balance,
        movement_type=StockMovement.Type.ONLINE_SALE,
        on_hand_delta=-normalized_quantity,
        reserved_delta=-normalized_quantity,
        reason=reason,
        performed_by=performed_by,
        reference_type=reference_type,
        reference_id=reference_id,
        audit_context=audit_context,
    )


def record_direct_sale(
    balance: InventoryBalance,
    *,
    quantity: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile | None = None,
    reference_type: str = "pos.sale",
    reference_id: str = "",
    audit_context: AuditContext | None = None,
) -> tuple[InventoryBalance, StockMovement]:
    normalized_quantity = _quantity(quantity, "quantity")
    if normalized_quantity <= 0:
        raise ValidationError({"quantity": "Sale quantity must be greater than zero."})
    return apply_stock_movement(
        balance,
        movement_type=StockMovement.Type.POS_SALE,
        on_hand_delta=-normalized_quantity,
        reason=reason,
        performed_by=performed_by,
        reference_type=reference_type,
        reference_id=reference_id,
        audit_context=audit_context,
    )


def return_saleable_stock(
    balance: InventoryBalance,
    *,
    quantity: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile,
    reference_type: str = "orders.return",
    reference_id: str = "",
    audit_context: AuditContext | None = None,
) -> tuple[InventoryBalance, StockMovement]:
    normalized_quantity = _quantity(quantity, "quantity")
    if normalized_quantity <= 0:
        raise ValidationError({"quantity": "Return quantity must be greater than zero."})
    return apply_stock_movement(
        balance,
        movement_type=StockMovement.Type.RETURN_GOOD,
        on_hand_delta=normalized_quantity,
        reason=reason,
        performed_by=performed_by,
        reference_type=reference_type,
        reference_id=reference_id,
        audit_context=audit_context,
    )


@transaction.atomic
def record_damaged_return(
    balance: InventoryBalance,
    *,
    quantity: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile,
    reference_type: str = "orders.return",
    reference_id: str = "",
    audit_context: AuditContext | None = None,
) -> StockMovement:
    normalized_quantity = _quantity(quantity, "quantity")
    if normalized_quantity <= 0:
        raise ValidationError({"quantity": "Return quantity must be greater than zero."})
    locked = (
        InventoryBalance.objects.select_for_update()
        .select_related("organization", "warehouse", "variant")
        .get(pk=balance.pk)
    )
    if performed_by.organization_id != locked.organization_id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})
    movement = StockMovement(
        organization=locked.organization,
        balance=locked,
        warehouse=locked.warehouse,
        variant=locked.variant,
        movement_type=StockMovement.Type.RETURN_DAMAGED,
        on_hand_before=locked.on_hand,
        on_hand_delta=Decimal("0.000"),
        on_hand_after=locked.on_hand,
        reserved_before=locked.reserved,
        reserved_delta=Decimal("0.000"),
        reserved_after=locked.reserved,
        unit=locked.variant.unit,
        unit_value=locked.variant.unit_value,
        reason=reason,
        reference_type=reference_type,
        reference_id=reference_id,
        actor=performed_by,
    )
    movement.full_clean()
    movement.save(force_insert=True)
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="inventory.damaged_return.recorded",
        resource_type="inventory.balance",
        resource_id=locked.id,
        metadata={
            "movement_id": movement.id,
            "quantity": normalized_quantity,
            "reason": reason,
            "reference_type": reference_type,
            "reference_id": reference_id,
        },
        context=audit_context,
    )
    return movement
