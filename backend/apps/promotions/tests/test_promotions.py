import json
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
from typing import Any
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.access_control.services import assign_role, create_role
from apps.catalog.models import ProductVariant
from apps.inventory.models import InventoryBalance
from apps.inventory.services import set_opening_balance
from apps.orders.services import (
    OrderLineInput,
    OrderLineReviewInput,
    accept_order,
    cancel_order,
    create_order,
    mark_order_ready,
    review_order_lines,
    set_active_exchange_rate,
    start_order_picking,
)
from apps.orders.tests.test_orders import _customer, _employee, _store, _variant, _zone
from apps.promotions.banner_services import process_marketing_banner
from apps.promotions.cache import invalidate_banners_cache, invalidate_promotions_cache
from apps.promotions.models import (
    Coupon,
    CouponRedemption,
    DiscountScope,
    DiscountType,
    MarketingBanner,
    OrderDiscount,
    Promotion,
)
from apps.promotions.services import (
    PricingLineInput,
    calculate_checkout_pricing,
    save_coupon,
    save_promotion,
)


def _window() -> tuple[datetime, datetime]:
    now = timezone.now()
    return now - timedelta(hours=1), now + timedelta(days=7)


def _promotion_values(**overrides: object) -> dict[str, Any]:
    starts_at, ends_at = _window()
    values: dict[str, Any] = {
        "name_ar": "عرض تجريبي",
        "name_en": "Demo promotion",
        "description_ar": "",
        "description_en": "",
        "discount_type": DiscountType.PERCENTAGE,
        "scope": DiscountScope.ORDER,
        "value": Decimal("20.00"),
        "buy_quantity": None,
        "get_quantity": None,
        "minimum_order_syp": None,
        "maximum_discount_syp": None,
        "starts_at": starts_at,
        "ends_at": ends_at,
        "priority": 100,
        "is_combinable_with_coupon": False,
        "is_active": True,
    }
    values.update(overrides)
    return values


def _coupon_values(code: str = "SAVE10", **overrides: object) -> dict[str, Any]:
    starts_at, ends_at = _window()
    values: dict[str, Any] = {
        "code": code,
        "name_ar": "كوبون تجريبي",
        "name_en": "Demo coupon",
        "description_ar": "",
        "description_en": "",
        "discount_type": DiscountType.PERCENTAGE,
        "scope": DiscountScope.ORDER,
        "value": Decimal("10.00"),
        "minimum_order_syp": None,
        "maximum_discount_syp": None,
        "usage_limit_total": None,
        "usage_limit_per_customer": 1,
        "starts_at": starts_at,
        "ends_at": ends_at,
        "is_combinable_with_promotions": False,
        "is_active": True,
    }
    values.update(overrides)
    return values


@pytest.mark.django_db
def test_pricing_selects_best_promotion_and_stacks_only_when_both_rules_allow_it() -> None:
    store = _store()
    variant = _variant(store)
    customer = _customer(store, _zone(store))
    employee = _employee(store)
    save_promotion(
        organization=store.organization,
        performed_by=employee,
        target_ids=(),
        **_promotion_values(value=Decimal("15.00"), priority=1),
    )
    save_promotion(
        organization=store.organization,
        performed_by=employee,
        target_ids=(),
        **_promotion_values(
            name_en="Best promotion",
            value=Decimal("20.00"),
            priority=200,
            is_combinable_with_coupon=True,
        ),
    )
    save_coupon(
        organization=store.organization,
        performed_by=employee,
        target_ids=(),
        **_coupon_values(is_combinable_with_promotions=True),
    )
    save_coupon(
        organization=store.organization,
        performed_by=employee,
        target_ids=(),
        **_coupon_values(code="ONLY10"),
    )
    invalidate_promotions_cache(store.organization.id)
    lines = (
        PricingLineInput(
            variant=variant,
            quantity=Decimal("1.000"),
            unit_price_syp=Decimal("100000.00"),
            gross_syp=Decimal("100000.00"),
        ),
    )

    automatic = calculate_checkout_pricing(
        organization=store.organization,
        customer=customer,
        lines=lines,
    )
    stacked = calculate_checkout_pricing(
        organization=store.organization,
        customer=customer,
        lines=lines,
        coupon_code="save10",
    )
    coupon_only = calculate_checkout_pricing(
        organization=store.organization,
        customer=customer,
        lines=lines,
        coupon_code="ONLY10",
    )

    assert automatic.discount_syp == Decimal("20000.00")
    assert [application.source for application in stacked.applications] == [
        OrderDiscount.Source.PROMOTION,
        OrderDiscount.Source.COUPON,
    ]
    assert stacked.discount_syp == Decimal("28000.00")
    assert coupon_only.discount_syp == Decimal("10000.00")
    assert len(coupon_only.applications) == 1


@pytest.mark.django_db
def test_buy_x_get_y_is_recalculated_from_the_fulfilled_quantity() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="6", reason="Opening stock")
    customer = _customer(store, _zone(store))
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    save_promotion(
        organization=store.organization,
        performed_by=employee,
        target_ids=(variant.id,),
        **_promotion_values(
            discount_type=DiscountType.BUY_X_GET_Y,
            scope=DiscountScope.VARIANT,
            value=Decimal("0.00"),
            buy_quantity=2,
            get_quantity=1,
        ),
    )
    invalidate_promotions_cache(store.organization.id)
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("3.000")),),
        idempotency_key=uuid4(),
    )
    assert order.discount_syp == Decimal("60000.00")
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
                fulfilled_quantity=Decimal("2.000"),
                reason="One unit unavailable",
            ),
        ),
        performed_by=employee,
    )

    ready_order, invoice = mark_order_ready(order, performed_by=employee)

    discount = OrderDiscount.objects.get(order=ready_order)
    assert ready_order.final_discount_syp == Decimal("0.00")
    assert discount.final_amount_syp == Decimal("0.00")
    assert invoice.discount_syp == Decimal("0.00")
    assert invoice.lines.get().discount_syp == Decimal("0.00")


@pytest.mark.django_db
def test_cancelling_an_order_releases_coupon_usage() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="5", reason="Opening stock")
    customer = _customer(store, _zone(store))
    employee = _employee(store)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    save_coupon(
        organization=store.organization,
        performed_by=employee,
        target_ids=(),
        **_coupon_values(usage_limit_total=1),
    )
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1.000")),),
        idempotency_key=uuid4(),
        coupon_code="save10",
    )
    redemption = CouponRedemption.objects.get(order=order)
    assert bool(redemption.is_active) is True
    with pytest.raises(ValidationError, match="usage limit"):
        create_order(
            organization=store.organization,
            branch=store.branch,
            warehouse=store.warehouse,
            customer=customer,
            lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1.000")),),
            idempotency_key=uuid4(),
            coupon_code="SAVE10",
        )

    cancel_order(order, reason="Customer request", performed_by=employee)
    redemption.refresh_from_db()
    assert bool(redemption.is_active) is False
    replacement = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1.000")),),
        idempotency_key=uuid4(),
        coupon_code="SAVE10",
    )
    assert replacement.discount_syp == Decimal("6000.00")


@pytest.mark.django_db
def test_marketing_api_and_storefront_quote_use_the_same_pricing_rules() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    variant = _variant(store, currency=ProductVariant.Currency.SYP)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="5", reason="Opening stock")
    customer = _customer(store, _zone(store))
    employee = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="مسؤول العروض",
        name_en="Promotion manager",
        permission_codes=("promotions.manage",),
    )
    assign_role(employee=employee, role=role)
    starts_at, ends_at = _window()
    admin_client = Client()
    admin_client.force_login(employee.user)
    list_url = reverse(
        "promotions-api:promotion-list",
        kwargs={"organization_id": store.organization.id},
    )
    created = admin_client.post(
        list_url,
        data=json.dumps(
            {
                "name_ar": "خصم الطلب",
                "name_en": "Order discount",
                "discount_type": "percentage",
                "scope": "order",
                "value": "5.00",
                "starts_at": starts_at.isoformat(),
                "ends_at": ends_at.isoformat(),
                "target_ids": [],
            }
        ),
        content_type="application/json",
    )
    assert created.status_code == 201
    assert admin_client.get(list_url).json()["count"] == 1

    invalidate_promotions_cache(store.organization.id)
    customer_client = Client()
    customer_client.force_login(customer.user)
    quote = customer_client.post(
        reverse(
            "storefront-promotions-api:checkout-quote",
            kwargs={"organization_slug": store.organization.slug},
        ),
        data=json.dumps(
            {
                "lines": [{"variant_id": str(variant.id), "quantity": "2.000"}],
                "coupon_code": "",
            }
        ),
        content_type="application/json",
    )

    assert quote.status_code == 200
    assert quote.json()["subtotal_syp"] == "120000.00"
    assert quote.json()["discount_syp"] == "6000.00"
    assert quote.json()["applications"][0]["source_type"] == "promotion"


@pytest.mark.django_db
def test_storefront_product_exposes_targeted_promotion_badge() -> None:
    store = _store()
    variant = _variant(store, currency=ProductVariant.Currency.SYP)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="5", reason="Opening stock")
    employee = _employee(store)
    save_promotion(
        organization=store.organization,
        performed_by=employee,
        target_ids=(variant.product.category_id,),
        **_promotion_values(
            name_ar="خصم القسم",
            name_en="Category promotion",
            scope=DiscountScope.CATEGORY,
            value=Decimal("12.00"),
        ),
    )
    invalidate_promotions_cache(store.organization.id)

    response = Client().get(
        reverse(
            "storefront-api:product-list",
            kwargs={"organization_slug": store.organization.slug},
        )
    )

    assert response.status_code == 200
    promotion = response.json()["results"][0]["variants"][0]["promotion"]
    assert promotion["name_en"] == "Category promotion"
    assert promotion["discount_type"] == "percentage"
    assert promotion["value"] == 12.0

    offers_response = Client().get(
        reverse(
            "storefront-api:product-list",
            kwargs={"organization_slug": store.organization.slug},
        ),
        {"offers": "true"},
    )
    assert offers_response.status_code == 200
    assert offers_response.json()["count"] == 1
    assert offers_response.json()["results"][0]["id"] == str(variant.product_id)


@pytest.mark.django_db
def test_promotion_seeder_is_idempotent_and_preserves_existing_rules() -> None:
    store = _store()
    _employee(store)

    call_command("seed_promotions", organization_slug=store.organization.slug, stdout=StringIO())
    promotion = Promotion.objects.get(
        organization=store.organization,
        name_en="Royal Market welcome offer",
    )
    promotion.value = Decimal("7.00")
    promotion.full_clean()
    promotion.save(update_fields=("value", "updated_at"))
    call_command("seed_promotions", organization_slug=store.organization.slug, stdout=StringIO())

    promotion.refresh_from_db()
    assert promotion.value == Decimal("7.00")
    assert Promotion.objects.filter(organization=store.organization).count() == 1
    assert Coupon.objects.filter(organization=store.organization, code="ROYAL10").count() == 1


def _banner_upload(name: str = "banner.png") -> SimpleUploadedFile:
    image = Image.new("RGB", (1400, 560), "#CDEFE7")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@pytest.mark.django_db
def test_banner_admin_api_processing_and_public_storefront_listing() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    variant = _variant(store)
    employee = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="مسؤول البنرات",
        name_en="Banner manager",
        permission_codes=("promotions.manage",),
    )
    assign_role(employee=employee, role=role)
    starts_at, ends_at = _window()
    client = Client()
    client.force_login(employee.user)
    list_url = reverse(
        "promotions-api:banner-list",
        kwargs={"organization_id": store.organization.id},
    )
    response = client.post(
        list_url,
        {
            "image": _banner_upload(),
            "title_ar": "عرض القسم",
            "title_en": "Category banner",
            "description_ar": "اكتشف منتجات القسم",
            "description_en": "Explore the category",
            "button_label_ar": "تسوق الآن",
            "button_label_en": "Shop now",
            "target_type": MarketingBanner.TargetType.CATEGORY,
            "target_category_id": str(variant.product.category_id),
            "background_color": "#DDF4EF",
            "text_color": "#173E3A",
            "starts_at": starts_at.isoformat(),
            "ends_at": ends_at.isoformat(),
            "sort_order": "10",
            "is_active": "true",
        },
    )
    assert response.status_code == 201, response.json()
    banner = MarketingBanner.objects.get(id=response.json()["id"])
    process_marketing_banner(banner.id)
    invalidate_banners_cache(store.organization.id)

    storefront = Client().get(
        reverse(
            "storefront-promotions-api:banner-list",
            kwargs={"organization_slug": store.organization.slug},
        )
    )
    assert storefront.status_code == 200
    payload = storefront.json()[0]
    assert payload["title_en"] == "Category banner"
    assert payload["desktop_url"].endswith("desktop.webp")
    assert payload["mobile_url"].endswith("mobile.webp")
    assert payload["target_url"] == f"/products?category={variant.product.category.slug}"
    assert payload["is_external"] is False

    detail_url = reverse(
        "promotions-api:banner-detail",
        kwargs={"organization_id": store.organization.id, "banner_id": banner.id},
    )
    updated = client.patch(
        detail_url,
        data=json.dumps({"title_en": "Updated banner", "is_active": False}),
        content_type="application/json",
    )
    assert updated.status_code == 200, updated.json()
    assert updated.json()["title_en"] == "Updated banner"
    assert updated.json()["is_active"] is False
    assert client.delete(detail_url).status_code == 204
    assert not MarketingBanner.objects.filter(id=banner.id).exists()


@pytest.mark.django_db
def test_banner_seeder_is_idempotent_and_preserves_existing_content() -> None:
    store = _store()
    _employee(store)
    call_command("seed_banners", organization_slug=store.organization.slug, stdout=StringIO())
    banner = MarketingBanner.objects.get(
        organization=store.organization,
        title_en="Fresh groceries delivered fast",
    )
    banner.title_ar = "عنوان مخصص"
    banner.save(update_fields=("title_ar", "updated_at"))
    call_command("seed_banners", organization_slug=store.organization.slug, stdout=StringIO())

    banner.refresh_from_db()
    assert banner.title_ar == "عنوان مخصص"
    assert MarketingBanner.objects.filter(organization=store.organization).count() == 1
