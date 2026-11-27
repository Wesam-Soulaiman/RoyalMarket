from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CustomerProfile, EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import ProductVariant
from apps.inventory.models import InventoryBalance
from apps.inventory.services import ensure_variant_balances, release_stock, reserve_stock
from apps.orders.models import (
    CustomerAddress,
    DeliveryZone,
    Order,
    OrderLine,
    OrderSequence,
    OrderStatusEvent,
    SalesExchangeRate,
)
from apps.organizations.models import Branch, Organization, Warehouse

MONEY_STEP = Decimal("0.01")
RATE_STEP = Decimal("0.0001")
QUANTITY_STEP = Decimal("0.001")


@dataclass(frozen=True, slots=True)
class OrderLineInput:
    variant_id: UUID
    quantity: Decimal


@dataclass(frozen=True, slots=True)
class PreparedOrderLine:
    variant: ProductVariant
    balance: InventoryBalance
    quantity: Decimal
    original_unit_price: Decimal
    original_currency: str
    exchange_rate_usd_to_syp: Decimal
    unit_price_syp: Decimal
    line_total_syp: Decimal


def _decimal(
    value: Decimal | int | str,
    *,
    field: str,
    step: Decimal,
    allow_zero: bool = True,
    allow_negative: bool = False,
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
    if (not allow_negative and normalized < 0) or (not allow_zero and normalized == 0):
        comparison = "greater than zero" if not allow_zero else "zero or greater"
        raise ValidationError({field: f"Value must be {comparison}."})
    return normalized


def _validate_actor(organization: Organization, employee: EmployeeProfile | None) -> None:
    if employee is not None and employee.organization_id != organization.id:
        raise ValidationError({"performed_by": "The employee belongs to another organization."})


def _zone_values(zone: DeliveryZone) -> dict[str, object]:
    return {
        "name_ar": zone.name_ar,
        "name_en": zone.name_en,
        "delivery_fee_syp": zone.delivery_fee_syp,
        "minimum_order_syp": zone.minimum_order_syp,
        "free_delivery_threshold_syp": zone.free_delivery_threshold_syp,
        "sort_order": zone.sort_order,
        "is_active": zone.is_active,
    }


def _order_values(order: Order) -> dict[str, object]:
    return {
        "order_number": order.order_number,
        "status": order.status,
        "customer_id": order.customer_id,
        "warehouse_id": order.warehouse_id,
        "subtotal_syp": order.subtotal_syp,
        "discount_syp": order.discount_syp,
        "delivery_fee_syp": order.delivery_fee_syp,
        "total_syp": order.total_syp,
    }


@transaction.atomic
def create_delivery_zone(
    *,
    organization: Organization,
    name_ar: str,
    name_en: str,
    delivery_fee_syp: Decimal | int | str,
    minimum_order_syp: Decimal | int | str | None = None,
    free_delivery_threshold_syp: Decimal | int | str | None = None,
    sort_order: int = 0,
    is_active: bool = True,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> DeliveryZone:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    _validate_actor(locked_organization, performed_by)
    zone = DeliveryZone(
        organization=locked_organization,
        name_ar=name_ar,
        name_en=name_en,
        delivery_fee_syp=_decimal(
            delivery_fee_syp,
            field="delivery_fee_syp",
            step=MONEY_STEP,
        ),
        minimum_order_syp=(
            _decimal(minimum_order_syp, field="minimum_order_syp", step=MONEY_STEP)
            if minimum_order_syp is not None
            else None
        ),
        free_delivery_threshold_syp=(
            _decimal(
                free_delivery_threshold_syp,
                field="free_delivery_threshold_syp",
                step=MONEY_STEP,
            )
            if free_delivery_threshold_syp is not None
            else None
        ),
        sort_order=sort_order,
        is_active=is_active,
    )
    zone.full_clean()
    zone.save(force_insert=True)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="orders.delivery_zone.created",
        resource_type="orders.delivery_zone",
        resource_id=zone.id,
        new_values=_zone_values(zone),
        context=audit_context,
    )
    return zone


@transaction.atomic
def update_delivery_zone(
    zone: DeliveryZone,
    *,
    name_ar: str,
    name_en: str,
    delivery_fee_syp: Decimal | int | str,
    minimum_order_syp: Decimal | int | str | None,
    free_delivery_threshold_syp: Decimal | int | str | None,
    sort_order: int,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> DeliveryZone:
    locked = DeliveryZone.objects.select_for_update().select_related("organization").get(pk=zone.pk)
    _validate_actor(locked.organization, performed_by)
    old_values = _zone_values(locked)
    locked.name_ar = name_ar
    locked.name_en = name_en
    locked.delivery_fee_syp = _decimal(
        delivery_fee_syp,
        field="delivery_fee_syp",
        step=MONEY_STEP,
    )
    locked.minimum_order_syp = (
        _decimal(minimum_order_syp, field="minimum_order_syp", step=MONEY_STEP)
        if minimum_order_syp is not None
        else None
    )
    locked.free_delivery_threshold_syp = (
        _decimal(
            free_delivery_threshold_syp,
            field="free_delivery_threshold_syp",
            step=MONEY_STEP,
        )
        if free_delivery_threshold_syp is not None
        else None
    )
    locked.sort_order = sort_order
    locked.is_active = is_active
    locked.full_clean()
    locked.save()
    new_values = _zone_values(locked)
    if old_values != new_values:
        record_audit_event(
            organization=locked.organization,
            actor=performed_by,
            action="orders.delivery_zone.updated",
            resource_type="orders.delivery_zone",
            resource_id=locked.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked


@transaction.atomic
def set_active_exchange_rate(
    *,
    organization: Organization,
    usd_to_syp: Decimal | int | str,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> SalesExchangeRate:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    _validate_actor(locked_organization, performed_by)
    rate = _decimal(
        usd_to_syp,
        field="usd_to_syp",
        step=RATE_STEP,
        allow_zero=False,
    )
    previous = (
        SalesExchangeRate.objects.select_for_update()
        .filter(organization=locked_organization, is_active=True)
        .first()
    )
    if previous is not None and previous.usd_to_syp == rate:
        return previous
    if previous is not None:
        previous.is_active = False
        previous.save(update_fields=("is_active", "updated_at"))
    exchange_rate = SalesExchangeRate(
        organization=locked_organization,
        usd_to_syp=rate,
        created_by=performed_by,
    )
    exchange_rate.full_clean()
    exchange_rate.save(force_insert=True)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="orders.exchange_rate.changed",
        resource_type="orders.sales_exchange_rate",
        resource_id=exchange_rate.id,
        old_values={"usd_to_syp": previous.usd_to_syp if previous is not None else None},
        new_values={"usd_to_syp": exchange_rate.usd_to_syp},
        context=audit_context,
    )
    return exchange_rate


@transaction.atomic
def upsert_customer_address(
    *,
    customer: CustomerProfile,
    delivery_zone: DeliveryZone,
    latitude: Decimal | int | str,
    longitude: Decimal | int | str,
    description: str,
    floor_or_landmark: str = "",
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> CustomerAddress:
    locked_customer = (
        CustomerProfile.objects.select_for_update()
        .select_related("organization", "user")
        .get(pk=customer.pk)
    )
    _validate_actor(locked_customer.organization, performed_by)
    if delivery_zone.organization_id != locked_customer.organization_id:
        raise ValidationError(
            {"delivery_zone": "The delivery zone belongs to another organization."}
        )
    if not delivery_zone.is_active:
        raise ValidationError({"delivery_zone": "The delivery zone is inactive."})
    address = CustomerAddress.objects.select_for_update().filter(customer=locked_customer).first()
    created = address is None
    if address is None:
        address = CustomerAddress(
            organization=locked_customer.organization,
            customer=locked_customer,
        )
    address.delivery_zone = delivery_zone
    address.latitude = _decimal(
        latitude,
        field="latitude",
        step=Decimal("0.000001"),
        allow_negative=True,
    )
    address.longitude = _decimal(
        longitude,
        field="longitude",
        step=Decimal("0.000001"),
        allow_negative=True,
    )
    address.description = description
    address.floor_or_landmark = floor_or_landmark
    address.is_active = True
    address.full_clean()
    address.save()
    record_audit_event(
        organization=locked_customer.organization,
        actor=performed_by,
        action=(
            "orders.customer_address.created" if created else "orders.customer_address.updated"
        ),
        resource_type="orders.customer_address",
        resource_id=address.id,
        metadata={
            "customer_id": locked_customer.id,
            "delivery_zone_id": delivery_zone.id,
        },
        context=audit_context,
    )
    return address


def _prepare_order_lines(
    *,
    organization: Organization,
    warehouse: Warehouse,
    lines: Iterable[OrderLineInput],
    exchange_rate: Decimal,
) -> list[PreparedOrderLine]:
    raw_lines = list(lines)
    if not raw_lines:
        raise ValidationError({"lines": "An order requires at least one product."})
    variant_ids = [line.variant_id for line in raw_lines]
    if len(variant_ids) != len(set(variant_ids)):
        raise ValidationError({"lines": "A product variant cannot appear more than once."})
    variants = {
        variant.id: variant
        for variant in ProductVariant.objects.select_related("product", "product__category").filter(
            organization=organization,
            id__in=variant_ids,
            is_active=True,
            product__is_active=True,
            product__category__is_active=True,
        )
    }
    if len(variants) != len(variant_ids):
        raise ValidationError({"lines": "One or more product variants are unavailable."})
    for variant in variants.values():
        ensure_variant_balances(variant)
    balances = {
        balance.variant_id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(
            organization=organization,
            warehouse=warehouse,
            variant_id__in=variant_ids,
        )
        .order_by("id")
    }
    if len(balances) != len(variant_ids):
        raise ValidationError({"lines": "Inventory balance is missing for one or more products."})

    prepared: list[PreparedOrderLine] = []
    for raw_line in raw_lines:
        variant = variants[raw_line.variant_id]
        quantity = _decimal(
            raw_line.quantity,
            field="quantity",
            step=QUANTITY_STEP,
            allow_zero=False,
        )
        original_price = variant.offer_price or variant.sale_price
        line_rate = (
            exchange_rate if variant.sale_currency == ProductVariant.Currency.USD else Decimal("1")
        )
        unit_price_syp = (original_price * line_rate).quantize(MONEY_STEP, rounding=ROUND_HALF_UP)
        line_total_syp = (unit_price_syp * quantity).quantize(
            MONEY_STEP,
            rounding=ROUND_HALF_UP,
        )
        prepared.append(
            PreparedOrderLine(
                variant=variant,
                balance=balances[variant.id],
                quantity=quantity,
                original_unit_price=original_price,
                original_currency=variant.sale_currency,
                exchange_rate_usd_to_syp=line_rate,
                unit_price_syp=unit_price_syp,
                line_total_syp=line_total_syp,
            )
        )
    return prepared


def _next_order_number(organization: Organization) -> str:
    sequence, _created = OrderSequence.objects.get_or_create(
        organization=organization,
        defaults={"next_number": 1},
    )
    sequence = OrderSequence.objects.select_for_update().get(pk=sequence.pk)
    number = sequence.next_number
    sequence.next_number += 1
    sequence.full_clean()
    sequence.save(update_fields=("next_number", "updated_at"))
    return f"ORD-{number:08d}"


def _create_status_event(
    order: Order,
    *,
    from_status: str,
    to_status: str,
    reason: str = "",
    actor: EmployeeProfile | None = None,
) -> None:
    event = OrderStatusEvent(
        organization=order.organization,
        order=order,
        from_status=from_status,
        to_status=to_status,
        reason=reason,
        actor=actor,
    )
    event.full_clean()
    event.save(force_insert=True)


@transaction.atomic
def create_order(
    *,
    organization: Organization,
    branch: Branch,
    warehouse: Warehouse,
    customer: CustomerProfile,
    lines: Iterable[OrderLineInput],
    idempotency_key: UUID,
    notes: str = "",
    discount_syp: Decimal | int | str = Decimal("0"),
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Order:
    existing = (
        Order.objects.select_related("customer", "address", "delivery_zone")
        .prefetch_related("lines")
        .filter(organization=organization, idempotency_key=idempotency_key)
        .first()
    )
    if existing is not None:
        return existing
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    existing = (
        Order.objects.select_related("customer", "address", "delivery_zone")
        .prefetch_related("lines")
        .filter(organization=locked_organization, idempotency_key=idempotency_key)
        .first()
    )
    if existing is not None:
        return existing
    _validate_actor(locked_organization, performed_by)
    customer = (
        CustomerProfile.objects.select_for_update()
        .select_related("user")
        .get(
            pk=customer.pk,
            organization=locked_organization,
            is_active=True,
            user__is_active=True,
        )
    )
    if branch.organization_id != locked_organization.id or not branch.is_active:
        raise ValidationError({"branch": "The branch is unavailable."})
    if (
        warehouse.organization_id != locked_organization.id
        or warehouse.branch_id != branch.id
        or not warehouse.is_active
    ):
        raise ValidationError({"warehouse": "The warehouse is unavailable."})
    address = (
        CustomerAddress.objects.select_for_update()
        .select_related("delivery_zone")
        .filter(
            organization=locked_organization,
            customer=customer,
            is_active=True,
            delivery_zone__is_active=True,
        )
        .first()
    )
    if address is None:
        raise ValidationError({"customer": "The customer does not have an active address."})
    active_rate = (
        SalesExchangeRate.objects.filter(
            organization=locked_organization,
            is_active=True,
        )
        .order_by("-effective_at", "-created_at")
        .first()
    )
    exchange_rate = active_rate.usd_to_syp if active_rate is not None else Decimal("1.0000")
    prepared_lines = _prepare_order_lines(
        organization=locked_organization,
        warehouse=warehouse,
        lines=lines,
        exchange_rate=exchange_rate,
    )
    if active_rate is None and any(
        line.original_currency == ProductVariant.Currency.USD for line in prepared_lines
    ):
        raise ValidationError({"exchange_rate": "Set an active USD to SYP exchange rate first."})

    subtotal = sum((line.line_total_syp for line in prepared_lines), Decimal("0.00"))
    normalized_discount = _decimal(discount_syp, field="discount_syp", step=MONEY_STEP)
    if normalized_discount > subtotal:
        raise ValidationError({"discount_syp": "The discount cannot exceed the subtotal."})
    zone = address.delivery_zone
    if zone.minimum_order_syp is not None and subtotal < zone.minimum_order_syp:
        raise ValidationError(
            {"subtotal_syp": "The order does not meet the delivery zone minimum."}
        )
    delivery_fee = zone.delivery_fee_syp
    if (
        zone.free_delivery_threshold_syp is not None
        and subtotal >= zone.free_delivery_threshold_syp
    ):
        delivery_fee = Decimal("0.00")
    total = subtotal - normalized_discount + delivery_fee
    order = Order(
        organization=locked_organization,
        branch=branch,
        warehouse=warehouse,
        customer=customer,
        address=address,
        delivery_zone=zone,
        order_number=_next_order_number(locked_organization),
        idempotency_key=idempotency_key,
        exchange_rate_usd_to_syp=exchange_rate,
        subtotal_syp=subtotal,
        discount_syp=normalized_discount,
        delivery_fee_syp=delivery_fee,
        total_syp=total,
        notes=notes,
        customer_name=customer.user.full_name.strip() or customer.user.phone_number,
        customer_phone=customer.user.phone_number,
        delivery_zone_name_ar=zone.name_ar,
        delivery_zone_name_en=zone.name_en,
        address_latitude=address.latitude,
        address_longitude=address.longitude,
        address_description=address.description,
        address_floor_or_landmark=address.floor_or_landmark,
    )
    order.full_clean()
    order.save(force_insert=True)
    for sort_order, line in enumerate(prepared_lines):
        variant = line.variant
        record = OrderLine(
            organization=locked_organization,
            order=order,
            variant=variant,
            requested_quantity=line.quantity,
            reserved_quantity=line.quantity,
            original_unit_price=line.original_unit_price,
            original_currency=line.original_currency,
            exchange_rate_usd_to_syp=line.exchange_rate_usd_to_syp,
            unit_price_syp=line.unit_price_syp,
            line_total_syp=line.line_total_syp,
            product_name_ar=variant.product.name_ar,
            product_name_en=variant.product.name_en,
            variant_name_ar=variant.name_ar,
            variant_name_en=variant.name_en,
            category_name_ar=variant.product.category.name_ar,
            category_name_en=variant.product.category.name_en,
            sku=variant.sku,
            barcode=variant.barcode,
            unit=variant.unit,
            unit_value=variant.unit_value,
            sale_type=variant.sale_type,
            category_sort_order=variant.product.category.sort_order,
            product_sort_order=variant.product.sort_order,
            sort_order=sort_order,
        )
        record.full_clean()
        record.save(force_insert=True)
        reserve_stock(
            line.balance,
            quantity=line.quantity,
            reason=f"Order {order.order_number} created",
            performed_by=performed_by,
            reference_type="orders.order",
            reference_id=str(order.id),
            audit_context=audit_context,
        )
    _create_status_event(order, from_status="", to_status=Order.Status.NEW, actor=performed_by)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="orders.order.created",
        resource_type="orders.order",
        resource_id=order.id,
        new_values=_order_values(order),
        metadata={"line_count": len(prepared_lines)},
        context=audit_context,
    )
    return order


@transaction.atomic
def accept_order(
    order: Order,
    *,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> Order:
    locked = Order.objects.select_for_update().select_related("organization").get(pk=order.pk)
    _validate_actor(locked.organization, performed_by)
    if locked.status == Order.Status.ACCEPTED:
        return locked
    if locked.status != Order.Status.NEW:
        raise ValidationError({"status": "Only a new order can be accepted."})
    old_values = _order_values(locked)
    previous_status = locked.status
    locked.status = Order.Status.ACCEPTED
    locked.accepted_by = performed_by
    locked.accepted_at = timezone.now()
    locked.full_clean()
    locked.save(update_fields=("status", "accepted_by", "accepted_at", "updated_at"))
    _create_status_event(
        locked,
        from_status=previous_status,
        to_status=locked.status,
        actor=performed_by,
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="orders.order.accepted",
        resource_type="orders.order",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_order_values(locked),
        context=audit_context,
    )
    return locked


def _release_order_reservations(
    order: Order,
    *,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None,
) -> None:
    lines = list(
        OrderLine.objects.select_for_update()
        .select_related("variant")
        .filter(order=order)
        .order_by("variant_id", "id")
    )
    balances = {
        balance.variant_id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(
            organization=order.organization,
            warehouse=order.warehouse,
            variant_id__in=[line.variant_id for line in lines],
        )
        .order_by("id")
    }
    for line in lines:
        if line.reserved_quantity <= 0:
            continue
        balance = balances.get(line.variant_id)
        if balance is None:
            raise ValidationError({"inventory": "A reserved inventory balance is missing."})
        release_stock(
            balance,
            quantity=line.reserved_quantity,
            reason=reason,
            performed_by=performed_by,
            reference_type="orders.order",
            reference_id=str(order.id),
            audit_context=audit_context,
        )
        line.reserved_quantity = Decimal("0.000")
        line.full_clean()
        line.save(update_fields=("reserved_quantity", "updated_at"))


@transaction.atomic
def reject_order(
    order: Order,
    *,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> Order:
    locked = (
        Order.objects.select_for_update()
        .select_related("organization", "warehouse")
        .get(pk=order.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status == Order.Status.REJECTED:
        return locked
    if locked.status != Order.Status.NEW:
        raise ValidationError({"status": "Only a new order can be rejected."})
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise ValidationError({"reason": "A rejection reason is required."})
    old_values = _order_values(locked)
    previous_status = locked.status
    _release_order_reservations(
        locked,
        reason=f"Order {locked.order_number} rejected: {normalized_reason}",
        performed_by=performed_by,
        audit_context=audit_context,
    )
    locked.status = Order.Status.REJECTED
    locked.rejected_by = performed_by
    locked.rejected_at = timezone.now()
    locked.rejection_reason = normalized_reason
    locked.full_clean()
    locked.save(
        update_fields=(
            "status",
            "rejected_by",
            "rejected_at",
            "rejection_reason",
            "updated_at",
        )
    )
    _create_status_event(
        locked,
        from_status=previous_status,
        to_status=locked.status,
        reason=normalized_reason,
        actor=performed_by,
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="orders.order.rejected",
        resource_type="orders.order",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_order_values(locked),
        metadata={"reason": normalized_reason},
        context=audit_context,
    )
    return locked


@transaction.atomic
def cancel_order(
    order: Order,
    *,
    reason: str,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> Order:
    locked = (
        Order.objects.select_for_update()
        .select_related("organization", "warehouse")
        .get(pk=order.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status == Order.Status.CANCELLED:
        return locked
    if locked.status not in {Order.Status.NEW, Order.Status.ACCEPTED}:
        raise ValidationError({"status": "This order can no longer be cancelled."})
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise ValidationError({"reason": "A cancellation reason is required."})
    old_values = _order_values(locked)
    previous_status = locked.status
    _release_order_reservations(
        locked,
        reason=f"Order {locked.order_number} cancelled: {normalized_reason}",
        performed_by=performed_by,
        audit_context=audit_context,
    )
    locked.status = Order.Status.CANCELLED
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
    _create_status_event(
        locked,
        from_status=previous_status,
        to_status=locked.status,
        reason=normalized_reason,
        actor=performed_by,
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="orders.order.cancelled",
        resource_type="orders.order",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_order_values(locked),
        metadata={"reason": normalized_reason},
        context=audit_context,
    )
    return locked
