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
from apps.orders.models import DeliveryZone, Order, SalesExchangeRate
from apps.orders.services import (
    OrderLineInput,
    accept_order,
    cancel_order,
    create_delivery_zone,
    create_order,
    reject_order,
    set_active_exchange_rate,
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
    )
    assert first_counts == second_counts
    assert first_counts == (1, 1, 1, 1, 2)
