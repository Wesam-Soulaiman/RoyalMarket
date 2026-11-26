from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.cache import (
    get_cached_category_tree,
    invalidate_category_tree_cache,
    set_cached_category_tree,
)
from apps.catalog.models import (
    Brand,
    Category,
    Product,
    ProductOption,
    ProductOptionValue,
    ProductVariant,
    ProductVariantOptionValue,
)
from apps.organizations.models import Organization


def _category_values(category: Category) -> dict[str, object]:
    return {
        "parent_id": category.parent_id,
        "name_ar": category.name_ar,
        "name_en": category.name_en,
        "slug": category.slug,
        "description_ar": category.description_ar,
        "description_en": category.description_en,
        "sort_order": category.sort_order,
        "is_active": category.is_active,
    }


def _brand_values(brand: Brand) -> dict[str, object]:
    return {
        "name_ar": brand.name_ar,
        "name_en": brand.name_en,
        "slug": brand.slug,
        "description_ar": brand.description_ar,
        "description_en": brand.description_en,
        "sort_order": brand.sort_order,
        "is_active": brand.is_active,
    }


def _product_values(product: Product) -> dict[str, object]:
    return {
        "category_id": str(product.category_id),
        "brand_id": str(product.brand_id) if product.brand_id else None,
        "name_ar": product.name_ar,
        "name_en": product.name_en,
        "slug": product.slug,
        "description_ar": product.description_ar,
        "description_en": product.description_en,
        "sort_order": product.sort_order,
        "is_active": product.is_active,
    }


def _variant_values(variant: ProductVariant) -> dict[str, object]:
    return {
        "product_id": str(variant.product_id),
        "name_ar": variant.name_ar,
        "name_en": variant.name_en,
        "sku": variant.sku,
        "barcode": variant.barcode,
        "unit": variant.unit,
        "unit_value": str(variant.unit_value),
        "sale_type": variant.sale_type,
        "sale_price": str(variant.sale_price),
        "sale_currency": variant.sale_currency,
        "offer_price": str(variant.offer_price) if variant.offer_price is not None else None,
        "purchase_cost_usd": str(variant.purchase_cost_usd),
        "sort_order": variant.sort_order,
        "is_default": variant.is_default,
        "is_active": variant.is_active,
        "option_selections": sorted(
            f"{link.option.code}:{link.value.code}"
            for link in variant.option_value_links.select_related("option", "value")
        ),
    }


@dataclass(frozen=True, slots=True)
class OptionValueInput:
    code: str
    name_ar: str
    name_en: str
    color_hex: str
    sort_order: int
    is_active: bool
    id: UUID | None = None


@dataclass(frozen=True, slots=True)
class ProductOptionInput:
    code: str
    name_ar: str
    name_en: str
    is_required: bool
    sort_order: int
    is_active: bool
    values: tuple[OptionValueInput, ...]
    id: UUID | None = None


@dataclass(frozen=True, slots=True)
class OptionSelectionInput:
    option_code: str
    value_code: str


@dataclass(frozen=True, slots=True)
class VariantInput:
    name_ar: str
    name_en: str
    sku: str
    barcode: str
    unit: str
    unit_value: Decimal
    sale_type: str
    sale_price: Decimal
    sale_currency: str
    offer_price: Decimal | None
    purchase_cost_usd: Decimal
    sort_order: int
    is_default: bool
    is_active: bool
    id: UUID | None = None
    option_selections: tuple[OptionSelectionInput, ...] | None = None


def _validate_parent(organization: Organization, parent: Category | None) -> None:
    if parent is None:
        return
    if parent.organization_id != organization.id:
        raise ValidationError(
            {"parent_id": "The parent category must belong to the same organization."}
        )
    if not parent.is_active:
        raise ValidationError({"parent_id": "The parent category must be active."})


@transaction.atomic
def create_category(
    *,
    organization: Organization,
    parent: Category | None,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Category:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    _validate_parent(locked_organization, parent)
    category = Category(
        organization=locked_organization,
        parent=parent,
        name_ar=name_ar,
        name_en=name_en,
        slug=slug,
        description_ar=description_ar,
        description_en=description_en,
        sort_order=sort_order,
    )
    category.full_clean()
    category.save()
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="catalog.category.created",
        resource_type="catalog.category",
        resource_id=category.id,
        new_values=_category_values(category),
        context=audit_context,
    )
    invalidate_category_tree_cache(locked_organization.id)
    return category


@transaction.atomic
def update_category(
    category: Category,
    *,
    parent: Category | None,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Category:
    locked_organization = Organization.objects.select_for_update().get(pk=category.organization_id)
    locked_category = Category.objects.select_for_update().get(
        pk=category.pk,
        organization=locked_organization,
    )
    _validate_parent(locked_organization, parent)
    old_values = _category_values(locked_category)
    locked_category.parent = parent
    locked_category.name_ar = name_ar
    locked_category.name_en = name_en
    locked_category.slug = slug
    locked_category.description_ar = description_ar
    locked_category.description_en = description_en
    locked_category.sort_order = sort_order
    locked_category.full_clean()
    locked_category.save(
        update_fields=(
            "parent",
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "sort_order",
            "updated_at",
        )
    )
    new_values = _category_values(locked_category)
    if old_values != new_values:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="catalog.category.updated",
            resource_type="catalog.category",
            resource_id=locked_category.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
        invalidate_category_tree_cache(locked_organization.id)
    return locked_category


def _category_subtree_ids(
    root_id: UUID,
    relationships: Iterable[tuple[UUID, UUID | None]],
) -> set[UUID]:
    children: dict[UUID, list[UUID]] = defaultdict(list)
    for category_id, parent_id in relationships:
        if parent_id is not None:
            children[parent_id].append(category_id)

    result: set[UUID] = set()
    queue = deque([root_id])
    while queue:
        category_id = queue.popleft()
        if category_id in result:
            continue
        result.add(category_id)
        queue.extend(children.get(category_id, ()))
    return result


@transaction.atomic
def set_category_active(
    category: Category,
    *,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Category:
    locked_organization = Organization.objects.select_for_update().get(pk=category.organization_id)
    locked_category = Category.objects.select_for_update().get(
        pk=category.pk,
        organization=locked_organization,
    )
    if locked_category.is_active == is_active:
        return locked_category

    if is_active:
        if locked_category.parent is not None and not locked_category.parent.is_active:
            raise ValidationError(
                {"is_active": "Activate the parent category before this category."}
            )
        affected_count = 1
        locked_category.is_active = True
        locked_category.save(update_fields=("is_active", "updated_at"))
    else:
        relationships = Category.objects.filter(organization=locked_organization).values_list(
            "id", "parent_id"
        )
        subtree_ids = _category_subtree_ids(locked_category.id, relationships)
        affected_count = Category.objects.filter(
            organization=locked_organization,
            id__in=subtree_ids,
            is_active=True,
        ).update(is_active=False, updated_at=timezone.now())
        locked_category.is_active = False

    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=("catalog.category.activated" if is_active else "catalog.category.deactivated"),
        resource_type="catalog.category",
        resource_id=locked_category.id,
        old_values={"is_active": not is_active},
        new_values={"is_active": is_active},
        metadata={"affected_category_count": affected_count},
        context=audit_context,
    )
    invalidate_category_tree_cache(locked_organization.id)
    return locked_category


def get_category_tree(
    organization: Organization,
    *,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    cached = get_cached_category_tree(
        organization.id,
        include_inactive=include_inactive,
    )
    if cached is not None:
        return cached

    categories = Category.objects.filter(organization=organization)
    if not include_inactive:
        categories = categories.filter(is_active=True)
    categories = categories.order_by("sort_order", "name_ar", "id")

    nodes: dict[UUID, dict[str, Any]] = {}
    parent_ids: dict[UUID, UUID | None] = {}
    for category in categories:
        nodes[category.id] = {
            "id": str(category.id),
            "parent_id": str(category.parent_id) if category.parent_id else None,
            "name_ar": category.name_ar,
            "name_en": category.name_en,
            "slug": category.slug,
            "description_ar": category.description_ar,
            "description_en": category.description_en,
            "sort_order": category.sort_order,
            "is_active": category.is_active,
            "children": [],
        }
        parent_ids[category.id] = category.parent_id

    roots: list[dict[str, Any]] = []
    for category_id, node in nodes.items():
        parent_id = parent_ids[category_id]
        if parent_id is None:
            roots.append(node)
        elif parent_id in nodes:
            nodes[parent_id]["children"].append(node)

    set_cached_category_tree(
        organization.id,
        roots,
        include_inactive=include_inactive,
    )
    return roots


@transaction.atomic
def create_brand(
    *,
    organization: Organization,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Brand:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    brand = Brand(
        organization=locked_organization,
        name_ar=name_ar,
        name_en=name_en,
        slug=slug,
        description_ar=description_ar,
        description_en=description_en,
        sort_order=sort_order,
    )
    brand.full_clean()
    brand.save()
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="catalog.brand.created",
        resource_type="catalog.brand",
        resource_id=brand.id,
        new_values=_brand_values(brand),
        context=audit_context,
    )
    return brand


@transaction.atomic
def update_brand(
    brand: Brand,
    *,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Brand:
    locked_organization = Organization.objects.select_for_update().get(pk=brand.organization_id)
    locked_brand = Brand.objects.select_for_update().get(
        pk=brand.pk,
        organization=locked_organization,
    )
    old_values = _brand_values(locked_brand)
    locked_brand.name_ar = name_ar
    locked_brand.name_en = name_en
    locked_brand.slug = slug
    locked_brand.description_ar = description_ar
    locked_brand.description_en = description_en
    locked_brand.sort_order = sort_order
    locked_brand.full_clean()
    locked_brand.save(
        update_fields=(
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "sort_order",
            "updated_at",
        )
    )
    new_values = _brand_values(locked_brand)
    if old_values != new_values:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="catalog.brand.updated",
            resource_type="catalog.brand",
            resource_id=locked_brand.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked_brand


@transaction.atomic
def set_brand_active(
    brand: Brand,
    *,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Brand:
    locked_organization = Organization.objects.select_for_update().get(pk=brand.organization_id)
    locked_brand = Brand.objects.select_for_update().get(
        pk=brand.pk,
        organization=locked_organization,
    )
    if locked_brand.is_active == is_active:
        return locked_brand
    old_is_active = locked_brand.is_active
    locked_brand.is_active = is_active
    locked_brand.save(update_fields=("is_active", "updated_at"))
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=("catalog.brand.activated" if is_active else "catalog.brand.deactivated"),
        resource_type="catalog.brand",
        resource_id=locked_brand.id,
        old_values={"is_active": old_is_active},
        new_values={"is_active": is_active},
        context=audit_context,
    )
    return locked_brand


def _validate_product_relations(
    organization: Organization,
    category: Category,
    brand: Brand | None,
    *,
    require_active: bool,
) -> None:
    errors: dict[str, str] = {}
    if category.organization_id != organization.id:
        errors["category_id"] = "The category must belong to the same organization."
    elif require_active and not category.is_active:
        errors["category_id"] = "The category must be active."
    if brand is not None:
        if brand.organization_id != organization.id:
            errors["brand_id"] = "The brand must belong to the same organization."
        elif require_active and not brand.is_active:
            errors["brand_id"] = "The brand must be active."
    if errors:
        raise ValidationError(errors)


def _option_values(option: ProductOption) -> dict[str, object]:
    return {
        "product_id": str(option.product_id),
        "code": option.code,
        "name_ar": option.name_ar,
        "name_en": option.name_en,
        "is_required": option.is_required,
        "sort_order": option.sort_order,
        "is_active": option.is_active,
    }


def _option_value_values(value: ProductOptionValue) -> dict[str, object]:
    return {
        "option_id": str(value.option_id),
        "code": value.code,
        "name_ar": value.name_ar,
        "name_en": value.name_en,
        "color_hex": value.color_hex,
        "sort_order": value.sort_order,
        "is_active": value.is_active,
    }


def _validate_unique_input_ids(ids: list[UUID], field: str) -> None:
    if len(ids) != len(set(ids)):
        raise ValidationError({field: "The same identifier cannot be submitted twice."})


def _sync_product_options(
    *,
    product: Product,
    options: Iterable[ProductOptionInput],
    performed_by: EmployeeProfile | None,
    audit_context: AuditContext | None,
) -> None:
    inputs = list(options)
    existing_options = {
        option.id: option
        for option in ProductOption.objects.select_for_update().filter(product=product)
    }
    supplied_ids = [item.id for item in inputs if item.id is not None]
    _validate_unique_input_ids(supplied_ids, "options")
    if any(option_id not in existing_options for option_id in supplied_ids):
        raise ValidationError({"options": "An option does not belong to this product."})

    for item in inputs:
        option = (
            ProductOption(organization=product.organization, product=product)
            if item.id is None
            else existing_options[item.id]
        )
        previous_option = _option_values(option) if option.id else None
        option.code = item.code
        option.name_ar = item.name_ar
        option.name_en = item.name_en
        option.is_required = item.is_required
        option.sort_order = item.sort_order
        option.is_active = item.is_active
        option.full_clean()
        option.save()

        existing_values = {
            value.id: value
            for value in ProductOptionValue.objects.select_for_update().filter(option=option)
        }
        value_ids = [value.id for value in item.values if value.id is not None]
        _validate_unique_input_ids(value_ids, "options")
        if any(value_id not in existing_values for value_id in value_ids):
            raise ValidationError({"options": "An option value does not belong to this option."})

        for value_input in item.values:
            value = (
                ProductOptionValue(organization=product.organization, option=option)
                if value_input.id is None
                else existing_values[value_input.id]
            )
            previous_value = _option_value_values(value) if value.id else None
            value.code = value_input.code
            value.name_ar = value_input.name_ar
            value.name_en = value_input.name_en
            value.color_hex = value_input.color_hex
            value.sort_order = value_input.sort_order
            value.is_active = value_input.is_active
            value.full_clean()
            value.save()
            current_value = _option_value_values(value)
            if previous_value != current_value:
                record_audit_event(
                    organization=product.organization,
                    actor=performed_by,
                    action=(
                        "catalog.option_value.created"
                        if previous_value is None
                        else "catalog.option_value.updated"
                    ),
                    resource_type="catalog.product_option_value",
                    resource_id=value.id,
                    old_values=previous_value,
                    new_values=current_value,
                    context=audit_context,
                )

        if (
            option.is_active
            and option.is_required
            and not option.values.filter(is_active=True).exists()
        ):
            raise ValidationError(
                {"options": f"Required option '{option.code}' needs at least one active value."}
            )
        current_option = _option_values(option)
        if previous_option != current_option:
            record_audit_event(
                organization=product.organization,
                actor=performed_by,
                action=(
                    "catalog.option.created"
                    if previous_option is None
                    else "catalog.option.updated"
                ),
                resource_type="catalog.product_option",
                resource_id=option.id,
                old_values=previous_option,
                new_values=current_option,
                context=audit_context,
            )


def _set_variant_option_selections(
    *,
    product: Product,
    variant: ProductVariant,
    selections: tuple[OptionSelectionInput, ...] | None,
) -> None:
    if selections is None:
        return

    normalized = [
        (selection.option_code.strip().lower(), selection.value_code.strip().lower())
        for selection in selections
    ]
    option_codes = [option_code for option_code, _value_code in normalized]
    if len(option_codes) != len(set(option_codes)):
        raise ValidationError(
            {"option_selections": "A variant can select only one value for each option."}
        )

    options = {
        option.code: option
        for option in ProductOption.objects.filter(product=product).prefetch_related("values")
    }
    links: list[ProductVariantOptionValue] = []
    for option_code, value_code in normalized:
        option = options.get(option_code)
        if option is None:
            raise ValidationError({"option_selections": f"Unknown product option '{option_code}'."})
        value = next(
            (candidate for candidate in option.values.all() if candidate.code == value_code), None
        )
        if value is None:
            raise ValidationError(
                {"option_selections": (f"Unknown value '{value_code}' for option '{option_code}'.")}
            )
        if variant.is_active and (not option.is_active or not value.is_active):
            raise ValidationError(
                {"option_selections": "An active variant cannot use a hidden option or value."}
            )
        link = ProductVariantOptionValue(
            organization=product.organization,
            variant=variant,
            option=option,
            value=value,
        )
        links.append(link)

    required_codes = {
        option.code for option in options.values() if option.is_active and option.is_required
    }
    if variant.is_active and not required_codes.issubset(set(option_codes)):
        missing = ", ".join(sorted(required_codes - set(option_codes)))
        raise ValidationError(
            {"option_selections": f"Select a value for required options: {missing}."}
        )

    ProductVariantOptionValue.objects.filter(variant=variant).delete()
    for link in links:
        link.full_clean()
    ProductVariantOptionValue.objects.bulk_create(links)


def _validate_active_variant_options(product: Product) -> None:
    required_options = list(
        ProductOption.objects.filter(product=product, is_active=True, is_required=True)
    )
    for variant in ProductVariant.objects.filter(product=product, is_active=True):
        hidden_value_codes = list(
            ProductVariantOptionValue.objects.filter(
                variant=variant,
                option__is_active=True,
                value__is_active=False,
            ).values_list("value__code", flat=True)
        )
        if hidden_value_codes:
            raise ValidationError(
                {
                    "variants": (
                        f"Variant '{variant.name_en}' uses hidden option values: "
                        f"{', '.join(hidden_value_codes)}."
                    )
                }
            )
        selected_option_ids = set(
            ProductVariantOptionValue.objects.filter(
                variant=variant,
                option__is_active=True,
                value__is_active=True,
            ).values_list("option_id", flat=True)
        )
        missing_codes = [
            option.code for option in required_options if option.id not in selected_option_ids
        ]
        if missing_codes:
            raise ValidationError(
                {
                    "variants": (
                        f"Variant '{variant.name_en}' is missing required options: "
                        f"{', '.join(missing_codes)}."
                    )
                }
            )


def _sync_product_variants(
    *,
    product: Product,
    variants: Iterable[VariantInput],
    performed_by: EmployeeProfile | None,
    audit_context: AuditContext | None,
) -> None:
    inputs = list(variants)
    if not inputs:
        raise ValidationError({"variants": "A product must have at least one variant."})

    requested_defaults = [item for item in inputs if item.is_default]
    if len(requested_defaults) > 1:
        raise ValidationError({"variants": "Only one variant can be the default."})
    if requested_defaults and not requested_defaults[0].is_active:
        raise ValidationError({"variants": "The default variant must be active."})

    existing_variants = {
        variant.id: variant
        for variant in ProductVariant.objects.select_for_update().filter(product=product)
    }
    original_default_id = next(
        (variant_id for variant_id, variant in existing_variants.items() if variant.is_default),
        None,
    )
    supplied_ids = [item.id for item in inputs if item.id is not None]
    if len(supplied_ids) != len(set(supplied_ids)):
        raise ValidationError({"variants": "The same variant cannot be submitted twice."})
    unknown_ids = [variant_id for variant_id in supplied_ids if variant_id not in existing_variants]
    if unknown_ids:
        raise ValidationError({"variants": "A variant does not belong to this product."})

    old_values = {
        variant_id: _variant_values(variant)
        for variant_id, variant in existing_variants.items()
        if variant_id in supplied_ids
    }
    processed: list[ProductVariant] = []
    requested_default_id: UUID | None = None

    for item in inputs:
        if item.id is None:
            variant = ProductVariant(organization=product.organization, product=product)
        else:
            variant = existing_variants[item.id]

        variant.name_ar = item.name_ar
        variant.name_en = item.name_en
        variant.sku = item.sku
        variant.barcode = item.barcode
        variant.unit = item.unit
        variant.unit_value = item.unit_value
        variant.sale_type = item.sale_type
        variant.sale_price = item.sale_price
        variant.sale_currency = item.sale_currency
        variant.offer_price = item.offer_price
        variant.purchase_cost_usd = item.purchase_cost_usd
        variant.sort_order = item.sort_order
        variant.is_active = item.is_active
        variant.is_default = False
        variant.full_clean()
        variant.save()
        from apps.inventory.services import ensure_variant_balances

        ensure_variant_balances(variant)
        _set_variant_option_selections(
            product=product,
            variant=variant,
            selections=item.option_selections,
        )
        processed.append(variant)
        if item.is_default:
            requested_default_id = variant.id

    active_variants = list(
        ProductVariant.objects.select_for_update()
        .filter(product=product, is_active=True)
        .order_by("sort_order", "id")
    )
    if not active_variants:
        raise ValidationError({"variants": "A product must keep at least one active variant."})

    active_ids = {variant.id for variant in active_variants}
    current_default_id = original_default_id if original_default_id in active_ids else None
    first_submitted_active_id = next(
        (variant.id for variant in processed if variant.id in active_ids),
        None,
    )
    default_id = (
        requested_default_id
        or current_default_id
        or first_submitted_active_id
        or active_variants[0].id
    )
    ProductVariant.objects.filter(product=product, is_default=True).exclude(id=default_id).update(
        is_default=False,
        updated_at=timezone.now(),
    )
    ProductVariant.objects.filter(product=product, id=default_id).update(
        is_default=True,
        updated_at=timezone.now(),
    )

    for variant in processed:
        variant.refresh_from_db()
        previous = old_values.get(variant.id)
        current = _variant_values(variant)
        action = "catalog.variant.created" if previous is None else "catalog.variant.updated"
        if previous != current:
            record_audit_event(
                organization=product.organization,
                actor=performed_by,
                action=action,
                resource_type="catalog.product_variant",
                resource_id=variant.id,
                old_values=previous,
                new_values=current,
                context=audit_context,
            )
    _validate_active_variant_options(product)


@transaction.atomic
def create_product(
    *,
    organization: Organization,
    category: Category,
    brand: Brand | None,
    name_ar: str,
    name_en: str,
    slug: str,
    variants: Iterable[VariantInput],
    options: Iterable[ProductOptionInput] = (),
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Product:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    _validate_product_relations(locked_organization, category, brand, require_active=True)
    product = Product(
        organization=locked_organization,
        category=category,
        brand=brand,
        name_ar=name_ar,
        name_en=name_en,
        slug=slug,
        description_ar=description_ar,
        description_en=description_en,
        sort_order=sort_order,
    )
    product.full_clean()
    product.save()
    _sync_product_options(
        product=product,
        options=options,
        performed_by=performed_by,
        audit_context=audit_context,
    )
    _sync_product_variants(
        product=product,
        variants=variants,
        performed_by=performed_by,
        audit_context=audit_context,
    )
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="catalog.product.created",
        resource_type="catalog.product",
        resource_id=product.id,
        new_values=_product_values(product),
        metadata={"variant_count": product.variants.count()},
        context=audit_context,
    )
    return product


@transaction.atomic
def update_product(
    product: Product,
    *,
    category: Category,
    brand: Brand | None,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str,
    description_en: str,
    sort_order: int,
    variants: Iterable[VariantInput] | None = None,
    options: Iterable[ProductOptionInput] | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Product:
    locked_organization = Organization.objects.select_for_update().get(pk=product.organization_id)
    locked_product = Product.objects.select_for_update().get(
        pk=product.pk,
        organization=locked_organization,
    )
    _validate_product_relations(locked_organization, category, brand, require_active=False)
    old_values = _product_values(locked_product)
    locked_product.category = category
    locked_product.brand = brand
    locked_product.name_ar = name_ar
    locked_product.name_en = name_en
    locked_product.slug = slug
    locked_product.description_ar = description_ar
    locked_product.description_en = description_en
    locked_product.sort_order = sort_order
    locked_product.full_clean()
    locked_product.save(
        update_fields=(
            "category",
            "brand",
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "sort_order",
            "updated_at",
        )
    )
    if options is not None:
        _sync_product_options(
            product=locked_product,
            options=options,
            performed_by=performed_by,
            audit_context=audit_context,
        )
    if variants is not None:
        _sync_product_variants(
            product=locked_product,
            variants=variants,
            performed_by=performed_by,
            audit_context=audit_context,
        )
    elif options is not None:
        _validate_active_variant_options(locked_product)

    new_values = _product_values(locked_product)
    if old_values != new_values:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="catalog.product.updated",
            resource_type="catalog.product",
            resource_id=locked_product.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked_product


@transaction.atomic
def set_product_active(
    product: Product,
    *,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Product:
    locked_organization = Organization.objects.select_for_update().get(pk=product.organization_id)
    locked_product = (
        Product.objects.select_for_update(of=("self",))
        .select_related("category", "brand")
        .get(pk=product.pk, organization=locked_organization)
    )
    if locked_product.is_active == is_active:
        return locked_product
    if is_active:
        _validate_product_relations(
            locked_organization,
            locked_product.category,
            locked_product.brand,
            require_active=True,
        )
        if not locked_product.variants.filter(is_active=True).exists():
            raise ValidationError({"is_active": "Activate at least one product variant first."})
        _validate_active_variant_options(locked_product)

    old_is_active = locked_product.is_active
    locked_product.is_active = is_active
    locked_product.save(update_fields=("is_active", "updated_at"))
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=("catalog.product.activated" if is_active else "catalog.product.deactivated"),
        resource_type="catalog.product",
        resource_id=locked_product.id,
        old_values={"is_active": old_is_active},
        new_values={"is_active": is_active},
        context=audit_context,
    )
    return locked_product
