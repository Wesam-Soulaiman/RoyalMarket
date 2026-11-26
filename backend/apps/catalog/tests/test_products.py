import json
from decimal import Decimal
from io import BytesIO, StringIO
from typing import Any
from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from PIL import Image

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.catalog.image_services import process_product_image
from apps.catalog.models import (
    Brand,
    Category,
    Product,
    ProductImage,
    ProductOption,
    ProductVariant,
    ProductVariantOptionValue,
)
from apps.catalog.services import (
    OptionSelectionInput,
    OptionValueInput,
    ProductOptionInput,
    VariantInput,
    create_brand,
    create_category,
    create_product,
    set_product_active,
    update_product,
)
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _store(slug: str) -> OrganizationSetup:
    return create_organization_with_defaults(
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


def _catalog(store: OrganizationSetup) -> tuple[Category, Brand]:
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar="مشروبات",
        name_en="Beverages",
        slug="beverages",
    )
    brand = create_brand(
        organization=store.organization,
        name_ar="نورا",
        name_en="Noura",
        slug="noura",
    )
    return category, brand


def _variant(
    name: str,
    barcode: str,
    *,
    variant_id: UUID | None = None,
    is_default: bool = False,
    is_active: bool = True,
    option_selections: tuple[OptionSelectionInput, ...] | None = None,
) -> VariantInput:
    return VariantInput(
        id=variant_id,
        name_ar=name,
        name_en=name,
        sku=f"SKU-{barcode}",
        barcode=barcode,
        unit=ProductVariant.Unit.LITER,
        unit_value=Decimal("1.000"),
        sale_type=ProductVariant.SaleType.UNIT,
        sale_price=Decimal("2.00"),
        sale_currency=ProductVariant.Currency.USD,
        offer_price=Decimal("1.75"),
        purchase_cost_usd=Decimal("1.1000"),
        sort_order=0,
        is_default=is_default,
        is_active=is_active,
        option_selections=option_selections,
    )


def _options() -> tuple[ProductOptionInput, ...]:
    return (
        ProductOptionInput(
            code="scent",
            name_ar="الرائحة",
            name_en="Scent",
            is_required=True,
            sort_order=10,
            is_active=True,
            values=(
                OptionValueInput("lemon", "ليمون", "Lemon", "", 10, True),
                OptionValueInput("apple", "تفاح", "Apple", "", 20, True),
            ),
        ),
        ProductOptionInput(
            code="color",
            name_ar="اللون",
            name_en="Color",
            is_required=True,
            sort_order=20,
            is_active=True,
            values=(
                OptionValueInput("yellow", "أصفر", "Yellow", "#FACC15", 10, True),
                OptionValueInput("green", "أخضر", "Green", "#22C55E", 20, True),
            ),
        ),
    )


@pytest.mark.django_db
def test_product_service_creates_variants_and_normalizes_default() -> None:
    store = _store("royal-market")
    category, brand = _catalog(store)

    product = create_product(
        organization=store.organization,
        category=category,
        brand=brand,
        name_ar="سائل جلي نورا",
        name_en="Noura Dishwashing Liquid",
        slug="noura-dishwashing-liquid",
        variants=(
            _variant("1 لتر", "100000000001"),
            _variant("2 لتر", "100000000002"),
        ),
    )

    variants = list(product.variants.order_by("barcode"))
    assert len(variants) == 2
    assert variants[0].is_default
    assert not variants[1].is_default
    assert variants[0].sku == "SKU-100000000001"
    assert variants[0].offer_price == Decimal("1.75")


@pytest.mark.django_db
def test_product_service_creates_structured_options_and_validates_required_selections() -> None:
    store = _store("royal-market")
    category, brand = _catalog(store)

    with pytest.raises(ValidationError):
        create_product(
            organization=store.organization,
            category=category,
            brand=brand,
            name_ar="منتج غير مكتمل",
            name_en="Incomplete Product",
            slug="incomplete-product",
            options=_options(),
            variants=(
                _variant(
                    "ليمون 1 لتر",
                    "100000000001",
                    option_selections=(OptionSelectionInput("scent", "lemon"),),
                ),
            ),
        )
    assert not Product.objects.filter(slug="incomplete-product").exists()

    product = create_product(
        organization=store.organization,
        category=category,
        brand=brand,
        name_ar="سائل جلي نورا",
        name_en="Noura Dishwashing Liquid",
        slug="noura-dishwashing-liquid",
        options=_options(),
        variants=(
            _variant(
                "ليمون أصفر 1 لتر",
                "100000000001",
                option_selections=(
                    OptionSelectionInput("scent", "lemon"),
                    OptionSelectionInput("color", "yellow"),
                ),
            ),
        ),
    )

    assert ProductOption.objects.filter(product=product).count() == 2
    link_codes = set(
        ProductVariantOptionValue.objects.filter(variant__product=product).values_list(
            "option__code",
            "value__code",
        )
    )
    assert link_codes == {("scent", "lemon"), ("color", "yellow")}

    color = product.options.prefetch_related("values").get(code="color")
    yellow = color.values.get(code="yellow")
    with pytest.raises(ValidationError):
        update_product(
            product,
            category=category,
            brand=brand,
            name_ar=product.name_ar,
            name_en=product.name_en,
            slug=product.slug,
            description_ar=product.description_ar,
            description_en=product.description_en,
            sort_order=product.sort_order,
            options=(
                ProductOptionInput(
                    id=color.id,
                    code=color.code,
                    name_ar=color.name_ar,
                    name_en=color.name_en,
                    is_required=color.is_required,
                    sort_order=color.sort_order,
                    is_active=True,
                    values=(
                        OptionValueInput(
                            id=yellow.id,
                            code=yellow.code,
                            name_ar=yellow.name_ar,
                            name_en=yellow.name_en,
                            color_hex=yellow.color_hex,
                            sort_order=yellow.sort_order,
                            is_active=False,
                        ),
                    ),
                ),
            ),
        )
    yellow.refresh_from_db()
    assert yellow.is_active


@pytest.mark.django_db
def test_product_service_updates_default_and_keeps_an_active_variant() -> None:
    store = _store("royal-market")
    category, brand = _catalog(store)
    product = create_product(
        organization=store.organization,
        category=category,
        brand=brand,
        name_ar="سائل جلي نورا",
        name_en="Noura Dishwashing Liquid",
        slug="noura-dishwashing-liquid",
        variants=(
            _variant("1 لتر", "100000000001", is_default=True),
            _variant("2 لتر", "100000000002"),
        ),
    )
    first, second = list(product.variants.order_by("barcode"))

    update_product(
        product,
        category=category,
        brand=brand,
        name_ar=product.name_ar,
        name_en=product.name_en,
        slug=product.slug,
        description_ar="",
        description_en="",
        sort_order=0,
        variants=(
            _variant(
                "1 لتر",
                "100000000001",
                variant_id=first.id,
                is_active=False,
            ),
            _variant(
                "2 لتر",
                "100000000002",
                variant_id=second.id,
                is_default=True,
            ),
        ),
    )

    first.refresh_from_db()
    second.refresh_from_db()
    assert not first.is_active
    assert not first.is_default
    assert second.is_active
    assert second.is_default

    with pytest.raises(ValidationError):
        update_product(
            product,
            category=category,
            brand=brand,
            name_ar=product.name_ar,
            name_en=product.name_en,
            slug=product.slug,
            description_ar="",
            description_en="",
            sort_order=0,
            variants=(
                _variant(
                    "2 لتر",
                    "100000000002",
                    variant_id=second.id,
                    is_active=False,
                ),
            ),
        )


@pytest.mark.django_db
def test_product_rejects_cross_tenant_relations_and_duplicate_barcode() -> None:
    first_store = _store("first-store")
    second_store = _store("second-store")
    first_category, first_brand = _catalog(first_store)
    second_category, _second_brand = _catalog(second_store)

    with pytest.raises(ValidationError):
        create_product(
            organization=first_store.organization,
            category=second_category,
            brand=first_brand,
            name_ar="منتج خاطئ",
            name_en="Invalid Product",
            slug="invalid-product",
            variants=(_variant("افتراضي", "100000000001"),),
        )

    create_product(
        organization=first_store.organization,
        category=first_category,
        brand=first_brand,
        name_ar="المنتج الأول",
        name_en="First Product",
        slug="first-product",
        variants=(_variant("افتراضي", "100000000001"),),
    )
    with pytest.raises(ValidationError):
        create_product(
            organization=first_store.organization,
            category=first_category,
            brand=first_brand,
            name_ar="المنتج الثاني",
            name_en="Second Product",
            slug="second-product",
            variants=(_variant("افتراضي", "100000000001"),),
        )
    assert not Product.objects.filter(slug="second-product").exists()


@pytest.mark.django_db
def test_product_activation_requires_active_relations() -> None:
    store = _store("royal-market")
    category, brand = _catalog(store)
    product = create_product(
        organization=store.organization,
        category=category,
        brand=brand,
        name_ar="منتج",
        name_en="Product",
        slug="product",
        variants=(_variant("افتراضي", "100000000001"),),
    )
    set_product_active(product, is_active=False)
    category.is_active = False
    category.save(update_fields=("is_active", "updated_at"))

    with pytest.raises(ValidationError):
        set_product_active(product, is_active=True)


def _employee(store: OrganizationSetup) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number="+963977109999",
        full_name="Catalog Manager",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="CATALOG-001",
    )


def _manager(store: OrganizationSetup) -> EmployeeProfile:
    employee = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="مدير الكتالوج",
        name_en="Catalog manager",
        permission_codes=("catalog.manage", "catalog.view"),
    )
    assign_role(employee=employee, role=role)
    return employee


def _json_request(client: Client, method: str, url: str, data: dict[str, object]) -> Any:
    return getattr(client, method)(url, data=json.dumps(data), content_type="application/json")


def _uploaded_product_image(name: str, color: tuple[int, int, int]) -> SimpleUploadedFile:
    buffer = BytesIO()
    Image.new("RGB", (1400, 900), color).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@pytest.mark.django_db
def test_product_api_crud_search_status_and_audit() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store("royal-market")
    category, brand = _catalog(store)
    manager = _manager(store)
    client = Client()
    client.force_login(manager.user)
    list_url = reverse(
        "catalog-api:product-list",
        kwargs={"organization_id": store.organization.id},
    )
    payload: dict[str, object] = {
        "category_id": str(category.id),
        "brand_id": str(brand.id),
        "name_ar": "سائل جلي نورا",
        "name_en": "Noura Dishwashing Liquid",
        "slug": "noura-dishwashing-liquid",
        "options": [
            {
                "code": "scent",
                "name_ar": "الرائحة",
                "name_en": "Scent",
                "values": [
                    {
                        "code": "lemon",
                        "name_ar": "ليمون",
                        "name_en": "Lemon",
                    }
                ],
            },
            {
                "code": "color",
                "name_ar": "اللون",
                "name_en": "Color",
                "values": [
                    {
                        "code": "yellow",
                        "name_ar": "أصفر",
                        "name_en": "Yellow",
                        "color_hex": "#FACC15",
                    }
                ],
            },
        ],
        "variants": [
            {
                "name_ar": "ليمون 1 لتر",
                "name_en": "Lemon 1 Liter",
                "sku": "NOURA-LEMON-1L",
                "barcode": "100000000001",
                "unit": "liter",
                "unit_value": "1.000",
                "sale_type": "unit",
                "sale_price": "2.00",
                "sale_currency": "USD",
                "offer_price": "1.75",
                "purchase_cost_usd": "1.1000",
                "is_default": True,
                "option_selections": [
                    {"option_code": "scent", "value_code": "lemon"},
                    {"option_code": "color", "value_code": "yellow"},
                ],
            }
        ],
    }

    create_response = _json_request(client, "post", list_url, payload)
    assert create_response.status_code == 201
    body = create_response.json()
    product_id = UUID(body["id"])
    assert body["category"]["id"] == str(category.id)
    assert body["variants"][0]["sale_price"] == "2.00"
    assert body["options"][0]["code"] == "scent"
    assert body["variants"][0]["option_selections"] == [
        {
            "option_id": body["options"][0]["id"],
            "option_code": "scent",
            "option_name_ar": "الرائحة",
            "option_name_en": "Scent",
            "value_id": body["options"][0]["values"][0]["id"],
            "value_code": "lemon",
            "value_name_ar": "ليمون",
            "value_name_en": "Lemon",
            "color_hex": "",
        },
        {
            "option_id": body["options"][1]["id"],
            "option_code": "color",
            "option_name_ar": "اللون",
            "option_name_en": "Color",
            "value_id": body["options"][1]["values"][0]["id"],
            "value_code": "yellow",
            "value_name_ar": "أصفر",
            "value_name_en": "Yellow",
            "color_hex": "#FACC15",
        },
    ]

    search_response = client.get(list_url, {"search": "100000000001"})
    assert search_response.status_code == 200
    assert search_response.json()["count"] == 1

    detail_url = reverse(
        "catalog-api:product-detail",
        kwargs={"organization_id": store.organization.id, "product_id": product_id},
    )
    patch_response = _json_request(
        client,
        "patch",
        detail_url,
        {"description_ar": "سائل جلي للاستخدام المنزلي"},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["description_ar"] == "سائل جلي للاستخدام المنزلي"

    status_url = reverse(
        "catalog-api:product-status",
        kwargs={"organization_id": store.organization.id, "product_id": product_id},
    )
    status_response = _json_request(client, "put", status_url, {"is_active": False})
    assert status_response.status_code == 200
    assert status_response.json()["is_active"] is False
    assert AuditLog.objects.filter(
        actor=manager,
        action="catalog.product.updated",
        resource_id=str(product_id),
    ).exists()


@pytest.mark.django_db
def test_product_image_api_upload_process_reorder_and_delete() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store("royal-market")
    category, brand = _catalog(store)
    product = create_product(
        organization=store.organization,
        category=category,
        brand=brand,
        name_ar="سائل جلي نورا",
        name_en="Noura Dishwashing Liquid",
        slug="noura-dishwashing-liquid",
        variants=(_variant("1 لتر", "100000000001"),),
    )
    manager = _manager(store)
    client = Client()
    client.force_login(manager.user)
    list_url = reverse(
        "catalog-api:product-image-list",
        kwargs={"organization_id": store.organization.id, "product_id": product.id},
    )

    first_response = client.post(
        list_url,
        {
            "image": _uploaded_product_image("front.png", (250, 204, 21)),
            "alt_text_ar": "الواجهة الأمامية",
            "alt_text_en": "Front view",
        },
    )
    assert first_response.status_code == 201
    first = ProductImage.objects.get(id=first_response.json()["id"])
    assert first.is_primary
    process_product_image(first.id)
    first.refresh_from_db()
    assert first.status == ProductImage.Status.READY
    assert first.thumbnail.name.endswith("thumbnail.webp")
    assert first.thumbnail_width == 320
    assert first.thumbnail_height > 0

    second_response = client.post(
        list_url,
        {"image": _uploaded_product_image("back.png", (34, 197, 94))},
    )
    assert second_response.status_code == 201
    second = ProductImage.objects.get(id=second_response.json()["id"])
    order_url = reverse(
        "catalog-api:product-image-order",
        kwargs={"organization_id": store.organization.id, "product_id": product.id},
    )
    order_response = _json_request(
        client,
        "put",
        order_url,
        {
            "image_ids": [str(second.id), str(first.id)],
            "primary_image_id": str(second.id),
        },
    )
    assert order_response.status_code == 200
    first_after_reorder = ProductImage.objects.get(pk=first.pk)
    second_after_reorder = ProductImage.objects.get(pk=second.pk)
    assert second_after_reorder.is_primary
    assert second_after_reorder.sort_order == 10
    assert not first_after_reorder.is_primary

    detail_url = reverse(
        "catalog-api:product-image-detail",
        kwargs={
            "organization_id": store.organization.id,
            "product_id": product.id,
            "image_id": second.id,
        },
    )
    patch_response = _json_request(
        client,
        "patch",
        detail_url,
        {"alt_text_ar": "صورة العبوة من الخلف"},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["alt_text_ar"] == "صورة العبوة من الخلف"

    delete_response = client.delete(detail_url)
    assert delete_response.status_code == 204
    first_after_delete = ProductImage.objects.get(pk=first.pk)
    assert first_after_delete.is_primary
    assert AuditLog.objects.filter(
        actor=manager,
        action="catalog.product_image.deleted",
        resource_id=str(second.id),
    ).exists()


@pytest.mark.django_db
def test_product_image_api_rejects_invalid_file() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store("royal-market")
    category, brand = _catalog(store)
    product = create_product(
        organization=store.organization,
        category=category,
        brand=brand,
        name_ar="منتج",
        name_en="Product",
        slug="product",
        variants=(_variant("افتراضي", "100000000001"),),
    )
    manager = _manager(store)
    client = Client()
    client.force_login(manager.user)
    list_url = reverse(
        "catalog-api:product-image-list",
        kwargs={"organization_id": store.organization.id, "product_id": product.id},
    )

    response = client.post(
        list_url,
        {"image": SimpleUploadedFile("invalid.txt", b"not-an-image", "text/plain")},
    )
    assert response.status_code == 400
    assert not ProductImage.objects.filter(product=product).exists()
