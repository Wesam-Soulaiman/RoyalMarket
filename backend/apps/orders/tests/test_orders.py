import json
from decimal import Decimal
from io import StringIO
from typing import Any
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import CustomerProfile, EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile, get_or_create_customer_profile
from apps.audit.models import AuditLog
from apps.catalog.models import ProductVariant
from apps.catalog.services import VariantInput, create_category, create_product
from apps.inventory.models import InventoryBalance, StockMovement
from apps.inventory.services import set_opening_balance
from apps.orders.models import (
    DeliveryZone,
    Invoice,
    Order,
    OrderReturn,
    OrderReturnLine,
    Refund,
    SalesExchangeRate,
)
from apps.orders.services import (
    OrderLineInput,
    OrderLineReviewInput,
    OrderReturnLineInput,
    accept_order,
    cancel_order,
    create_delivery_zone,
    create_order,
    create_order_return,
    mark_order_ready,
    reject_order,
    review_order_lines,
    set_active_exchange_rate,
    start_order_picking,
    upsert_customer_address,
)
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _store(slug: str = "royal-market") -> OrganizationSetup:
    return create_organization_with_defaults(
        organization_name_ar=f"Store {slug}",
        organization_name_en=f"Store {slug}",
        organization_slug=slug,
        branch_name_ar="Main Branch",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="Main Warehouse",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


def _variant(
    store: OrganizationSetup,
    *,
    sequence: int = 1,
    currency: str = ProductVariant.Currency.USD,
) -> ProductVariant:
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar=f"Category {sequence}",
        name_en=f"Category {sequence}",
        slug=f"orders-category-{sequence}",
    )
    product = create_product(
        organization=store.organization,
        category=category,
        brand=None,
        name_ar=f"Product {sequence}",
        name_en=f"Product {sequence}",
        slug=f"orders-product-{sequence}",
        variants=(
            VariantInput(
                name_ar="One piece",
                name_en="One piece",
                sku=f"ORD-SKU-{sequence}",
                barcode=f"30000000000{sequence}",
                unit=ProductVariant.Unit.PIECE,
                unit_value=Decimal("1.000"),
                sale_type=ProductVariant.SaleType.UNIT,
                sale_price=Decimal("4.00") if currency == "USD" else Decimal("60000.00"),
                sale_currency=currency,
                offer_price=None,
                purchase_cost_usd=Decimal("1.0000"),
                sort_order=0,
                is_default=True,
                is_active=True,
            ),
        ),
    )
    return product.variants.get()


def _employee(store: OrganizationSetup) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number="+963977770001",
        full_name="Order Manager",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="ORDER-001",
    )


def _customer(store: OrganizationSetup, zone: DeliveryZone) -> CustomerProfile:
    user = User.objects.create_user(
        phone_number="+963955550001",
        full_name="Test Customer",
    )
    user.is_phone_verified = True
    user.save(update_fields=("is_phone_verified",))
    customer, _created = get_or_create_customer_profile(
        user=user,
        organization=store.organization,
    )
    upsert_customer_address(
        customer=customer,
        delivery_zone=zone,
        latitude="34.802075",
        longitude="38.996815",
        description="Main street, building 4",
        floor_or_landmark="Second floor",
    )
    return customer


def _zone(store: OrganizationSetup) -> DeliveryZone:
    return create_delivery_zone(
        organization=store.organization,
        name_ar="داخل البلدة",
        name_en="Town",
        delivery_fee_syp="10000.00",
        minimum_order_syp="10000.00",
        free_delivery_threshold_syp="200000.00",
    )


def _json_request(client: Client, method: str, url: str, data: dict[str, object]) -> Any:
    return getattr(client, method)(url, data=json.dumps(data), content_type="application/json")


@pytest.mark.django_db
def test_create_order_reserves_stock_snapshots_price_and_is_idempotent() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="5", reason="Opening stock")
    zone = _zone(store)
    customer = _customer(store, zone)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000.0000")
    idempotency_key = uuid4()

    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("2.000")),),
        idempotency_key=idempotency_key,
    )
    balance.refresh_from_db()
    line = order.lines.get()
    assert balance.on_hand == Decimal("5.000")
    assert balance.reserved == Decimal("2.000")
    assert line.original_unit_price == Decimal("4.00")
    assert line.original_currency == "USD"
    assert line.exchange_rate_usd_to_syp == Decimal("15000.0000")
    assert line.unit_price_syp == Decimal("60000.00")
    assert order.subtotal_syp == Decimal("120000.00")
    assert order.total_syp == Decimal("130000.00")

    repeated = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("2.000")),),
        idempotency_key=idempotency_key,
    )
    balance.refresh_from_db()
    assert repeated.id == order.id
    assert balance.reserved == Decimal("2.000")
    assert (
        StockMovement.objects.filter(
            reference_id=str(order.id),
            movement_type=StockMovement.Type.RESERVATION,
        ).count()
        == 1
    )

    other_user = User.objects.create_user(
        phone_number="+963955550002",
        full_name="Other Customer",
    )
    other_customer, _created = get_or_create_customer_profile(
        user=other_user,
        organization=store.organization,
    )
    with pytest.raises(ValidationError, match="checkout key belongs to another customer"):
        create_order(
            organization=store.organization,
            branch=store.branch,
            warehouse=store.warehouse,
            customer=other_customer,
            lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1.000")),),
            idempotency_key=idempotency_key,
        )


@pytest.mark.django_db
def test_push_enqueue_failure_never_rolls_back_order(
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Any,
) -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="3", reason="Opening stock")
    customer = _customer(store, _zone(store))
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")

    def fail_enqueue(_status_event_id: object) -> None:
        raise RuntimeError("simulated push provider outage")

    monkeypatch.setattr(
        "apps.notifications.services.enqueue_order_status_notification",
        fail_enqueue,
    )
    with django_capture_on_commit_callbacks(execute=True):
        order = create_order(
            organization=store.organization,
            branch=store.branch,
            warehouse=store.warehouse,
            customer=customer,
            lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1")),),
            idempotency_key=uuid4(),
        )

    balance.refresh_from_db()
    assert Order.objects.filter(pk=order.id).exists()
    assert balance.reserved == Decimal("1.000")


@pytest.mark.django_db
def test_committed_order_status_event_is_scheduled_for_realtime_broadcast(
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Any,
) -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="3", reason="Opening stock")
    customer = _customer(store, _zone(store))
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    broadcast_ids: list[object] = []
    monkeypatch.setattr(
        "apps.orders.signals.broadcast_order_status_event",
        broadcast_ids.append,
    )

    with django_capture_on_commit_callbacks(execute=True):
        order = create_order(
            organization=store.organization,
            branch=store.branch,
            warehouse=store.warehouse,
            customer=customer,
            lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1")),),
            idempotency_key=uuid4(),
        )

    assert broadcast_ids == [order.status_events.get().id]


@pytest.mark.django_db
def test_accept_preserves_reservation_and_reject_or_cancel_releases_once() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="8", reason="Opening stock")
    zone = _zone(store)
    customer = _customer(store, zone)
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")

    accepted = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("2")),),
        idempotency_key=uuid4(),
    )
    accept_order(accepted, performed_by=employee)
    balance.refresh_from_db()
    assert balance.reserved == Decimal("2.000")
    cancel_order(accepted, reason="Customer called the store", performed_by=employee)
    balance.refresh_from_db()
    assert balance.reserved == Decimal("0.000")
    cancel_order(accepted, reason="Customer called the store", performed_by=employee)
    balance.refresh_from_db()
    assert balance.reserved == Decimal("0.000")

    rejected = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1")),),
        idempotency_key=uuid4(),
    )
    rejected = reject_order(
        rejected,
        reason="Delivery zone unavailable",
        performed_by=employee,
    )
    balance.refresh_from_db()
    assert balance.reserved == Decimal("0.000")
    assert rejected.status == Order.Status.REJECTED


@pytest.mark.django_db
def test_order_creation_rolls_back_when_stock_is_insufficient() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="1", reason="Opening stock")
    zone = _zone(store)
    customer = _customer(store, zone)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")

    with pytest.raises(ValidationError, match="enough available stock"):
        create_order(
            organization=store.organization,
            branch=store.branch,
            warehouse=store.warehouse,
            customer=customer,
            lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("2")),),
            idempotency_key=uuid4(),
        )
    balance.refresh_from_db()
    assert balance.reserved == Decimal("0.000")
    assert not Order.objects.exists()


@pytest.mark.django_db
def test_picking_adjusts_reservation_and_ready_issues_invoice_once() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="5", reason="Opening stock")
    zone = _zone(store)
    customer = _customer(store, zone)
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("2")),),
        idempotency_key=uuid4(),
    )
    order = accept_order(order, performed_by=employee)
    order = start_order_picking(order, performed_by=employee)
    line = order.lines.get()

    with pytest.raises(ValidationError, match="reason is required"):
        review_order_lines(
            order,
            lines=(
                OrderLineReviewInput(
                    line_id=line.id,
                    fulfilled_quantity=Decimal("1.500"),
                ),
            ),
            performed_by=employee,
        )
    review_order_lines(
        order,
        lines=(
            OrderLineReviewInput(
                line_id=line.id,
                fulfilled_quantity=Decimal("1.500"),
                reason="Actual weight",
            ),
        ),
        performed_by=employee,
    )
    balance.refresh_from_db()
    line.refresh_from_db()
    assert balance.on_hand == Decimal("5.000")
    assert balance.reserved == Decimal("1.500")
    assert line.final_line_total_syp == Decimal("90000.00")

    ready, invoice = mark_order_ready(order, performed_by=employee)
    balance.refresh_from_db()
    line.refresh_from_db()
    assert ready.status == Order.Status.READY
    assert balance.on_hand == Decimal("3.500")
    assert balance.reserved == Decimal("0.000")
    assert line.reserved_quantity == Decimal("0.000")
    assert ready.final_total_syp == Decimal("100000.00")
    assert invoice.total_syp == Decimal("100000.00")
    assert invoice.lines.get().quantity == Decimal("1.500")

    repeated_order, repeated_invoice = mark_order_ready(ready, performed_by=employee)
    assert repeated_order.id == ready.id
    assert repeated_invoice.id == invoice.id
    assert Invoice.objects.count() == 1
    assert (
        StockMovement.objects.filter(
            reference_id=str(order.id),
            movement_type=StockMovement.Type.ONLINE_SALE,
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_partial_then_full_return_refunds_discount_and_updates_stock_atomically() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="5", reason="Opening stock")
    customer = _customer(store, _zone(store))
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("2")),),
        idempotency_key=uuid4(),
        discount_syp=Decimal("10000.00"),
    )
    order = start_order_picking(
        accept_order(order, performed_by=employee),
        performed_by=employee,
    )
    order_line = order.lines.get()
    review_order_lines(
        order,
        lines=(
            OrderLineReviewInput(
                line_id=order_line.id,
                fulfilled_quantity=Decimal("2"),
            ),
        ),
        performed_by=employee,
    )
    order, invoice = mark_order_ready(order, performed_by=employee)
    order.status = Order.Status.DELIVERED
    order.full_clean()
    order.save(update_fields=("status", "updated_at"))
    invoice_line = invoice.lines.get()

    first_return = create_order_return(
        order,
        lines=(
            OrderReturnLineInput(
                invoice_line_id=invoice_line.id,
                quantity=Decimal("1"),
                condition=OrderReturnLine.Condition.SALEABLE,
            ),
        ),
        reason="Customer changed their mind",
        refund_delivery_fee=False,
        performed_by=employee,
    )
    partial_order = Order.objects.get(pk=order.pk)
    partial_invoice = Invoice.objects.get(pk=invoice.pk)
    balance.refresh_from_db()
    assert first_return.product_refund_syp == Decimal("55000.00")
    assert first_return.total_refund_syp == Decimal("55000.00")
    assert partial_order.status == Order.Status.PARTIALLY_RETURNED
    assert partial_invoice.status == Invoice.Status.PARTIALLY_REFUNDED
    assert balance.on_hand == Decimal("4.000")

    second_return = create_order_return(
        partial_order,
        lines=(
            OrderReturnLineInput(
                invoice_line_id=invoice_line.id,
                quantity=Decimal("1"),
                condition=OrderReturnLine.Condition.DAMAGED,
            ),
        ),
        reason="Damaged package",
        refund_delivery_fee=True,
        performed_by=employee,
    )
    returned_order = Order.objects.get(pk=order.pk)
    refunded_invoice = Invoice.objects.get(pk=invoice.pk)
    balance.refresh_from_db()
    assert second_return.product_refund_syp == Decimal("55000.00")
    assert second_return.delivery_refund_syp == Decimal("10000.00")
    assert second_return.total_refund_syp == Decimal("65000.00")
    assert returned_order.status == Order.Status.RETURNED
    assert refunded_invoice.status == Invoice.Status.REFUNDED
    assert balance.on_hand == Decimal("4.000")
    assert Refund.objects.filter(invoice=invoice).count() == 2
    assert (
        sum(
            (refund.amount_syp for refund in Refund.objects.filter(invoice=invoice)),
            Decimal("0.00"),
        )
        == invoice.total_syp
    )
    assert StockMovement.objects.filter(
        reference_id=str(first_return.id),
        movement_type=StockMovement.Type.RETURN_GOOD,
        on_hand_delta=Decimal("1.000"),
    ).exists()
    assert StockMovement.objects.filter(
        reference_id=str(second_return.id),
        movement_type=StockMovement.Type.RETURN_DAMAGED,
        on_hand_delta=Decimal("0.000"),
    ).exists()
    assert AuditLog.objects.filter(
        action="orders.return.created",
        resource_id=second_return.id,
        actor=employee,
    ).exists()


@pytest.mark.django_db
def test_return_rejects_excess_quantity_without_partial_writes() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="3", reason="Opening stock")
    customer = _customer(store, _zone(store))
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1")),),
        idempotency_key=uuid4(),
    )
    order = start_order_picking(
        accept_order(order, performed_by=employee),
        performed_by=employee,
    )
    order_line = order.lines.get()
    review_order_lines(
        order,
        lines=(OrderLineReviewInput(line_id=order_line.id, fulfilled_quantity=Decimal("1")),),
        performed_by=employee,
    )
    order, invoice = mark_order_ready(order, performed_by=employee)
    order.status = Order.Status.DELIVERED
    order.save(update_fields=("status", "updated_at"))

    with pytest.raises(ValidationError, match="exceeds the remaining"):
        create_order_return(
            order,
            lines=(
                OrderReturnLineInput(
                    invoice_line_id=invoice.lines.get().id,
                    quantity=Decimal("2"),
                    condition=OrderReturnLine.Condition.SALEABLE,
                ),
            ),
            reason="Invalid return",
            refund_delivery_fee=False,
            performed_by=employee,
        )
    balance.refresh_from_db()
    assert balance.on_hand == Decimal("2.000")
    assert not OrderReturn.objects.exists()


@pytest.mark.django_db
def test_actual_weight_can_increase_only_when_stock_is_available() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="3", reason="Opening stock")
    zone = _zone(store)
    customer = _customer(store, zone)
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("2")),),
        idempotency_key=uuid4(),
    )
    order = start_order_picking(
        accept_order(order, performed_by=employee),
        performed_by=employee,
    )
    line = order.lines.get()
    with pytest.raises(ValidationError, match="enough available stock"):
        review_order_lines(
            order,
            lines=(
                OrderLineReviewInput(
                    line_id=line.id,
                    fulfilled_quantity=Decimal("4"),
                    reason="Actual weight",
                ),
            ),
            performed_by=employee,
        )
    balance.refresh_from_db()
    line.refresh_from_db()
    assert balance.reserved == Decimal("2.000")
    assert line.fulfilled_quantity is None

    review_order_lines(
        order,
        lines=(
            OrderLineReviewInput(
                line_id=line.id,
                fulfilled_quantity=Decimal("2.500"),
                reason="Actual weight",
            ),
        ),
        performed_by=employee,
    )
    balance.refresh_from_db()
    assert balance.reserved == Decimal("2.500")


@pytest.mark.django_db
def test_ready_invoice_allows_blank_variant_identifiers() -> None:
    store = _store()
    variant = _variant(store)
    variant.sku = ""
    variant.barcode = ""
    variant.full_clean()
    variant.save(update_fields=("sku", "barcode", "updated_at"))
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="3", reason="Opening stock")
    zone = _zone(store)
    customer = _customer(store, zone)
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1")),),
        idempotency_key=uuid4(),
    )
    order = start_order_picking(
        accept_order(order, performed_by=employee),
        performed_by=employee,
    )
    line = order.lines.get()
    review_order_lines(
        order,
        lines=(
            OrderLineReviewInput(
                line_id=line.id,
                fulfilled_quantity=Decimal("1"),
            ),
        ),
        performed_by=employee,
    )

    ready, invoice = mark_order_ready(order, performed_by=employee)

    assert ready.status == Order.Status.READY
    invoice_line = invoice.lines.get()
    assert invoice_line.sku == ""
    assert invoice_line.barcode == ""


@pytest.mark.django_db
def test_orders_api_settings_create_accept_reject_and_customers() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    variant = _variant(store, currency=ProductVariant.Currency.SYP)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Opening stock")
    employee = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="Order manager",
        name_en="Order manager",
        permission_codes=(
            "orders.view",
            "orders.accept",
            "orders.reject",
            "orders.edit",
            "orders.cancel",
            "orders.prepare",
            "orders.refund",
            "customers.view",
            "products.change_price",
        ),
    )
    assign_role(employee=employee, role=role)
    client = Client()
    client.force_login(employee.user)

    zones_url = reverse(
        "orders-api:zone-list",
        kwargs={"organization_id": store.organization.id},
    )
    zone_response = _json_request(
        client,
        "post",
        zones_url,
        {
            "name_ar": "داخل البلدة",
            "name_en": "Town",
            "delivery_fee_syp": "10000.00",
            "minimum_order_syp": "10000.00",
        },
    )
    assert zone_response.status_code == 201
    zone_id = zone_response.json()["id"]

    rate_url = reverse(
        "orders-api:exchange-rate",
        kwargs={"organization_id": store.organization.id},
    )
    assert _json_request(client, "put", rate_url, {"usd_to_syp": "15000.0000"}).status_code == 200

    customer_user = User.objects.create_user(
        phone_number="+963955550002",
        full_name="API Customer",
    )
    customer, _created = get_or_create_customer_profile(
        user=customer_user,
        organization=store.organization,
    )
    address_url = reverse(
        "orders-api:customer-address",
        kwargs={
            "organization_id": store.organization.id,
            "customer_id": customer.id,
        },
    )
    address_response = _json_request(
        client,
        "put",
        address_url,
        {
            "delivery_zone_id": zone_id,
            "latitude": "34.802075",
            "longitude": "38.996815",
            "description": "Main road",
            "floor_or_landmark": "Near the square",
        },
    )
    assert address_response.status_code == 200

    orders_url = reverse(
        "orders-api:order-list",
        kwargs={"organization_id": store.organization.id},
    )
    order_response = _json_request(
        client,
        "post",
        orders_url,
        {
            "branch_id": str(store.branch.id),
            "warehouse_id": str(store.warehouse.id),
            "customer_id": str(customer.id),
            "idempotency_key": str(uuid4()),
            "lines": [{"variant_id": str(variant.id), "quantity": "2.000"}],
        },
    )
    assert order_response.status_code == 201
    order_id = order_response.json()["id"]
    accept_url = reverse(
        "orders-api:order-accept",
        kwargs={"organization_id": store.organization.id, "order_id": order_id},
    )
    assert _json_request(client, "post", accept_url, {}).status_code == 200
    assert AuditLog.objects.filter(
        actor=employee,
        action="orders.order.accepted",
        resource_id=order_id,
    ).exists()
    start_url = reverse(
        "orders-api:order-start-picking",
        kwargs={"organization_id": store.organization.id, "order_id": order_id},
    )
    start_response = _json_request(client, "post", start_url, {})
    assert start_response.status_code == 200
    line_id = start_response.json()["lines"][0]["id"]
    review_url = reverse(
        "orders-api:order-lines-review",
        kwargs={"organization_id": store.organization.id, "order_id": order_id},
    )
    review_response = _json_request(
        client,
        "patch",
        review_url,
        {
            "lines": [
                {
                    "line_id": line_id,
                    "fulfilled_quantity": "1.500",
                    "reason": "Actual prepared weight",
                }
            ]
        },
    )
    assert review_response.status_code == 200
    ready_url = reverse(
        "orders-api:order-ready",
        kwargs={"organization_id": store.organization.id, "order_id": order_id},
    )
    ready_response = _json_request(client, "post", ready_url, {"confirm": True})
    assert ready_response.status_code == 200
    assert ready_response.json()["invoice"]["invoice_number"] == "INV-00000001"
    picking_report_url = reverse(
        "orders-api:order-picking-report",
        kwargs={"organization_id": store.organization.id, "order_id": order_id},
    )
    invoice_report_url = reverse(
        "orders-api:order-invoice-report",
        kwargs={"organization_id": store.organization.id, "order_id": order_id},
    )
    assert client.get(picking_report_url, {"lang": "ar"}).status_code == 200
    invoice_report = client.get(invoice_report_url, {"lang": "en"})
    assert invoice_report.status_code == 200
    assert b"INV-00000001" in invoice_report.content
    Order.objects.filter(id=order_id).update(status=Order.Status.DELIVERED)
    return_url = reverse(
        "orders-api:order-return",
        kwargs={"organization_id": store.organization.id, "order_id": order_id},
    )
    return_response = _json_request(
        client,
        "post",
        return_url,
        {
            "reason": "Customer returned the prepared item",
            "refund_delivery_fee": True,
            "lines": [
                {
                    "invoice_line_id": ready_response.json()["invoice"]["lines"][0]["id"],
                    "quantity": "1.500",
                    "condition": "saleable",
                }
            ],
        },
    )
    assert return_response.status_code == 201
    assert return_response.json()["return_number"] == "RET-00000001"
    assert return_response.json()["refund"]["status"] == "completed"
    assert Order.objects.get(id=order_id).status == Order.Status.RETURNED
    customers_url = reverse(
        "orders-api:customer-list",
        kwargs={"organization_id": store.organization.id},
    )
    customers_response = client.get(customers_url)
    assert customers_response.status_code == 200
    assert customers_response.json()["count"] == 1


@pytest.mark.django_db
def test_order_seeder_is_idempotent() -> None:
    store = _store()
    _employee(store)
    call_command("seed_orders", organization_slug=store.organization.slug, stdout=StringIO())
    first_counts = (
        DeliveryZone.objects.filter(organization=store.organization).count(),
        CustomerProfile.objects.filter(organization=store.organization).count(),
        Order.objects.filter(organization=store.organization).count(),
        SalesExchangeRate.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.RESERVATION,
        ).count(),
        Invoice.objects.filter(organization=store.organization).count(),
    )
    call_command("seed_orders", organization_slug=store.organization.slug, stdout=StringIO())
    second_counts = (
        DeliveryZone.objects.filter(organization=store.organization).count(),
        CustomerProfile.objects.filter(organization=store.organization).count(),
        Order.objects.filter(organization=store.organization).count(),
        SalesExchangeRate.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.RESERVATION,
        ).count(),
        Invoice.objects.filter(organization=store.organization).count(),
    )
    assert first_counts == second_counts
    assert first_counts == (1, 1, 2, 1, 4, 1)


@pytest.mark.django_db
def test_return_seeder_is_idempotent() -> None:
    store = _store()
    _employee(store)
    call_command("seed_returns", organization_slug=store.organization.slug, stdout=StringIO())
    first_counts = (
        OrderReturn.objects.filter(organization=store.organization).count(),
        Refund.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.RETURN_GOOD,
        ).count(),
    )
    call_command("seed_returns", organization_slug=store.organization.slug, stdout=StringIO())
    second_counts = (
        OrderReturn.objects.filter(organization=store.organization).count(),
        Refund.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.RETURN_GOOD,
        ).count(),
    )
    assert first_counts == second_counts == (1, 1, 1)
