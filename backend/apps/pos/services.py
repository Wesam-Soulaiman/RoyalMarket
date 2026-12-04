from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import ProductVariant
from apps.inventory.models import InventoryBalance
from apps.inventory.services import (
    record_damaged_return,
    record_direct_sale,
    return_saleable_stock,
)
from apps.orders.models import SalesExchangeRate
from apps.orders.services import OrderLineInput, PreparedOrderLine, prepare_order_lines
from apps.organizations.models import Branch, Organization, Warehouse
from apps.pos.models import (
    POSCashMovement,
    POSRegister,
    POSReturn,
    POSReturnLine,
    POSReturnSequence,
    POSSale,
    POSSaleLine,
    POSSaleSequence,
    POSShift,
)
from apps.promotions.services import CheckoutPricing, PricingLineInput, calculate_checkout_pricing

MONEY_STEP = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class POSLineInput:
    variant_id: UUID
    quantity: Decimal


@dataclass(frozen=True, slots=True)
class POSQuote:
    prepared_lines: tuple[PreparedOrderLine, ...]
    pricing: CheckoutPricing
    exchange_rate: Decimal


@dataclass(frozen=True, slots=True)
class POSReturnLineInput:
    sale_line_id: UUID
    quantity: Decimal
    condition: str


def _register_values(register: POSRegister) -> dict[str, object]:
    return {
        "code": register.code,
        "name_ar": register.name_ar,
        "name_en": register.name_en,
        "branch_id": str(register.branch_id),
        "warehouse_id": str(register.warehouse_id),
        "is_active": register.is_active,
    }


@transaction.atomic
def create_pos_register(
    *,
    organization: Organization,
    branch: Branch,
    warehouse: Warehouse,
    code: str,
    name_ar: str,
    name_en: str,
    is_active: bool,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> POSRegister:
    _validate_employee(organization, performed_by)
    register = POSRegister(
        organization=organization,
        branch=branch,
        warehouse=warehouse,
        code=code,
        name_ar=name_ar,
        name_en=name_en,
        is_active=is_active,
    )
    register.full_clean()
    register.save(force_insert=True)
    record_audit_event(
        organization=organization,
        actor=performed_by,
        action="pos.register.created",
        resource_type="pos.register",
        resource_id=register.id,
        new_values=_register_values(register),
        context=audit_context,
    )
    return register


@transaction.atomic
def update_pos_register(
    register: POSRegister,
    *,
    branch: Branch,
    warehouse: Warehouse,
    code: str,
    name_ar: str,
    name_en: str,
    is_active: bool,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> POSRegister:
    locked = POSRegister.objects.select_for_update().get(pk=register.pk)
    _validate_employee(locked.organization, performed_by)
    old_values = _register_values(locked)
    has_open_shift = locked.shifts.filter(status=POSShift.Status.OPEN).exists()
    if has_open_shift:
        errors: dict[str, str] = {}
        if not is_active:
            errors["is_active"] = "Close the active shift before disabling this register."
        if branch.id != locked.branch_id:
            errors["branch_id"] = "Close the active shift before changing the branch."
        if warehouse.id != locked.warehouse_id:
            errors["warehouse_id"] = "Close the active shift before changing the warehouse."
        if errors:
            raise ValidationError(errors)
    locked.branch = branch
    locked.warehouse = warehouse
    locked.code = code
    locked.name_ar = name_ar
    locked.name_en = name_en
    locked.is_active = is_active
    locked.full_clean()
    locked.save(
        update_fields=(
            "branch",
            "warehouse",
            "code",
            "name_ar",
            "name_en",
            "is_active",
            "updated_at",
        )
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="pos.register.updated",
        resource_type="pos.register",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_register_values(locked),
        context=audit_context,
    )
    return locked


def _money(value: Decimal | int | str, field: str) -> Decimal:
    try:
        raw = Decimal(str(value))
        normalized = raw.quantize(MONEY_STEP, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValidationError({field: "Enter a valid amount."}) from exc
    if raw != normalized:
        raise ValidationError({field: "Amounts support at most two decimal places."})
    return normalized


def _validate_employee(organization: Organization, employee: EmployeeProfile) -> None:
    if employee.organization_id != organization.id or not employee.is_active:
        raise ValidationError({"performed_by": "The employee is unavailable for this store."})


def _shift_values(shift: POSShift) -> dict[str, object]:
    return {
        "register_id": str(shift.register_id),
        "cashier_id": str(shift.cashier_id),
        "status": shift.status,
        "opening_cash_syp": shift.opening_cash_syp,
        "cash_sales_syp": shift.cash_sales_syp,
        "cash_refunds_syp": shift.cash_refunds_syp,
        "cash_in_syp": shift.cash_in_syp,
        "cash_out_syp": shift.cash_out_syp,
        "expected_cash_syp": shift.expected_cash_syp,
        "actual_cash_syp": shift.actual_cash_syp,
        "difference_syp": shift.difference_syp,
    }


def _active_rate(organization: Organization) -> SalesExchangeRate | None:
    return (
        SalesExchangeRate.objects.filter(organization=organization, is_active=True)
        .order_by("-effective_at", "-created_at")
        .first()
    )


@transaction.atomic
def open_pos_shift(
    register: POSRegister,
    *,
    cashier: EmployeeProfile,
    opening_cash_syp: Decimal | int | str,
    audit_context: AuditContext | None = None,
) -> POSShift:
    locked_register = (
        POSRegister.objects.select_for_update()
        .select_related("organization", "branch", "warehouse")
        .get(pk=register.pk)
    )
    _validate_employee(locked_register.organization, cashier)
    if not locked_register.is_active:
        raise ValidationError({"register_id": "The register is inactive."})
    if POSShift.objects.filter(
        organization=locked_register.organization,
        cashier=cashier,
        status=POSShift.Status.OPEN,
    ).exists():
        raise ValidationError({"cashier": "This employee already has an open shift."})
    if POSShift.objects.filter(
        register=locked_register,
        status=POSShift.Status.OPEN,
    ).exists():
        raise ValidationError({"register_id": "This register already has an open shift."})
    shift = POSShift(
        organization=locked_register.organization,
        register=locked_register,
        cashier=cashier,
        opening_cash_syp=_money(opening_cash_syp, "opening_cash_syp"),
    )
    shift.full_clean()
    shift.save(force_insert=True)
    record_audit_event(
        organization=shift.organization,
        actor=cashier,
        action="pos.shift.opened",
        resource_type="pos.shift",
        resource_id=shift.id,
        new_values=_shift_values(shift),
        context=audit_context,
    )
    return shift


@transaction.atomic
def close_pos_shift(
    shift: POSShift,
    *,
    actual_cash_syp: Decimal | int | str,
    closing_note: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> POSShift:
    locked = (
        POSShift.objects.select_for_update()
        .select_related("organization", "register", "cashier")
        .get(pk=shift.pk)
    )
    _validate_employee(locked.organization, performed_by)
    if locked.status != POSShift.Status.OPEN:
        raise ValidationError({"shift": "This shift is already closed."})
    old_values = _shift_values(locked)
    actual = _money(actual_cash_syp, "actual_cash_syp")
    if actual < 0:
        raise ValidationError({"actual_cash_syp": "Actual cash cannot be negative."})
    expected = locked.expected_cash_syp
    locked.status = POSShift.Status.CLOSED
    locked.actual_cash_syp = actual
    locked.difference_syp = actual - expected
    locked.closing_note = closing_note
    locked.closed_at = timezone.now()
    locked.closed_by = performed_by
    locked.full_clean()
    locked.save(
        update_fields=(
            "status",
            "actual_cash_syp",
            "difference_syp",
            "closing_note",
            "closed_at",
            "closed_by",
            "updated_at",
        )
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="pos.shift.closed",
        resource_type="pos.shift",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_shift_values(locked),
        context=audit_context,
    )
    return locked


def quote_pos_sale(
    shift: POSShift,
    *,
    cashier: EmployeeProfile,
    lines: Iterable[POSLineInput],
    lock_inventory: bool = False,
) -> POSQuote:
    _validate_employee(shift.organization, cashier)
    if shift.status != POSShift.Status.OPEN:
        raise ValidationError({"shift": "Open a shift before creating a sale."})
    if shift.cashier_id != cashier.id:
        raise ValidationError({"shift": "This shift belongs to another cashier."})
    rate = _active_rate(shift.organization)
    exchange_rate = rate.usd_to_syp if rate is not None else Decimal("1.0000")
    raw_lines = tuple(lines)
    prepared = tuple(
        prepare_order_lines(
            organization=shift.organization,
            warehouse=shift.register.warehouse,
            lines=(
                OrderLineInput(variant_id=line.variant_id, quantity=line.quantity)
                for line in raw_lines
            ),
            exchange_rate=exchange_rate,
            lock_inventory=lock_inventory,
        )
    )
    if rate is None and any(
        line.original_currency == ProductVariant.Currency.USD for line in prepared
    ):
        raise ValidationError({"exchange_rate": "Set an active USD to SYP exchange rate first."})
    for line in prepared:
        if line.quantity > line.balance.available:
            product_reference = line.variant.barcode or line.variant.sku
            raise ValidationError({"lines": f"Insufficient stock for barcode {product_reference}."})
    pricing = calculate_checkout_pricing(
        organization=shift.organization,
        customer=None,
        lines=(
            PricingLineInput(
                variant=line.variant,
                quantity=line.quantity,
                unit_price_syp=line.unit_price_syp,
                gross_syp=line.line_total_syp,
            )
            for line in prepared
        ),
    )
    return POSQuote(prepared_lines=prepared, pricing=pricing, exchange_rate=exchange_rate)


def _next_sale_number(organization: Organization) -> str:
    sequence, _created = POSSaleSequence.objects.get_or_create(
        organization=organization,
        defaults={"next_number": 1},
    )
    locked = POSSaleSequence.objects.select_for_update().get(pk=sequence.pk)
    number = locked.next_number
    locked.next_number += 1
    locked.full_clean()
    locked.save(update_fields=("next_number", "updated_at"))
    return f"POS-{number:08d}"


def _next_return_number(organization: Organization) -> str:
    sequence, _created = POSReturnSequence.objects.get_or_create(
        organization=organization,
        defaults={"next_number": 1},
    )
    locked = POSReturnSequence.objects.select_for_update().get(pk=sequence.pk)
    number = locked.next_number
    locked.next_number += 1
    locked.full_clean()
    locked.save(update_fields=("next_number", "updated_at"))
    return f"POS-RET-{number:08d}"


def _discount_snapshot(pricing: CheckoutPricing) -> list[dict[str, Any]]:
    return [
        {
            "source": application.source,
            "source_id": str(application.source_id) if application.source_id else None,
            "name_ar": application.name_ar,
            "name_en": application.name_en,
            "discount_type": application.discount_type,
            "amount_syp": str(application.amount_syp),
            "rule": application.rule_snapshot,
        }
        for application in pricing.applications
    ]


@transaction.atomic
def create_pos_sale(
    *,
    organization: Organization,
    shift: POSShift,
    cashier: EmployeeProfile,
    lines: Iterable[POSLineInput],
    amount_tendered_syp: Decimal | int | str,
    idempotency_key: UUID,
    audit_context: AuditContext | None = None,
) -> POSSale:
    existing = (
        POSSale.objects.select_related("shift", "register", "warehouse", "cashier")
        .prefetch_related("lines")
        .filter(organization=organization, idempotency_key=idempotency_key)
        .first()
    )
    if existing is not None:
        if existing.shift_id != shift.id:
            raise ValidationError({"idempotency_key": "This sale key belongs to another shift."})
        return existing

    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    existing = (
        POSSale.objects.select_related("shift", "register", "warehouse", "cashier")
        .prefetch_related("lines")
        .filter(organization=locked_organization, idempotency_key=idempotency_key)
        .first()
    )
    if existing is not None:
        if existing.shift_id != shift.id:
            raise ValidationError({"idempotency_key": "This sale key belongs to another shift."})
        return existing
    locked_shift = (
        POSShift.objects.select_for_update()
        .select_related("organization", "register", "register__warehouse", "cashier")
        .get(pk=shift.pk, organization=locked_organization)
    )
    quote = quote_pos_sale(
        locked_shift,
        cashier=cashier,
        lines=tuple(lines),
        lock_inventory=True,
    )
    tendered = _money(amount_tendered_syp, "amount_tendered_syp")
    if tendered < quote.pricing.net_products_syp:
        raise ValidationError({"amount_tendered_syp": "The tendered amount is insufficient."})
    sale = POSSale(
        organization=locked_organization,
        shift=locked_shift,
        register=locked_shift.register,
        warehouse=locked_shift.register.warehouse,
        cashier=cashier,
        sale_number=_next_sale_number(locked_organization),
        idempotency_key=idempotency_key,
        exchange_rate_usd_to_syp=quote.exchange_rate,
        subtotal_syp=quote.pricing.subtotal_syp,
        discount_syp=quote.pricing.discount_syp,
        total_syp=quote.pricing.net_products_syp,
        amount_tendered_syp=tendered,
        change_syp=tendered - quote.pricing.net_products_syp,
        discount_snapshot=_discount_snapshot(quote.pricing),
    )
    sale.full_clean()
    sale.save(force_insert=True)
    priced = {line.variant_id: line for line in quote.pricing.lines}
    for index, prepared in enumerate(quote.prepared_lines):
        pricing = priced[prepared.variant.id]
        line = POSSaleLine(
            organization=locked_organization,
            sale=sale,
            variant=prepared.variant,
            quantity=prepared.quantity,
            original_unit_price=prepared.original_unit_price,
            original_currency=prepared.original_currency,
            exchange_rate_usd_to_syp=prepared.exchange_rate_usd_to_syp,
            unit_price_syp=prepared.unit_price_syp,
            gross_syp=pricing.gross_syp,
            discount_syp=pricing.discount_syp,
            line_total_syp=pricing.net_syp,
            product_name_ar=prepared.variant.product.name_ar,
            product_name_en=prepared.variant.product.name_en,
            variant_name_ar=prepared.variant.name_ar,
            variant_name_en=prepared.variant.name_en,
            sku=prepared.variant.sku,
            barcode=prepared.variant.barcode,
            unit=prepared.variant.unit,
            unit_value=prepared.variant.unit_value,
            sale_type=prepared.variant.sale_type,
            sort_order=index,
        )
        line.full_clean()
        line.save(force_insert=True)
        record_direct_sale(
            prepared.balance,
            quantity=prepared.quantity,
            reason=f"POS sale {sale.sale_number}",
            performed_by=cashier,
            reference_type="pos.sale",
            reference_id=str(sale.id),
            audit_context=audit_context,
        )

    cash_movement = POSCashMovement(
        organization=locked_organization,
        shift=locked_shift,
        movement_type=POSCashMovement.Type.SALE,
        amount_syp=sale.total_syp,
        reason=f"Cash sale {sale.sale_number}",
        sale=sale,
        performed_by=cashier,
    )
    cash_movement.full_clean()
    cash_movement.save(force_insert=True)
    locked_shift.cash_sales_syp += sale.total_syp
    locked_shift.full_clean()
    locked_shift.save(update_fields=("cash_sales_syp", "updated_at"))
    record_audit_event(
        organization=locked_organization,
        actor=cashier,
        action="pos.sale.completed",
        resource_type="pos.sale",
        resource_id=sale.id,
        new_values={
            "sale_number": sale.sale_number,
            "shift_id": str(locked_shift.id),
            "subtotal_syp": sale.subtotal_syp,
            "discount_syp": sale.discount_syp,
            "total_syp": sale.total_syp,
            "amount_tendered_syp": sale.amount_tendered_syp,
            "change_syp": sale.change_syp,
        },
        metadata={"line_count": len(quote.prepared_lines)},
        context=audit_context,
    )
    return sale


@transaction.atomic
def create_pos_return(
    sale: POSSale,
    *,
    shift: POSShift,
    lines: Iterable[POSReturnLineInput],
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> POSReturn:
    locked_shift = (
        POSShift.objects.select_for_update()
        .select_related("organization", "register", "cashier")
        .get(pk=shift.pk)
    )
    _validate_employee(locked_shift.organization, performed_by)
    if locked_shift.status != POSShift.Status.OPEN:
        raise ValidationError({"shift": "Returns require an open shift."})
    if locked_shift.cashier_id != performed_by.id:
        raise ValidationError({"shift": "This shift belongs to another cashier."})

    locked_sale = (
        POSSale.objects.select_for_update()
        .select_related("organization", "warehouse")
        .get(pk=sale.pk, organization=locked_shift.organization)
    )
    if locked_sale.status == POSSale.Status.REFUNDED:
        raise ValidationError({"sale": "This sale was already returned in full."})
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise ValidationError({"reason": "A return reason is required."})
    requested_lines = list(lines)
    if not requested_lines:
        raise ValidationError({"lines": "Select at least one item to return."})
    requested_ids = [line.sale_line_id for line in requested_lines]
    if len(set(requested_ids)) != len(requested_ids):
        raise ValidationError({"lines": "Each sale line can appear only once."})

    sale_lines = list(
        POSSaleLine.objects.select_for_update()
        .filter(sale=locked_sale)
        .select_related("variant")
        .order_by("sort_order", "id")
    )
    line_by_id = {line.id: line for line in sale_lines}
    if any(line_id not in line_by_id for line_id in requested_ids):
        raise ValidationError({"lines": "One or more lines do not belong to this sale."})

    prepared: list[tuple[POSSaleLine, Decimal, str, Decimal, Decimal]] = []
    total_refund = Decimal("0.00")
    for item in requested_lines:
        sale_line = line_by_id[item.sale_line_id]
        quantity = item.quantity.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        if quantity <= 0 or quantity != item.quantity:
            raise ValidationError({"quantity": "Return quantity must be a positive 0.001 step."})
        if item.condition not in POSReturnLine.Condition.values:
            raise ValidationError({"condition": "Unknown return item condition."})
        remaining_quantity = sale_line.quantity - sale_line.returned_quantity
        if quantity > remaining_quantity:
            raise ValidationError(
                {
                    "quantity": (
                        f"Return quantity for {sale_line.product_name_en} exceeds "
                        f"the remaining {remaining_quantity}."
                    )
                }
            )
        remaining_refund = sale_line.line_total_syp - sale_line.refunded_syp
        if quantity == remaining_quantity:
            refund_amount = remaining_refund
        else:
            refund_amount = (sale_line.line_total_syp * quantity / sale_line.quantity).quantize(
                MONEY_STEP, rounding=ROUND_HALF_UP
            )
            refund_amount = min(refund_amount, remaining_refund)
        unit_refund = (refund_amount / quantity).quantize(MONEY_STEP, rounding=ROUND_HALF_UP)
        prepared.append((sale_line, quantity, item.condition, unit_refund, refund_amount))
        total_refund += refund_amount

    if total_refund > locked_shift.expected_cash_syp:
        raise ValidationError(
            {"refund": "The drawer does not contain enough cash for this refund."}
        )

    return_record = POSReturn(
        organization=locked_sale.organization,
        sale=locked_sale,
        shift=locked_shift,
        return_number=_next_return_number(locked_sale.organization),
        reason=normalized_reason,
        total_refund_syp=total_refund,
        processed_by=performed_by,
    )
    return_record.full_clean()
    return_record.save(force_insert=True)

    balances = {
        balance.variant_id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(
            organization=locked_sale.organization,
            warehouse=locked_sale.warehouse,
            variant_id__in=[line.variant_id for line, *_rest in prepared],
        )
        .order_by("id")
    }
    if len(balances) != len({line.variant_id for line, *_rest in prepared}):
        raise ValidationError({"inventory": "Inventory balance is missing for a returned item."})

    audit_lines: list[dict[str, object]] = []
    movement_reason = (
        f"POS return {return_record.return_number} for {locked_sale.sale_number}: "
        f"{normalized_reason}"
    )
    for sale_line, quantity, condition, unit_refund, refund_amount in prepared:
        return_line = POSReturnLine(
            organization=locked_sale.organization,
            pos_return=return_record,
            sale_line=sale_line,
            variant=sale_line.variant,
            quantity=quantity,
            condition=condition,
            unit_refund_syp=unit_refund,
            refund_amount_syp=refund_amount,
            product_name_ar=sale_line.product_name_ar,
            product_name_en=sale_line.product_name_en,
            variant_name_ar=sale_line.variant_name_ar,
            variant_name_en=sale_line.variant_name_en,
            sku=sale_line.sku,
            barcode=sale_line.barcode,
            unit=sale_line.unit,
            unit_value=sale_line.unit_value,
            sort_order=sale_line.sort_order,
        )
        return_line.full_clean()
        return_line.save(force_insert=True)
        balance = balances[sale_line.variant_id]
        if condition == POSReturnLine.Condition.SALEABLE:
            return_saleable_stock(
                balance,
                quantity=quantity,
                reason=movement_reason,
                performed_by=performed_by,
                reference_type="pos.return",
                reference_id=str(return_record.id),
                audit_context=audit_context,
            )
        else:
            record_damaged_return(
                balance,
                quantity=quantity,
                reason=movement_reason,
                performed_by=performed_by,
                reference_type="pos.return",
                reference_id=str(return_record.id),
                audit_context=audit_context,
            )
        sale_line.returned_quantity += quantity
        sale_line.refunded_syp += refund_amount
        sale_line.full_clean()
        sale_line.save(update_fields=("returned_quantity", "refunded_syp", "updated_at"))
        audit_lines.append(
            {
                "sale_line_id": sale_line.id,
                "variant_id": sale_line.variant_id,
                "quantity": quantity,
                "condition": condition,
                "refund_amount_syp": refund_amount,
            }
        )

    if total_refund > 0:
        movement = POSCashMovement(
            organization=locked_sale.organization,
            shift=locked_shift,
            movement_type=POSCashMovement.Type.REFUND,
            amount_syp=total_refund,
            reason=f"Cash refund {return_record.return_number}",
            sale=locked_sale,
            pos_return=return_record,
            performed_by=performed_by,
        )
        movement.full_clean()
        movement.save(force_insert=True)
    locked_shift.cash_refunds_syp += total_refund
    locked_shift.full_clean()
    locked_shift.save(update_fields=("cash_refunds_syp", "updated_at"))

    locked_sale.refunded_syp += total_refund
    all_returned = all(line.returned_quantity == line.quantity for line in sale_lines)
    locked_sale.status = (
        POSSale.Status.REFUNDED if all_returned else POSSale.Status.PARTIALLY_REFUNDED
    )
    locked_sale.full_clean()
    locked_sale.save(update_fields=("refunded_syp", "status", "updated_at"))
    record_audit_event(
        organization=locked_sale.organization,
        actor=performed_by,
        action="pos.return.created",
        resource_type="pos.return",
        resource_id=return_record.id,
        new_values={
            "return_number": return_record.return_number,
            "sale_id": str(locked_sale.id),
            "sale_number": locked_sale.sale_number,
            "shift_id": str(locked_shift.id),
            "total_refund_syp": total_refund,
            "reason": normalized_reason,
        },
        metadata={"lines": audit_lines},
        context=audit_context,
    )
    return return_record


@transaction.atomic
def record_manual_cash_movement(
    shift: POSShift,
    *,
    movement_type: str,
    amount_syp: Decimal | int | str,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> POSCashMovement:
    locked = (
        POSShift.objects.select_for_update()
        .select_related("organization", "register", "cashier")
        .get(pk=shift.pk)
    )
    _validate_employee(locked.organization, performed_by)
    if locked.status != POSShift.Status.OPEN:
        raise ValidationError({"shift": "Cash movements require an open shift."})
    if locked.cashier_id != performed_by.id:
        raise ValidationError({"shift": "This shift belongs to another cashier."})
    if movement_type not in {POSCashMovement.Type.CASH_IN, POSCashMovement.Type.CASH_OUT}:
        raise ValidationError({"movement_type": "Only cash-in or cash-out is allowed here."})
    amount = _money(amount_syp, "amount_syp")
    if amount <= 0:
        raise ValidationError({"amount_syp": "The amount must be greater than zero."})
    if not reason.strip():
        raise ValidationError({"reason": "A reason is required."})
    if movement_type == POSCashMovement.Type.CASH_OUT and amount > locked.expected_cash_syp:
        raise ValidationError({"amount_syp": "Cash-out exceeds the expected drawer balance."})
    movement = POSCashMovement(
        organization=locked.organization,
        shift=locked,
        movement_type=movement_type,
        amount_syp=amount,
        reason=reason,
        performed_by=performed_by,
    )
    movement.full_clean()
    movement.save(force_insert=True)
    if movement_type == POSCashMovement.Type.CASH_IN:
        locked.cash_in_syp += amount
    else:
        locked.cash_out_syp += amount
    locked.full_clean()
    locked.save(update_fields=("cash_in_syp", "cash_out_syp", "updated_at"))
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action=f"pos.cash.{movement_type}",
        resource_type="pos.cash_movement",
        resource_id=movement.id,
        new_values={
            "shift_id": str(locked.id),
            "movement_type": movement_type,
            "amount_syp": amount,
            "reason": movement.reason,
        },
        context=audit_context,
    )
    return movement
