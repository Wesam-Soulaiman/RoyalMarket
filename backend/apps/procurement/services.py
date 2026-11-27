from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import ProductVariant
from apps.inventory.models import InventoryBalance, StockMovement
from apps.inventory.services import apply_stock_movement, ensure_variant_balances
from apps.organizations.models import Organization, Warehouse
from apps.procurement.models import MONEY_STEP, PurchaseInvoice, PurchaseInvoiceLine, Supplier

QUANTITY_STEP = Decimal("0.001")


@dataclass(frozen=True, slots=True)
class PurchaseLineInput:
    variant_id: UUID
    quantity: Decimal
    unit_cost_usd: Decimal
    nearest_expiry_date: date | None = None
    notes: str = ""
    sort_order: int = 0


@dataclass(frozen=True, slots=True)
class PreparedPurchaseLine:
    variant: ProductVariant
    quantity: Decimal
    unit_cost_usd: Decimal
    line_total_usd: Decimal
    nearest_expiry_date: date | None
    notes: str
    sort_order: int


def _decimal(
    value: Decimal | int | str,
    *,
    field: str,
    step: Decimal,
    allow_zero: bool = True,
) -> Decimal:
    try:
        raw_value = Decimal(str(value))
        normalized = raw_value.quantize(step, rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValidationError({field: "Enter a valid decimal value."}) from exc
    if raw_value != normalized:
        exponent = step.as_tuple().exponent
        decimal_places = abs(exponent) if isinstance(exponent, int) else 0
        raise ValidationError({field: f"Value supports at most {decimal_places} decimal places."})
    if normalized < 0 or (not allow_zero and normalized == 0):
        comparison = "greater than zero" if not allow_zero else "zero or greater"
        raise ValidationError({field: f"Value must be {comparison}."})
    return normalized


def _supplier_values(supplier: Supplier) -> dict[str, object]:
    return {
        "name_ar": supplier.name_ar,
        "name_en": supplier.name_en,
        "contact_name": supplier.contact_name,
        "phone_number": supplier.phone_number,
        "whatsapp_number": supplier.whatsapp_number,
        "email": supplier.email,
        "address_ar": supplier.address_ar,
        "address_en": supplier.address_en,
        "notes": supplier.notes,
        "opening_balance_usd": supplier.opening_balance_usd,
        "is_active": supplier.is_active,
    }


def _invoice_values(invoice: PurchaseInvoice) -> dict[str, object]:
    return {
        "supplier_id": invoice.supplier_id,
        "warehouse_id": invoice.warehouse_id,
        "supplier_invoice_number": invoice.supplier_invoice_number,
        "invoice_date": invoice.invoice_date,
        "status": invoice.status,
        "subtotal_usd": invoice.subtotal_usd,
        "discount_usd": invoice.discount_usd,
        "total_usd": invoice.total_usd,
        "paid_usd": invoice.paid_usd,
        "remaining_usd": invoice.remaining_usd,
        "notes": invoice.notes,
        "received_at": invoice.received_at,
        "cancelled_at": invoice.cancelled_at,
        "cancellation_reason": invoice.cancellation_reason,
    }


def _validate_actor(
    organization: Organization,
    employee: EmployeeProfile | None,
) -> None:
    if employee is not None and employee.organization_id != organization.id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})


@transaction.atomic
def create_supplier(
    *,
    organization: Organization,
    name_ar: str,
    name_en: str,
    contact_name: str = "",
    phone_number: str = "",
    whatsapp_number: str = "",
    email: str = "",
    address_ar: str = "",
    address_en: str = "",
    notes: str = "",
    opening_balance_usd: Decimal | int | str = Decimal("0"),
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Supplier:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    _validate_actor(locked_organization, performed_by)
    supplier = Supplier(
        organization=locked_organization,
        name_ar=name_ar,
        name_en=name_en,
        contact_name=contact_name,
        phone_number=phone_number,
        whatsapp_number=whatsapp_number,
        email=email,
        address_ar=address_ar,
        address_en=address_en,
        notes=notes,
        opening_balance_usd=_decimal(
            opening_balance_usd,
            field="opening_balance_usd",
            step=MONEY_STEP,
        ),
    )
    supplier.full_clean()
    supplier.save(force_insert=True)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="procurement.supplier.created",
        resource_type="procurement.supplier",
        resource_id=supplier.id,
        new_values=_supplier_values(supplier),
        context=audit_context,
    )
    return supplier


@transaction.atomic
def update_supplier(
    supplier: Supplier,
    *,
    name_ar: str,
    name_en: str,
    contact_name: str,
    phone_number: str,
    whatsapp_number: str,
    email: str,
    address_ar: str,
    address_en: str,
    notes: str,
    opening_balance_usd: Decimal | int | str,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Supplier:
    locked = Supplier.objects.select_for_update().select_related("organization").get(pk=supplier.pk)
    _validate_actor(locked.organization, performed_by)
    old_values = _supplier_values(locked)
    locked.name_ar = name_ar
    locked.name_en = name_en
    locked.contact_name = contact_name
    locked.phone_number = phone_number
    locked.whatsapp_number = whatsapp_number
    locked.email = email
    locked.address_ar = address_ar
    locked.address_en = address_en
    locked.notes = notes
    locked.opening_balance_usd = _decimal(
        opening_balance_usd,
        field="opening_balance_usd",
        step=MONEY_STEP,
    )
    locked.full_clean()
    locked.save()
    new_values = _supplier_values(locked)
    if old_values != new_values:
        record_audit_event(
            organization=locked.organization,
            actor=performed_by,
            action="procurement.supplier.updated",
            resource_type="procurement.supplier",
            resource_id=locked.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked


@transaction.atomic
def set_supplier_active(
    supplier: Supplier,
    *,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Supplier:
    locked = Supplier.objects.select_for_update().select_related("organization").get(pk=supplier.pk)
    _validate_actor(locked.organization, performed_by)
    if locked.is_active == is_active:
        return locked
    old_value = locked.is_active
    locked.is_active = is_active
    locked.save(update_fields=("is_active", "updated_at"))
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action=(
            "procurement.supplier.activated" if is_active else "procurement.supplier.deactivated"
        ),
        resource_type="procurement.supplier",
        resource_id=locked.id,
        old_values={"is_active": old_value},
        new_values={"is_active": is_active},
        context=audit_context,
    )
    return locked


def _prepare_lines(
    *,
    organization: Organization,
    lines: Iterable[PurchaseLineInput],
) -> list[PreparedPurchaseLine]:
    raw_lines = list(lines)
    if not raw_lines:
        raise ValidationError({"lines": "A purchase invoice requires at least one line."})
    variant_ids = [line.variant_id for line in raw_lines]
    if len(variant_ids) != len(set(variant_ids)):
        raise ValidationError({"lines": "A product variant cannot appear more than once."})
    variants = {
        variant.id: variant
        for variant in ProductVariant.objects.select_related("product").filter(
            organization=organization,
            id__in=variant_ids,
            is_active=True,
            product__is_active=True,
        )
    }
    if len(variants) != len(variant_ids):
        raise ValidationError({"lines": "One or more product variants are unavailable."})

    prepared: list[PreparedPurchaseLine] = []
    for line in raw_lines:
        quantity = _decimal(
            line.quantity,
            field="quantity",
            step=QUANTITY_STEP,
            allow_zero=False,
        )
        unit_cost = _decimal(
            line.unit_cost_usd,
            field="unit_cost_usd",
            step=MONEY_STEP,
        )
        prepared.append(
            PreparedPurchaseLine(
                variant=variants[line.variant_id],
                quantity=quantity,
                unit_cost_usd=unit_cost,
                line_total_usd=(quantity * unit_cost).quantize(
                    MONEY_STEP,
                    rounding=ROUND_HALF_UP,
                ),
                nearest_expiry_date=line.nearest_expiry_date,
                notes=line.notes.strip(),
                sort_order=line.sort_order,
            )
        )
    return prepared


def _validate_invoice_relations(
    *,
    organization: Organization,
    supplier: Supplier,
    warehouse: Warehouse,
    require_active: bool,
) -> None:
    errors: dict[str, str] = {}
    if supplier.organization_id != organization.id:
        errors["supplier_id"] = "The supplier belongs to another organization."
    elif require_active and not supplier.is_active:
        errors["supplier_id"] = "The supplier must be active."
    if warehouse.organization_id != organization.id:
        errors["warehouse_id"] = "The warehouse belongs to another organization."
    elif require_active and not warehouse.is_active:
        errors["warehouse_id"] = "The warehouse must be active."
    if errors:
        raise ValidationError(errors)


def _save_prepared_lines(
    invoice: PurchaseInvoice,
    prepared_lines: list[PreparedPurchaseLine],
) -> None:
    for line in prepared_lines:
        record = PurchaseInvoiceLine(
            organization=invoice.organization,
            invoice=invoice,
            variant=line.variant,
            quantity=line.quantity,
            unit_cost_usd=line.unit_cost_usd,
            line_total_usd=line.line_total_usd,
            nearest_expiry_date=line.nearest_expiry_date,
            notes=line.notes,
            sort_order=line.sort_order,
            variant_name_ar=line.variant.name_ar,
            variant_name_en=line.variant.name_en,
            sku=line.variant.sku,
            barcode=line.variant.barcode,
            unit=line.variant.unit,
            unit_value=line.variant.unit_value,
        )
        record.full_clean()
        record.save(force_insert=True)


def _set_invoice_amounts(
    invoice: PurchaseInvoice,
    *,
    subtotal_usd: Decimal,
    discount_usd: Decimal | int | str,
    paid_usd: Decimal | int | str,
) -> None:
    normalized_discount = _decimal(discount_usd, field="discount_usd", step=MONEY_STEP)
    normalized_paid = _decimal(paid_usd, field="paid_usd", step=MONEY_STEP)
    if normalized_discount > subtotal_usd:
        raise ValidationError({"discount_usd": "The discount cannot exceed the subtotal."})
    total = subtotal_usd - normalized_discount
    if normalized_paid > total:
        raise ValidationError({"paid_usd": "The paid amount cannot exceed the total."})
    invoice.subtotal_usd = subtotal_usd
    invoice.discount_usd = normalized_discount
    invoice.total_usd = total
    invoice.paid_usd = normalized_paid
    invoice.remaining_usd = total - normalized_paid


@transaction.atomic
def create_purchase_invoice(
    *,
    organization: Organization,
    supplier: Supplier,
    warehouse: Warehouse,
    supplier_invoice_number: str,
    invoice_date: date,
    lines: Iterable[PurchaseLineInput],
    discount_usd: Decimal | int | str = Decimal("0"),
    paid_usd: Decimal | int | str = Decimal("0"),
    notes: str = "",
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> PurchaseInvoice:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    _validate_actor(locked_organization, performed_by)
    _validate_invoice_relations(
        organization=locked_organization,
        supplier=supplier,
        warehouse=warehouse,
        require_active=True,
    )
    prepared_lines = _prepare_lines(organization=locked_organization, lines=lines)
    invoice = PurchaseInvoice(
        organization=locked_organization,
        supplier=supplier,
        warehouse=warehouse,
        supplier_invoice_number=supplier_invoice_number,
        invoice_date=invoice_date,
        notes=notes,
        created_by=performed_by,
    )
    subtotal = sum((line.line_total_usd for line in prepared_lines), Decimal("0.0000"))
    _set_invoice_amounts(
        invoice,
        subtotal_usd=subtotal,
        discount_usd=discount_usd,
        paid_usd=paid_usd,
    )
    invoice.full_clean()
    invoice.save(force_insert=True)
    _save_prepared_lines(invoice, prepared_lines)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="procurement.purchase_invoice.created",
        resource_type="procurement.purchase_invoice",
        resource_id=invoice.id,
        new_values=_invoice_values(invoice),
        metadata={"line_count": len(prepared_lines)},
        context=audit_context,
    )
    return invoice


@transaction.atomic
def update_purchase_invoice(
    invoice: PurchaseInvoice,
    *,
    supplier: Supplier,
    warehouse: Warehouse,
    supplier_invoice_number: str,
    invoice_date: date,
    lines: Iterable[PurchaseLineInput],
    discount_usd: Decimal | int | str,
    paid_usd: Decimal | int | str,
    notes: str,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> PurchaseInvoice:
    locked = (
        PurchaseInvoice.objects.select_for_update()
        .select_related("organization", "supplier", "warehouse")
        .get(pk=invoice.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status != PurchaseInvoice.Status.DRAFT:
        raise ValidationError({"status": "Only draft purchase invoices can be edited."})
    _validate_invoice_relations(
        organization=locked.organization,
        supplier=supplier,
        warehouse=warehouse,
        require_active=True,
    )
    prepared_lines = _prepare_lines(organization=locked.organization, lines=lines)
    old_values = _invoice_values(locked)
    locked.supplier = supplier
    locked.warehouse = warehouse
    locked.supplier_invoice_number = supplier_invoice_number
    locked.invoice_date = invoice_date
    locked.notes = notes
    subtotal = sum((line.line_total_usd for line in prepared_lines), Decimal("0.0000"))
    _set_invoice_amounts(
        locked,
        subtotal_usd=subtotal,
        discount_usd=discount_usd,
        paid_usd=paid_usd,
    )
    locked.full_clean()
    locked.save()
    PurchaseInvoiceLine.objects.filter(invoice=locked).delete()
    _save_prepared_lines(locked, prepared_lines)
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="procurement.purchase_invoice.updated",
        resource_type="procurement.purchase_invoice",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_invoice_values(locked),
        metadata={"line_count": len(prepared_lines)},
        context=audit_context,
    )
    return locked


@transaction.atomic
def cancel_purchase_invoice(
    invoice: PurchaseInvoice,
    *,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> PurchaseInvoice:
    locked = (
        PurchaseInvoice.objects.select_for_update()
        .select_related("organization")
        .get(pk=invoice.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status != PurchaseInvoice.Status.DRAFT:
        raise ValidationError({"status": "Only draft purchase invoices can be cancelled."})
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise ValidationError({"reason": "A cancellation reason is required."})
    old_values = _invoice_values(locked)
    locked.status = PurchaseInvoice.Status.CANCELLED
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
        action="procurement.purchase_invoice.cancelled",
        resource_type="procurement.purchase_invoice",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_invoice_values(locked),
        context=audit_context,
    )
    return locked


def _weighted_average_cost(
    *,
    old_quantity: Decimal,
    old_cost: Decimal,
    received_quantity: Decimal,
    received_cost: Decimal,
) -> Decimal:
    new_quantity = old_quantity + received_quantity
    if new_quantity <= 0:
        return received_cost
    return (
        ((old_quantity * old_cost) + (received_quantity * received_cost)) / new_quantity
    ).quantize(MONEY_STEP, rounding=ROUND_HALF_UP)


@transaction.atomic
def receive_purchase_invoice(
    invoice: PurchaseInvoice,
    *,
    idempotency_key: UUID,
    performed_by: EmployeeProfile | None,
    audit_context: AuditContext | None = None,
) -> PurchaseInvoice:
    locked = (
        PurchaseInvoice.objects.select_for_update()
        .select_related("organization", "supplier", "warehouse")
        .get(pk=invoice.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status == PurchaseInvoice.Status.RECEIVED:
        if locked.receipt_idempotency_key == idempotency_key:
            return locked
        raise ValidationError({"status": "This purchase invoice has already been received."})
    if locked.status != PurchaseInvoice.Status.DRAFT:
        raise ValidationError({"status": "Only draft purchase invoices can be received."})
    duplicate_key = PurchaseInvoice.objects.filter(
        organization=locked.organization,
        receipt_idempotency_key=idempotency_key,
    ).exclude(pk=locked.pk)
    if duplicate_key.exists():
        raise ValidationError({"idempotency_key": "This idempotency key is already in use."})

    lines = list(
        PurchaseInvoiceLine.objects.select_related("variant", "variant__product")
        .filter(invoice=locked)
        .order_by("variant_id", "id")
    )
    if not lines:
        raise ValidationError({"lines": "The purchase invoice has no lines to receive."})

    old_values = _invoice_values(locked)
    for line in lines:
        variant = ProductVariant.objects.select_for_update().get(
            pk=line.variant_id,
            organization=locked.organization,
        )
        ensure_variant_balances(variant)
        locked_balances = list(
            InventoryBalance.objects.select_for_update()
            .filter(organization=locked.organization, variant=variant)
            .order_by("id")
        )
        target_balance = next(
            (balance for balance in locked_balances if balance.warehouse_id == locked.warehouse_id),
            None,
        )
        if target_balance is None:
            raise ValidationError({"warehouse": "No inventory balance exists for this warehouse."})
        old_total_quantity = sum(
            (balance.on_hand for balance in locked_balances),
            Decimal("0.000"),
        )
        old_cost = variant.purchase_cost_usd
        new_cost = _weighted_average_cost(
            old_quantity=old_total_quantity,
            old_cost=old_cost,
            received_quantity=line.quantity,
            received_cost=line.unit_cost_usd,
        )
        updated_balance, _movement = apply_stock_movement(
            target_balance,
            movement_type=StockMovement.Type.PURCHASE_RECEIPT,
            on_hand_delta=line.quantity,
            reason=f"Purchase receipt {locked.supplier_invoice_number or str(locked.id)[:8]}",
            performed_by=performed_by,
            reference_type="procurement.purchase_invoice",
            reference_id=str(locked.id),
            audit_context=audit_context,
        )
        if line.nearest_expiry_date is not None and (
            updated_balance.nearest_expiry_date is None
            or line.nearest_expiry_date < updated_balance.nearest_expiry_date
        ):
            updated_balance.nearest_expiry_date = line.nearest_expiry_date
            updated_balance.full_clean()
            updated_balance.save(update_fields=("nearest_expiry_date", "updated_at"))

        if new_cost != old_cost:
            variant.purchase_cost_usd = new_cost
            variant.full_clean()
            variant.save(update_fields=("purchase_cost_usd", "updated_at"))
            record_audit_event(
                organization=locked.organization,
                actor=performed_by,
                action="procurement.variant.average_cost_updated",
                resource_type="catalog.product_variant",
                resource_id=variant.id,
                old_values={"purchase_cost_usd": old_cost},
                new_values={"purchase_cost_usd": new_cost},
                metadata={"purchase_invoice_id": locked.id},
                context=audit_context,
            )

    locked.status = PurchaseInvoice.Status.RECEIVED
    locked.received_by = performed_by
    locked.received_at = timezone.now()
    locked.receipt_idempotency_key = idempotency_key
    locked.full_clean()
    locked.save(
        update_fields=(
            "status",
            "received_by",
            "received_at",
            "receipt_idempotency_key",
            "updated_at",
        )
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="procurement.purchase_invoice.received",
        resource_type="procurement.purchase_invoice",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_invoice_values(locked),
        metadata={"line_count": len(lines)},
        context=audit_context,
    )
    return locked
