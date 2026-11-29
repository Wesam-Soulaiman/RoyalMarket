from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse

from apps.catalog.models import Product, ProductVariant
from apps.catalog.services import VariantInput, create_category, create_product
from apps.inventory.models import InventoryBalance
from apps.orders.services import set_active_exchange_rate
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _variant(name: str, barcode: str, *, active: bool = True) -> VariantInput:
    return VariantInput(
        name_ar=name,
        name_en=name,
        sku=f"SKU-{barcode}",
        barcode=barcode,
        unit=ProductVariant.Unit.PIECE,
        unit_value=Decimal("1"),
        sale_type=ProductVariant.SaleType.UNIT,
        sale_price=Decimal("2.00"),
        sale_currency=ProductVariant.Currency.USD,
        offer_price=Decimal("1.50"),
        purchase_cost_usd=Decimal("0.80"),
        sort_order=0,
        is_active=active,
        is_default=True,
    )


def _create_product(
    *,
    slug: str,
    available: Decimal,
    active: bool = True,
) -> tuple[Product, ProductVariant, OrganizationSetup]:
    store = create_organization_with_defaults(
        organization_name_ar=f"متجر {slug}",
        organization_name_en=f"Store {slug}",
        organization_slug=slug,
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    root = create_category(
        organization=store.organization,
        parent=None,
        name_ar="مواد غذائية",
        name_en="Groceries",
        slug="groceries",
    )
    child = create_category(
        organization=store.organization,
        parent=root,
        name_ar="معلبات",
        name_en="Canned Food",
        slug="canned-food",
    )
    product = create_product(
        organization=store.organization,
        category=child,
        brand=None,
        name_ar="فاصولياء معلبة",
        name_en="Canned Beans",
        slug="canned-beans",
        variants=(_variant("قطعة", f"{slug}-001"),),
    )
    if not active:
        product.is_active = False
        product.save(update_fields=("is_active", "updated_at"))
    variant = product.variants.get()
    balance = InventoryBalance.objects.get(
        organization=store.organization,
        warehouse=store.warehouse,
        variant=variant,
    )
    balance.on_hand = available
    balance.save(update_fields=("on_hand", "updated_at"))
    set_active_exchange_rate(organization=store.organization, usd_to_syp=Decimal("13000"))
    return product, variant, store


@pytest.mark.django_db
def test_anonymous_storefront_returns_only_available_products() -> None:
    product, _variant_record, store = _create_product(
        slug="royal-market",
        available=Decimal("4"),
    )
    unavailable = create_product(
        organization=store.organization,
        category=product.category,
        brand=None,
        name_ar="منتج نافد",
        name_en="Unavailable Product",
        slug="unavailable-product",
        variants=(_variant("قطعة", "UNAVAILABLE-001"),),
    )
    unavailable_balance = InventoryBalance.objects.get(
        organization=store.organization,
        warehouse=store.warehouse,
        variant=unavailable.variants.get(),
    )
    unavailable_balance.on_hand = Decimal("0")
    unavailable_balance.save(update_fields=("on_hand", "updated_at"))

    response = Client().get(
        reverse(
            "storefront-api:product-list",
            kwargs={"organization_slug": store.organization.slug},
        )
    )

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert body["results"][0]["slug"] == product.slug
    variant = body["results"][0]["variants"][0]
    assert variant["available_quantity"] == "4.000"
    assert variant["sale_price_syp"] == "26000.00"
    assert variant["offer_price_syp"] == "19500.00"
    assert "purchase_cost_usd" not in variant
    assert "sku" not in variant
    assert "barcode" not in variant


@pytest.mark.django_db
def test_storefront_category_tree_counts_descendant_products_and_supports_filters() -> None:
    product, _variant_record, store = _create_product(
        slug="royal-market",
        available=Decimal("3"),
    )
    client = Client()
    category_response = client.get(
        reverse(
            "storefront-api:category-tree",
            kwargs={"organization_slug": store.organization.slug},
        )
    )
    filtered_response = client.get(
        reverse(
            "storefront-api:product-list",
            kwargs={"organization_slug": store.organization.slug},
        ),
        {"category": "groceries", "search": "Beans"},
    )

    assert category_response.status_code == 200
    assert category_response.json()[0]["product_count"] == 1
    assert category_response.json()[0]["children"][0]["product_count"] == 1
    assert filtered_response.status_code == 200
    assert filtered_response.json()["results"][0]["slug"] == product.slug


@pytest.mark.django_db
def test_storefront_detail_and_meta_hide_unavailable_products() -> None:
    product, _variant_record, store = _create_product(
        slug="royal-market",
        available=Decimal("0"),
    )
    client = Client()
    detail_response = client.get(
        reverse(
            "storefront-api:product-detail",
            kwargs={
                "organization_slug": store.organization.slug,
                "product_slug": product.slug,
            },
        )
    )
    meta_response = client.get(
        reverse(
            "storefront-api:meta",
            kwargs={"organization_slug": store.organization.slug},
        )
    )

    assert detail_response.status_code == 404
    assert meta_response.status_code == 200
    assert meta_response.json()["organization_slug"] == "royal-market"
    assert meta_response.json()["warehouse_id"] == str(store.warehouse.id)
