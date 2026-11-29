import json
from decimal import Decimal
from uuid import uuid4

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.services.profiles import get_or_create_customer_profile
from apps.catalog.models import ProductVariant
from apps.catalog.services import VariantInput, create_category, create_product
from apps.inventory.models import InventoryBalance
from apps.orders.models import CustomerAddress, Order
from apps.orders.services import create_delivery_zone
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _setup_store(slug: str = "royal-market") -> tuple[OrganizationSetup, ProductVariant]:
    store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug=slug,
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar="مواد غذائية",
        name_en="Groceries",
        slug="groceries",
    )
    product = create_product(
        organization=store.organization,
        category=category,
        brand=None,
        name_ar="منتج متوفر",
        name_en="Available Product",
        slug="available-product",
        variants=(
            VariantInput(
                name_ar="قطعة",
                name_en="Piece",
                sku="STOREFRONT-001",
                barcode="963000000111",
                unit=ProductVariant.Unit.PIECE,
                unit_value=Decimal("1"),
                sale_type=ProductVariant.SaleType.UNIT,
                sale_price=Decimal("30000"),
                sale_currency=ProductVariant.Currency.SYP,
                offer_price=None,
                purchase_cost_usd=Decimal("1"),
                sort_order=0,
                is_active=True,
                is_default=True,
            ),
        ),
    )
    variant = product.variants.get()
    balance = InventoryBalance.objects.get(
        organization=store.organization,
        warehouse=store.warehouse,
        variant=variant,
    )
    balance.on_hand = Decimal("10")
    balance.save(update_fields=("on_hand", "updated_at"))
    return store, variant


def _user(phone: str) -> User:
    return User.objects.create_user(
        phone_number=phone,
        password="RoyalMarket#123",
        is_phone_verified=True,
    )


def _url(name: str, slug: str = "royal-market", **kwargs: object) -> str:
    return reverse(
        f"storefront-orders-api:{name}",
        kwargs={"organization_slug": slug, **kwargs},
    )


@pytest.mark.django_db
def test_public_storefront_returns_only_active_delivery_zones() -> None:
    store, _variant = _setup_store()
    create_delivery_zone(
        organization=store.organization,
        name_ar="داخل البلدة",
        name_en="Town",
        delivery_fee_syp=Decimal("10000"),
        minimum_order_syp=Decimal("25000"),
        free_delivery_threshold_syp=Decimal("250000"),
    )
    create_delivery_zone(
        organization=store.organization,
        name_ar="منطقة متوقفة",
        name_en="Inactive",
        delivery_fee_syp=Decimal("0"),
        is_active=False,
    )

    response = Client().get(_url("zone-list"))

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name_en"] == "Town"


@pytest.mark.django_db
def test_customer_can_create_and_update_only_their_single_address() -> None:
    store, _variant = _setup_store()
    zone = create_delivery_zone(
        organization=store.organization,
        name_ar="داخل البلدة",
        name_en="Town",
        delivery_fee_syp=Decimal("10000"),
    )
    user = _user("+963944300001")
    customer, _created = get_or_create_customer_profile(
        user=user,
        organization=store.organization,
    )
    client = Client()
    client.force_login(user)
    payload = {
        "delivery_zone_id": str(zone.id),
        "latitude": "34.802075",
        "longitude": "38.996815",
        "description": "الشارع الرئيسي، بناء رويال",
        "floor_or_landmark": "قرب ساحة البلدة",
    }

    created = client.put(
        _url("address"),
        data=json.dumps(payload),
        content_type="application/json",
    )
    payload["description"] = "المنزل بجانب المدرسة"
    updated = client.put(
        _url("address"),
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert created.status_code == 200
    assert updated.status_code == 200
    assert updated.json()["description"] == "المنزل بجانب المدرسة"
    assert CustomerAddress.objects.filter(customer=customer).count() == 1


@pytest.mark.django_db
def test_customer_checkout_is_scoped_and_idempotent() -> None:
    store, variant = _setup_store()
    zone = create_delivery_zone(
        organization=store.organization,
        name_ar="داخل البلدة",
        name_en="Town",
        delivery_fee_syp=Decimal("10000"),
        minimum_order_syp=Decimal("25000"),
    )
    user = _user("+963944300002")
    customer, _created = get_or_create_customer_profile(
        user=user,
        organization=store.organization,
    )
    address = CustomerAddress.objects.create(
        organization=store.organization,
        customer=customer,
        delivery_zone=zone,
        latitude=Decimal("34.802075"),
        longitude=Decimal("38.996815"),
        description="المنزل",
    )
    address.full_clean()
    key = uuid4()
    payload = {
        "idempotency_key": str(key),
        "notes": "اتصل عند الوصول",
        "lines": [{"variant_id": str(variant.id), "quantity": "1.000"}],
    }
    client = Client()
    client.force_login(user)

    created = client.post(
        _url("order-list"),
        data=json.dumps(payload),
        content_type="application/json",
    )
    replayed = client.post(
        _url("order-list"),
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert created.status_code == 201
    assert replayed.status_code == 200
    assert created.json()["id"] == replayed.json()["id"]
    assert created.json()["total_syp"] == "40000.00"
    assert "sku" not in created.json()["lines"][0]
    assert "barcode" not in created.json()["lines"][0]
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    assert balance.reserved == Decimal("1.000")
    assert Order.objects.filter(customer=customer).count() == 1

    other_user = _user("+963944300003")
    get_or_create_customer_profile(user=other_user, organization=store.organization)
    client.force_login(other_user)
    conflict = client.post(
        _url("order-list"),
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert conflict.status_code == 409
