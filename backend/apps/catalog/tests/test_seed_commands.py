from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalog.models import (
    Brand,
    Category,
    Product,
    ProductImage,
    ProductOption,
    ProductVariant,
    ProductVariantOptionValue,
)
from apps.catalog.seed_data import BRAND_SEEDS, PRODUCT_SEEDS, count_category_seeds
from apps.organizations.services import create_organization_with_defaults


@pytest.mark.django_db
def test_seed_categories_is_idempotent_and_preserves_existing_values() -> None:
    store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    first_output = StringIO()
    second_output = StringIO()

    call_command("seed_categories", stdout=first_output)
    beverages = Category.objects.get(organization=store.organization, slug="beverages")
    beverages.name_en = "Employee Edited Beverages"
    beverages.save(update_fields=("name_en", "updated_at"))
    call_command("seed_categories", stdout=second_output)

    assert (
        Category.objects.filter(organization=store.organization).count() == count_category_seeds()
    )
    assert Category.objects.get(id=beverages.id).name_en == "Employee Edited Beverages"
    assert f"{count_category_seeds()} created" in first_output.getvalue()
    assert "0 created" in second_output.getvalue()


@pytest.mark.django_db
def test_seed_categories_creates_the_expected_nested_path_for_one_tenant() -> None:
    target_store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    other_store = create_organization_with_defaults(
        organization_name_ar="متجر آخر",
        organization_name_en="Other Store",
        organization_slug="other-store",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )

    call_command("seed_categories")

    liquids = Category.objects.select_related("parent__parent__parent").get(
        organization=target_store.organization,
        slug="dishwashing-liquids",
    )
    assert liquids.parent is not None
    assert liquids.parent.slug == "dishwashing"
    assert liquids.parent.parent is not None
    assert liquids.parent.parent.slug == "kitchen-cleaning"
    assert liquids.parent.parent.parent is not None
    assert liquids.parent.parent.parent.slug == "household-cleaning"
    assert not Category.objects.filter(organization=other_store.organization).exists()


@pytest.mark.django_db
def test_seed_brands_is_idempotent_and_preserves_existing_values() -> None:
    store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    first_output = StringIO()
    second_output = StringIO()

    call_command("seed_brands", stdout=first_output)
    noura = Brand.objects.get(organization=store.organization, slug="noura")
    noura.name_en = "Employee Edited Noura"
    noura.save(update_fields=("name_en", "updated_at"))
    call_command("seed_brands", stdout=second_output)

    assert Brand.objects.filter(organization=store.organization).count() == len(BRAND_SEEDS)
    assert Brand.objects.get(id=noura.id).name_en == "Employee Edited Noura"
    assert f"{len(BRAND_SEEDS)} created" in first_output.getvalue()
    assert "0 created" in second_output.getvalue()


@pytest.mark.django_db
def test_seed_brands_targets_only_the_selected_tenant() -> None:
    target_store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    other_store = create_organization_with_defaults(
        organization_name_ar="متجر آخر",
        organization_name_en="Other Store",
        organization_slug="other-store",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )

    call_command("seed_brands", organization_slug="royal-market")

    assert Brand.objects.filter(organization=target_store.organization).count() == len(BRAND_SEEDS)
    assert not Brand.objects.filter(organization=other_store.organization).exists()


@pytest.mark.django_db
def test_seed_products_is_idempotent_and_preserves_employee_changes() -> None:
    store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    first_output = StringIO()
    second_output = StringIO()

    call_command("seed_products", stdout=first_output)
    pepsi = Product.objects.get(organization=store.organization, slug="pepsi-cola")
    pepsi.name_en = "Employee Edited Pepsi"
    pepsi.save(update_fields=("name_en", "updated_at"))
    scent = ProductOption.objects.get(
        organization=store.organization,
        product__slug="noura-dishwashing-liquid",
        code="scent",
    )
    scent.name_en = "Employee Edited Scent"
    scent.save(update_fields=("name_en", "updated_at"))
    variant_count = ProductVariant.objects.filter(organization=store.organization).count()
    call_command("seed_products", stdout=second_output)

    assert Product.objects.filter(organization=store.organization).count() == len(PRODUCT_SEEDS)
    assert ProductVariant.objects.filter(organization=store.organization).count() == variant_count
    assert Product.objects.get(id=pepsi.id).name_en == "Employee Edited Pepsi"
    assert ProductOption.objects.get(id=scent.id).name_en == "Employee Edited Scent"
    assert (
        ProductOption.objects.filter(
            organization=store.organization,
            product__slug="noura-dishwashing-liquid",
        ).count()
        == 2
    )
    assert (
        ProductVariantOptionValue.objects.filter(
            organization=store.organization,
            variant__product__slug="noura-dishwashing-liquid",
        ).count()
        == 4
    )
    assert f"{len(PRODUCT_SEEDS)} created" in first_output.getvalue()
    assert "2 options created" in first_output.getvalue()
    assert "0 created" in second_output.getvalue()
    assert "1 option sets already existed" in second_output.getvalue()


@pytest.mark.django_db
def test_seed_products_targets_only_selected_tenant_and_creates_weight_item() -> None:
    target_store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    other_store = create_organization_with_defaults(
        organization_name_ar="متجر آخر",
        organization_name_en="Other Store",
        organization_slug="other-store",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )

    call_command("seed_products", organization_slug="royal-market")

    apples = ProductVariant.objects.get(
        organization=target_store.organization,
        product__slug="red-apples",
    )
    assert apples.sale_type == ProductVariant.SaleType.WEIGHT
    assert apples.unit == ProductVariant.Unit.KILOGRAM
    assert not Product.objects.filter(organization=other_store.organization).exists()


@pytest.mark.django_db
def test_seed_product_images_is_idempotent() -> None:
    store = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    first_output = StringIO()
    second_output = StringIO()

    call_command("seed_product_images", stdout=first_output)
    image_count = ProductImage.objects.filter(organization=store.organization).count()
    call_command("seed_product_images", stdout=second_output)

    assert image_count == len(PRODUCT_SEEDS)
    assert ProductImage.objects.filter(organization=store.organization).count() == image_count
    assert f"{len(PRODUCT_SEEDS)} created" in first_output.getvalue()
    assert "0 created" in second_output.getvalue()
