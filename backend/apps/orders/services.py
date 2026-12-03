from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from uuid import UUID

import structlog
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CustomerProfile, EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.models import ProductVariant
from apps.inventory.models import InventoryBalance
from apps.inventory.services import (
    commit_reserved_sale,
    ensure_variant_balances,
    record_damaged_return,
    release_stock,
    reserve_stock,
    return_saleable_stock,
)
from apps.orders.models import (
    CustomerAddress,
    DeliveryZone,
    Invoice,
    InvoiceLine,
    InvoiceSequence,
    Order,
    OrderLine,
    OrderReturn,
    OrderReturnLine,
    OrderReturnSequence,
    OrderSequence,
    OrderStatusEvent,
    Refund,
    SalesExchangeRate,
)
from apps.organizations.models import Branch, Organization, Warehouse

MONEY_STEP = Decimal("0.01")
RATE_STEP = Decimal("0.0001")
QUANTITY_STEP = Decimal("0.001")

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class OrderLineInput:
    variant_id: UUID
    quantity: Decimal


@dataclass(frozen=True, slots=True)
class OrderLineReviewInput:
    line_id: UUID
    fulfilled_quantity: Decimal
    reason: str = ""


@dataclass(frozen=True, slots=True)
class OrderReturnLineInput:
    invoice_line_id: UUID
    quantity: Decimal
    condition: str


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
        "final_subtotal_syp": order.final_subtotal_syp,
        "final_discount_syp": order.final_discount_syp,
        "final_delivery_fee_syp": order.final_delivery_fee_syp,
        "final_total_syp": order.final_total_syp,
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


def prepare_order_lines(
    *,
    organization: Organization,
    warehouse: Warehouse,
    lines: Iterable[OrderLineInput],
    exchange_rate: Decimal,
    lock_inventory: bool = True,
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
    if lock_inventory:
        for variant in variants.values():
            ensure_variant_balances(variant)
    balance_queryset = InventoryBalance.objects.all()
    if lock_inventory:
        balance_queryset = balance_queryset.select_for_update()
    balances = {
        balance.variant_id: balance
        for balance in balance_queryset.filter(
            organization=organization,
            warehouse=warehouse,
            variant_id__in=variant_ids,
        ).order_by("id")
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

    def enqueue_push_notification() -> None:
        try:
            from apps.notifications.services import enqueue_order_status_notification

            enqueue_order_status_notification(event.id)
        except Exception:
            logger.exception(
                "order_push_notification_enqueue_failed",
                order_id=str(order.id),
                status_event_id=str(event.id),
            )

    transaction.on_commit(enqueue_push_notification)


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
    coupon_code: str = "",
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
        if existing.customer_id != customer.id:
            raise ValidationError(
                {"idempotency_key": "This checkout key belongs to another customer."}
            )
        return existing
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    existing = (
        Order.objects.select_related("customer", "address", "delivery_zone")
        .prefetch_related("lines")
        .filter(organization=locked_organization, idempotency_key=idempotency_key)
        .first()
    )
    if existing is not None:
        if existing.customer_id != customer.id:
            raise ValidationError(
                {"idempotency_key": "This checkout key belongs to another customer."}
            )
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
    prepared_lines = prepare_order_lines(
        organization=locked_organization,
        warehouse=warehouse,
        lines=lines,
        exchange_rate=exchange_rate,
    )
    if active_rate is None and any(
        line.original_currency == ProductVariant.Currency.USD for line in prepared_lines
    ):
        raise ValidationError({"exchange_rate": "Set an active USD to SYP exchange rate first."})

    from apps.promotions.services import (
        PricingLineInput,
        calculate_checkout_pricing,
        persist_order_discounts,
    )

    manual_discount = _decimal(discount_syp, field="discount_syp", step=MONEY_STEP)
    pricing = calculate_checkout_pricing(
        organization=locked_organization,
        customer=customer,
        lines=(
            PricingLineInput(
                variant=line.variant,
                quantity=line.quantity,
                unit_price_syp=line.unit_price_syp,
                gross_syp=line.line_total_syp,
            )
            for line in prepared_lines
        ),
        coupon_code=coupon_code,
        manual_discount_syp=manual_discount,
        lock_coupon=True,
    )
    subtotal = pricing.subtotal_syp
    normalized_discount = pricing.discount_syp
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
        delivery_zone_fee_syp=zone.delivery_fee_syp,
        delivery_zone_free_threshold_syp=zone.free_delivery_threshold_syp,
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
    saved_lines: dict[UUID, OrderLine] = {}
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
        saved_lines[variant.id] = record
        reserve_stock(
            line.balance,
            quantity=line.quantity,
            reason=f"Order {order.order_number} created",
            performed_by=performed_by,
            reference_type="orders.order",
            reference_id=str(order.id),
            audit_context=audit_context,
        )
    persist_order_discounts(
        order=order,
        pricing=pricing,
        order_lines=saved_lines,
        customer=customer,
    )
    _create_status_event(order, from_status="", to_status=Order.Status.NEW, actor=performed_by)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="orders.order.created",
        resource_type="orders.order",
        resource_id=order.id,
        new_values=_order_values(order),
        metadata={
            "line_count": len(prepared_lines),
            "coupon_code": pricing.coupon_code,
            "discount_sources": [
                {
                    "source": application.source,
                    "source_id": application.source_id,
                    "code": application.code,
                    "amount_syp": application.amount_syp,
                }
                for application in pricing.applications
            ],
        },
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


@transaction.atomic
def start_order_picking(
    order: Order,
    *,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> Order:
    locked = Order.objects.select_for_update().select_related("organization").get(pk=order.pk)
    _validate_actor(locked.organization, performed_by)
    if locked.status == Order.Status.PICKING:
        return locked
    if locked.status != Order.Status.ACCEPTED:
        raise ValidationError({"status": "Only an accepted order can start picking."})
    old_values = _order_values(locked)
    previous_status = locked.status
    locked.status = Order.Status.PICKING
    locked.picking_by = performed_by
    locked.picking_at = timezone.now()
    locked.full_clean()
    locked.save(update_fields=("status", "picking_by", "picking_at", "updated_at"))
    _create_status_event(
        locked,
        from_status=previous_status,
        to_status=locked.status,
        actor=performed_by,
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="orders.order.picking_started",
        resource_type="orders.order",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_order_values(locked),
        context=audit_context,
    )
    return locked


@transaction.atomic
def review_order_lines(
    order: Order,
    *,
    lines: Iterable[OrderLineReviewInput],
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> Order:
    locked = (
        Order.objects.select_for_update()
        .select_related("organization", "warehouse")
        .get(pk=order.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status != Order.Status.PICKING:
        raise ValidationError({"status": "Only an order being picked can be reviewed."})
    inputs = list(lines)
    if not inputs:
        raise ValidationError({"lines": "Submit at least one order line."})
    line_ids = [item.line_id for item in inputs]
    if len(line_ids) != len(set(line_ids)):
        raise ValidationError({"lines": "An order line cannot appear more than once."})
    locked_lines = {
        line.id: line
        for line in OrderLine.objects.select_for_update()
        .filter(order=locked, id__in=line_ids)
        .order_by("variant_id", "id")
    }
    if len(locked_lines) != len(inputs):
        raise ValidationError({"lines": "One or more lines do not belong to this order."})
    balances = {
        balance.variant_id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(
            organization=locked.organization,
            warehouse=locked.warehouse,
            variant_id__in=[line.variant_id for line in locked_lines.values()],
        )
        .order_by("id")
    }
    if len(balances) != len({line.variant_id for line in locked_lines.values()}):
        raise ValidationError({"inventory": "Inventory balance is missing for one or more lines."})

    changes: list[dict[str, object]] = []
    reviewed_at = timezone.now()
    for item in inputs:
        line = locked_lines[item.line_id]
        quantity = _decimal(
            item.fulfilled_quantity,
            field="fulfilled_quantity",
            step=QUANTITY_STEP,
        )
        reason = item.reason.strip()
        if quantity != line.requested_quantity and not reason:
            raise ValidationError(
                {"reason": f"A reason is required when quantity changes for line {line.id}."}
            )
        final_line_total = (line.unit_price_syp * quantity).quantize(
            MONEY_STEP,
            rounding=ROUND_HALF_UP,
        )
        if (
            line.fulfilled_quantity == quantity
            and line.final_line_total_syp == final_line_total
            and line.adjustment_reason == reason
        ):
            continue
        balance = balances[line.variant_id]
        delta = quantity - line.reserved_quantity
        if delta > 0:
            reserve_stock(
                balance,
                quantity=delta,
                reason=f"Order {locked.order_number} picking quantity increased",
                performed_by=performed_by,
                reference_type="orders.order",
                reference_id=str(locked.id),
                audit_context=audit_context,
            )
        elif delta < 0:
            release_stock(
                balance,
                quantity=-delta,
                reason=f"Order {locked.order_number} picking quantity reduced",
                performed_by=performed_by,
                reference_type="orders.order",
                reference_id=str(locked.id),
                audit_context=audit_context,
            )
        changes.append(
            {
                "line_id": str(line.id),
                "requested_quantity": line.requested_quantity,
                "previous_reserved_quantity": line.reserved_quantity,
                "fulfilled_quantity": quantity,
                "reason": reason,
            }
        )
        line.reserved_quantity = quantity
        line.fulfilled_quantity = quantity
        line.final_line_total_syp = final_line_total
        line.adjustment_reason = reason
        line.is_removed = quantity == 0
        line.reviewed_by = performed_by
        line.reviewed_at = reviewed_at
        line.full_clean()
        line.save(
            update_fields=(
                "reserved_quantity",
                "fulfilled_quantity",
                "final_line_total_syp",
                "adjustment_reason",
                "is_removed",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            )
        )
    if changes:
        record_audit_event(
            organization=locked.organization,
            actor=performed_by,
            action="orders.order.lines_reviewed",
            resource_type="orders.order",
            resource_id=locked.id,
            metadata={"changes": changes},
            context=audit_context,
        )
    return locked


def _prepared_amounts(
    order: Order,
    lines: Iterable[OrderLine],
) -> tuple[Decimal, Decimal, Decimal, Decimal, dict[UUID, Decimal]]:
    line_list = list(lines)
    subtotal = sum(
        (line.final_line_total_syp or Decimal("0.00") for line in line_list),
        Decimal("0.00"),
    )
    from apps.promotions.models import OrderDiscount
    from apps.promotions.services import finalize_order_discounts

    line_discounts = finalize_order_discounts(order, line_list)
    has_persisted_discounts = OrderDiscount.objects.filter(order=order).exists()
    if has_persisted_discounts:
        discount = min(sum(line_discounts.values(), Decimal("0.00")), subtotal)
    else:
        discount = min(order.discount_syp, subtotal)
        active_lines = [
            line
            for line in line_list
            if not line.is_removed and (line.final_line_total_syp or Decimal("0.00")) > 0
        ]
        remaining = discount
        for index, line in enumerate(active_lines):
            gross = line.final_line_total_syp or Decimal("0.00")
            if index == len(active_lines) - 1:
                allocated = min(remaining, gross)
            elif subtotal > 0:
                allocated = (discount * gross / subtotal).quantize(
                    MONEY_STEP,
                    rounding=ROUND_HALF_UP,
                )
                allocated = min(allocated, gross, remaining)
            else:
                allocated = Decimal("0.00")
            line_discounts[line.id] = allocated
            remaining -= allocated
    delivery_fee = order.delivery_zone_fee_syp
    if (
        order.delivery_zone_free_threshold_syp is not None
        and subtotal >= order.delivery_zone_free_threshold_syp
    ):
        delivery_fee = Decimal("0.00")
    total = subtotal - discount + delivery_fee
    return subtotal, discount, delivery_fee, total, line_discounts


def _next_invoice_number(organization: Organization) -> str:
    sequence, _created = InvoiceSequence.objects.get_or_create(
        organization=organization,
        defaults={"next_number": 1},
    )
    sequence = InvoiceSequence.objects.select_for_update().get(pk=sequence.pk)
    number = sequence.next_number
    sequence.next_number += 1
    sequence.full_clean()
    sequence.save(update_fields=("next_number", "updated_at"))
    return f"INV-{number:08d}"


@transaction.atomic
def mark_order_ready(
    order: Order,
    *,
    performed_by: EmployeeProfile,
    audit_context: AuditContext | None = None,
) -> tuple[Order, Invoice]:
    locked = (
        Order.objects.select_for_update()
        .select_related("organization", "warehouse")
        .get(pk=order.pk)
    )
    _validate_actor(locked.organization, performed_by)
    locked_organization = Organization.objects.select_for_update().get(pk=locked.organization_id)
    if locked.status in {
        Order.Status.READY,
        Order.Status.OUT_FOR_DELIVERY,
        Order.Status.DELIVERED,
    }:
        invoice = Invoice.objects.filter(order=locked).first()
        if invoice is None:
            raise ValidationError({"invoice": "The ready order is missing its invoice."})
        return locked, invoice
    if locked.status != Order.Status.PICKING:
        raise ValidationError({"status": "Only an order being picked can be marked ready."})
    lines = list(
        OrderLine.objects.select_for_update()
        .filter(order=locked)
        .order_by("category_sort_order", "product_sort_order", "sort_order", "id")
    )
    if not lines or any(line.fulfilled_quantity is None for line in lines):
        raise ValidationError({"lines": "Review every order line before marking it ready."})
    active_lines = [line for line in lines if not line.is_removed]
    if not active_lines:
        raise ValidationError({"lines": "At least one product must remain in the order."})
    for line in lines:
        expected = line.fulfilled_quantity or Decimal("0.000")
        if line.reserved_quantity != expected:
            raise ValidationError({"lines": "Reviewed and reserved quantities are inconsistent."})
    balances = {
        balance.variant_id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(
            organization=locked.organization,
            warehouse=locked.warehouse,
            variant_id__in=[line.variant_id for line in active_lines],
        )
        .order_by("id")
    }
    if len(balances) != len({line.variant_id for line in active_lines}):
        raise ValidationError({"inventory": "Inventory balance is missing for one or more lines."})
    for line in active_lines:
        quantity = line.fulfilled_quantity or Decimal("0.000")
        commit_reserved_sale(
            balances[line.variant_id],
            quantity=quantity,
            reason=f"Order {locked.order_number} prepared",
            performed_by=performed_by,
            reference_type="orders.order",
            reference_id=str(locked.id),
            audit_context=audit_context,
        )
        line.reserved_quantity = Decimal("0.000")
        line.full_clean()
        line.save(update_fields=("reserved_quantity", "updated_at"))

    subtotal, discount, delivery_fee, total, line_discounts = _prepared_amounts(locked, lines)
    previous_status = locked.status
    old_values = _order_values(locked)
    issued_at = timezone.now()
    locked.status = Order.Status.READY
    locked.final_subtotal_syp = subtotal
    locked.final_discount_syp = discount
    locked.final_delivery_fee_syp = delivery_fee
    locked.final_total_syp = total
    locked.ready_by = performed_by
    locked.ready_at = issued_at
    locked.full_clean()
    locked.save(
        update_fields=(
            "status",
            "final_subtotal_syp",
            "final_discount_syp",
            "final_delivery_fee_syp",
            "final_total_syp",
            "ready_by",
            "ready_at",
            "updated_at",
        )
    )
    invoice = Invoice(
        organization=locked.organization,
        order=locked,
        invoice_number=_next_invoice_number(locked_organization),
        payment_method=locked.payment_method,
        exchange_rate_usd_to_syp=locked.exchange_rate_usd_to_syp,
        subtotal_syp=subtotal,
        discount_syp=discount,
        delivery_fee_syp=delivery_fee,
        total_syp=total,
        customer_name=locked.customer_name,
        customer_phone=locked.customer_phone,
        delivery_zone_name_ar=locked.delivery_zone_name_ar,
        delivery_zone_name_en=locked.delivery_zone_name_en,
        address_latitude=locked.address_latitude,
        address_longitude=locked.address_longitude,
        address_description=locked.address_description,
        address_floor_or_landmark=locked.address_floor_or_landmark,
        issued_by=performed_by,
        issued_at=issued_at,
    )
    invoice.full_clean()
    invoice.save(force_insert=True)
    for line in active_lines:
        invoice_quantity = line.fulfilled_quantity
        line_total = line.final_line_total_syp
        if invoice_quantity is None or line_total is None:
            raise ValidationError({"lines": "An active line has not been reviewed."})
        invoice_line = InvoiceLine(
            organization=locked.organization,
            invoice=invoice,
            order_line=line,
            variant=line.variant,
            quantity=invoice_quantity,
            original_unit_price=line.original_unit_price,
            original_currency=line.original_currency,
            exchange_rate_usd_to_syp=line.exchange_rate_usd_to_syp,
            unit_price_syp=line.unit_price_syp,
            discount_syp=line_discounts.get(line.id, Decimal("0.00")),
            line_total_syp=line_total,
            product_name_ar=line.product_name_ar,
            product_name_en=line.product_name_en,
            variant_name_ar=line.variant_name_ar,
            variant_name_en=line.variant_name_en,
            category_name_ar=line.category_name_ar,
            category_name_en=line.category_name_en,
            sku=line.sku,
            barcode=line.barcode,
            unit=line.unit,
            unit_value=line.unit_value,
            sale_type=line.sale_type,
            sort_order=line.sort_order,
        )
        invoice_line.full_clean()
        invoice_line.save(force_insert=True)
    _create_status_event(
        locked,
        from_status=previous_status,
        to_status=locked.status,
        actor=performed_by,
    )
    record_audit_event(
        organization=locked.organization,
        actor=performed_by,
        action="orders.order.ready",
        resource_type="orders.order",
        resource_id=locked.id,
        old_values=old_values,
        new_values=_order_values(locked),
        metadata={"invoice_id": str(invoice.id), "invoice_number": invoice.invoice_number},
        context=audit_context,
    )
    return locked, invoice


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
    from apps.promotions.services import release_coupon_redemption

    release_coupon_redemption(locked)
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
    if locked.status not in {Order.Status.NEW, Order.Status.ACCEPTED, Order.Status.PICKING}:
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
    from apps.promotions.services import release_coupon_redemption

    release_coupon_redemption(locked)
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


def _next_return_number(organization: Organization) -> str:
    sequence, _created = OrderReturnSequence.objects.get_or_create(
        organization=organization,
        defaults={"next_number": 1},
    )
    sequence = OrderReturnSequence.objects.select_for_update().get(pk=sequence.pk)
    number = sequence.next_number
    sequence.next_number += 1
    sequence.full_clean()
    sequence.save(update_fields=("next_number", "updated_at"))
    return f"RET-{number:08d}"


def _invoice_line_net_amounts(
    invoice: Invoice,
    lines: list[InvoiceLine],
) -> dict[UUID, Decimal]:
    exact_discount = sum((line.discount_syp for line in lines), Decimal("0.00"))
    if exact_discount == invoice.discount_syp:
        return {line.id: line.line_total_syp - line.discount_syp for line in lines}
    remaining_discount = invoice.discount_syp
    net_amounts: dict[UUID, Decimal] = {}
    for index, line in enumerate(lines):
        if index == len(lines) - 1:
            line_discount = remaining_discount
        elif invoice.subtotal_syp > 0:
            line_discount = (
                invoice.discount_syp * line.line_total_syp / invoice.subtotal_syp
            ).quantize(MONEY_STEP, rounding=ROUND_HALF_UP)
            line_discount = min(line_discount, remaining_discount, line.line_total_syp)
        else:
            line_discount = Decimal("0.00")
        remaining_discount -= line_discount
        net_amounts[line.id] = line.line_total_syp - line_discount
    return net_amounts


@transaction.atomic
def create_order_return(
    order: Order,
    *,
    lines: Iterable[OrderReturnLineInput],
    reason: str,
    refund_delivery_fee: bool,
    performed_by: EmployeeProfile,
    notes: str = "",
    audit_context: AuditContext | None = None,
) -> OrderReturn:
    locked = (
        Order.objects.select_for_update()
        .select_related("organization", "warehouse")
        .get(pk=order.pk)
    )
    _validate_actor(locked.organization, performed_by)
    if locked.status not in {Order.Status.DELIVERED, Order.Status.PARTIALLY_RETURNED}:
        raise ValidationError({"status": "Only delivered orders can be returned."})
    invoice = Invoice.objects.select_for_update().filter(order=locked).first()
    if invoice is None:
        raise ValidationError({"invoice": "The order does not have an invoice."})
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise ValidationError({"reason": "A return reason is required."})
    normalized_notes = notes.strip()
    requested_lines = list(lines)
    if not requested_lines:
        raise ValidationError({"lines": "At least one return line is required."})
    requested_ids = [item.invoice_line_id for item in requested_lines]
    if len(set(requested_ids)) != len(requested_ids):
        raise ValidationError({"lines": "Each invoice line can appear only once."})

    invoice_lines = list(
        InvoiceLine.objects.select_for_update()
        .filter(invoice=invoice)
        .select_related("variant")
        .order_by("sort_order", "id")
    )
    line_by_id = {line.id: line for line in invoice_lines}
    if any(line_id not in line_by_id for line_id in requested_ids):
        raise ValidationError({"lines": "One or more lines do not belong to this invoice."})

    prior_return_lines = list(
        OrderReturnLine.objects.select_for_update().filter(invoice_line__invoice=invoice)
    )
    returned_quantities: dict[UUID, Decimal] = {line.id: Decimal("0.000") for line in invoice_lines}
    refunded_amounts: dict[UUID, Decimal] = {line.id: Decimal("0.00") for line in invoice_lines}
    for prior in prior_return_lines:
        returned_quantities[prior.invoice_line_id] += prior.quantity
        refunded_amounts[prior.invoice_line_id] += prior.refund_amount_syp

    net_amounts = _invoice_line_net_amounts(invoice, invoice_lines)
    prepared_lines: list[tuple[InvoiceLine, Decimal, str, Decimal, Decimal]] = []
    product_refund = Decimal("0.00")
    for item in requested_lines:
        invoice_line = line_by_id[item.invoice_line_id]
        quantity = _decimal(
            item.quantity,
            field="quantity",
            step=QUANTITY_STEP,
            allow_zero=False,
        )
        if item.condition not in OrderReturnLine.Condition.values:
            raise ValidationError({"condition": "Unknown return item condition."})
        remaining_quantity = invoice_line.quantity - returned_quantities[invoice_line.id]
        if quantity > remaining_quantity:
            raise ValidationError(
                {
                    "quantity": (
                        f"Return quantity for {invoice_line.product_name_en} exceeds "
                        f"the remaining {remaining_quantity}."
                    )
                }
            )
        remaining_refund = net_amounts[invoice_line.id] - refunded_amounts[invoice_line.id]
        if quantity == remaining_quantity:
            refund_amount = remaining_refund
        else:
            refund_amount = (
                net_amounts[invoice_line.id] * quantity / invoice_line.quantity
            ).quantize(MONEY_STEP, rounding=ROUND_HALF_UP)
            refund_amount = min(refund_amount, remaining_refund)
        unit_refund = (refund_amount / quantity).quantize(MONEY_STEP, rounding=ROUND_HALF_UP)
        prepared_lines.append((invoice_line, quantity, item.condition, unit_refund, refund_amount))
        returned_quantities[invoice_line.id] += quantity
        product_refund += refund_amount

    all_items_returned = all(
        returned_quantities[line.id] == line.quantity for line in invoice_lines
    )
    previous_delivery_refund = sum(
        (
            return_record.delivery_refund_syp
            for return_record in OrderReturn.objects.select_for_update().filter(invoice=invoice)
        ),
        Decimal("0.00"),
    )
    if refund_delivery_fee and not all_items_returned:
        raise ValidationError(
            {
                "refund_delivery_fee": (
                    "The delivery fee can be refunded only with a full item return."
                )
            }
        )
    if refund_delivery_fee and previous_delivery_refund > 0:
        raise ValidationError({"refund_delivery_fee": "The delivery fee was already refunded."})
    delivery_refund = invoice.delivery_fee_syp if refund_delivery_fee else Decimal("0.00")
    total_refund = product_refund + delivery_refund
    processed_at = timezone.now()
    return_record = OrderReturn(
        organization=locked.organization,
        order=locked,
        invoice=invoice,
        return_number=_next_return_number(locked.organization),
        reason=normalized_reason,
        notes=normalized_notes,
        refund_delivery_fee=refund_delivery_fee,
        product_refund_syp=product_refund,
        delivery_refund_syp=delivery_refund,
        total_refund_syp=total_refund,
        processed_by=performed_by,
        processed_at=processed_at,
    )
    return_record.full_clean()
    return_record.save(force_insert=True)

    balances = {
        balance.variant_id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(
            organization=locked.organization,
            warehouse=locked.warehouse,
            variant_id__in=[line.variant_id for line, *_rest in prepared_lines],
        )
        .order_by("id")
    }
    if len(balances) != len({line.variant_id for line, *_rest in prepared_lines}):
        raise ValidationError({"inventory": "Inventory balance is missing for a returned item."})
    movement_reason = (
        f"Return {return_record.return_number} for order {locked.order_number}: {normalized_reason}"
    )
    audit_lines: list[dict[str, object]] = []
    for invoice_line, quantity, condition, unit_refund, refund_amount in prepared_lines:
        return_line = OrderReturnLine(
            organization=locked.organization,
            order_return=return_record,
            invoice_line=invoice_line,
            variant=invoice_line.variant,
            quantity=quantity,
            condition=condition,
            unit_refund_syp=unit_refund,
            refund_amount_syp=refund_amount,
            product_name_ar=invoice_line.product_name_ar,
            product_name_en=invoice_line.product_name_en,
            variant_name_ar=invoice_line.variant_name_ar,
            variant_name_en=invoice_line.variant_name_en,
            sku=invoice_line.sku,
            barcode=invoice_line.barcode,
            unit=invoice_line.unit,
            unit_value=invoice_line.unit_value,
            sort_order=invoice_line.sort_order,
        )
        return_line.full_clean()
        return_line.save(force_insert=True)
        if condition == OrderReturnLine.Condition.SALEABLE:
            return_saleable_stock(
                balances[invoice_line.variant_id],
                quantity=quantity,
                reason=movement_reason,
                performed_by=performed_by,
                reference_id=str(return_record.id),
                audit_context=audit_context,
            )
        else:
            record_damaged_return(
                balances[invoice_line.variant_id],
                quantity=quantity,
                reason=movement_reason,
                performed_by=performed_by,
                reference_id=str(return_record.id),
                audit_context=audit_context,
            )
        audit_lines.append(
            {
                "invoice_line_id": invoice_line.id,
                "variant_id": invoice_line.variant_id,
                "quantity": quantity,
                "condition": condition,
                "refund_amount_syp": refund_amount,
            }
        )

    refund = Refund(
        organization=locked.organization,
        order_return=return_record,
        invoice=invoice,
        amount_syp=total_refund,
        method=Refund.Method.CASH,
        status=Refund.Status.COMPLETED,
        notes=normalized_notes,
        processed_by=performed_by,
        processed_at=processed_at,
    )
    refund.full_clean()
    refund.save(force_insert=True)

    old_order_values = _order_values(locked)
    previous_status = locked.status
    locked.status = Order.Status.RETURNED if all_items_returned else Order.Status.PARTIALLY_RETURNED
    locked.full_clean()
    locked.save(update_fields=("status", "updated_at"))
    previous_refund_total = sum(
        (
            existing.amount_syp
            for existing in Refund.objects.select_for_update()
            .filter(invoice=invoice)
            .exclude(pk=refund.pk)
        ),
        Decimal("0.00"),
    )
    cumulative_refund = previous_refund_total + total_refund
    invoice.status = (
        Invoice.Status.REFUNDED
        if cumulative_refund >= invoice.total_syp
        else Invoice.Status.PARTIALLY_REFUNDED
    )
    invoice.full_clean()
    invoice.save(update_fields=("status", "updated_at"))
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
        action="orders.return.created",
        resource_type="orders.return",
        resource_id=return_record.id,
        old_values=old_order_values,
        new_values=_order_values(locked),
        metadata={
            "return_number": return_record.return_number,
            "invoice_id": invoice.id,
            "refund_id": refund.id,
            "product_refund_syp": product_refund,
            "delivery_refund_syp": delivery_refund,
            "total_refund_syp": total_refund,
            "lines": audit_lines,
        },
        context=audit_context,
    )
    return return_record
