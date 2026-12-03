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
from apps.inventory.services import record_direct_sale
from apps.orders.models import SalesExchangeRate
from apps.orders.services import OrderLineInput, PreparedOrderLine, prepare_order_lines
from apps.organizations.models import Organization
from apps.pos.models import (
    POSCashMovement,
    POSRegister,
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
