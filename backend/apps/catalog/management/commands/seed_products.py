from argparse import ArgumentParser
from decimal import Decimal
from io import StringIO
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.catalog.models import Brand, Category, Product
from apps.catalog.seed_data import (
    PRODUCT_OPTION_SET_SEEDS,
    PRODUCT_SEEDS,
    ProductOptionSetSeed,
    ProductVariantSeed,
)
from apps.catalog.services import (
    OptionSelectionInput,
    OptionValueInput,
    ProductOptionInput,
    VariantInput,
    create_product,
    update_product,
)
from apps.organizations.models import Organization


def _variant_input(spec: ProductVariantSeed) -> VariantInput:
    return VariantInput(
        name_ar=spec.name_ar,
        name_en=spec.name_en,
        sku=spec.sku,
        barcode=spec.barcode,
        unit=spec.unit,
        unit_value=Decimal(spec.unit_value),
        sale_type=spec.sale_type,
        sale_price=Decimal(spec.sale_price),
        sale_currency=spec.sale_currency,
        offer_price=Decimal(spec.offer_price) if spec.offer_price is not None else None,
        purchase_cost_usd=Decimal(spec.purchase_cost_usd),
        sort_order=spec.sort_order,
        is_default=spec.is_default,
        is_active=True,
    )


def _option_inputs(spec: ProductOptionSetSeed) -> tuple[ProductOptionInput, ...]:
    return tuple(
        ProductOptionInput(
            code=option.code,
            name_ar=option.name_ar,
            name_en=option.name_en,
            is_required=True,
            sort_order=option.sort_order,
            is_active=True,
            values=tuple(
                OptionValueInput(
                    code=value.code,
                    name_ar=value.name_ar,
                    name_en=value.name_en,
                    color_hex=value.color_hex,
                    sort_order=value.sort_order,
                    is_active=True,
                )
                for value in option.values
            ),
        )
        for option in spec.options
    )


class Command(BaseCommand):
    help = "Create demo products and variants without overwriting existing products."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=organization_slug).first()
        if organization is None:
            raise CommandError(
                f"Organization '{organization_slug}' does not exist. "
                "Run bootstrap_store first or pass --organization-slug."
            )

        prerequisite_output = StringIO()
        call_command(
            "seed_categories",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        call_command(
            "seed_brands",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )

        categories = {
            category.slug: category
            for category in Category.objects.filter(organization=organization)
        }
        brands = {brand.slug: brand for brand in Brand.objects.filter(organization=organization)}
        created_count = 0
        existing_count = 0
        created_option_count = 0
        existing_option_set_count = 0

        for spec in PRODUCT_SEEDS:
            if Product.objects.filter(organization=organization, slug=spec.slug).exists():
                existing_count += 1
                continue

            category = categories.get(spec.category_slug)
            if category is None:
                raise CommandError(
                    f"Category '{spec.category_slug}' required by '{spec.slug}' does not exist."
                )
            brand = brands.get(spec.brand_slug) if spec.brand_slug is not None else None
            if spec.brand_slug is not None and brand is None:
                raise CommandError(
                    f"Brand '{spec.brand_slug}' required by '{spec.slug}' does not exist."
                )

            try:
                create_product(
                    organization=organization,
                    category=category,
                    brand=brand,
                    name_ar=spec.name_ar,
                    name_en=spec.name_en,
                    slug=spec.slug,
                    description_ar=spec.description_ar,
                    description_en=spec.description_en,
                    sort_order=spec.sort_order,
                    variants=tuple(_variant_input(variant) for variant in spec.variants),
                )
            except ValidationError as error:
                raise CommandError(
                    f"Could not seed product '{spec.slug}': {error.message_dict}"
                ) from error
            created_count += 1

        for option_set in PRODUCT_OPTION_SET_SEEDS:
            product = (
                Product.objects.select_related("category", "brand")
                .prefetch_related("variants", "options")
                .filter(organization=organization, slug=option_set.product_slug)
                .first()
            )
            if product is None:
                self.stdout.write(
                    self.style.WARNING(
                        f"Product '{option_set.product_slug}' was not found; "
                        "its options were skipped."
                    )
                )
                continue
            if product.options.exists():
                existing_option_set_count += 1
                continue

            selections_by_sku: dict[str, list[OptionSelectionInput]] = {}
            for option in option_set.options:
                for sku, value_code in option.variant_assignments:
                    selections_by_sku.setdefault(sku, []).append(
                        OptionSelectionInput(option.code, value_code)
                    )

            variants = list(product.variants.all())
            incomplete_active_skus = [
                variant.sku
                for variant in variants
                if variant.is_active
                and len(selections_by_sku.get(variant.sku, ())) != len(option_set.options)
            ]
            if incomplete_active_skus:
                self.stdout.write(
                    self.style.WARNING(
                        f"Options for '{product.slug}' were left unchanged because active variants "
                        f"are not covered by seed assignments: {', '.join(incomplete_active_skus)}."
                    )
                )
                continue

            variant_inputs = tuple(
                VariantInput(
                    id=variant.id,
                    name_ar=variant.name_ar,
                    name_en=variant.name_en,
                    sku=variant.sku,
                    barcode=variant.barcode,
                    unit=variant.unit,
                    unit_value=variant.unit_value,
                    sale_type=variant.sale_type,
                    sale_price=variant.sale_price,
                    sale_currency=variant.sale_currency,
                    offer_price=variant.offer_price,
                    purchase_cost_usd=variant.purchase_cost_usd,
                    sort_order=variant.sort_order,
                    is_default=variant.is_default,
                    is_active=variant.is_active,
                    option_selections=tuple(selections_by_sku.get(variant.sku, ())),
                )
                for variant in variants
            )
            try:
                update_product(
                    product,
                    category=product.category,
                    brand=product.brand,
                    name_ar=product.name_ar,
                    name_en=product.name_en,
                    slug=product.slug,
                    description_ar=product.description_ar,
                    description_en=product.description_en,
                    sort_order=product.sort_order,
                    options=_option_inputs(option_set),
                    variants=variant_inputs,
                )
            except ValidationError as error:
                raise CommandError(
                    f"Could not seed options for '{product.slug}': {error.message_dict}"
                ) from error
            created_option_count += len(option_set.options)

        self.stdout.write(
            self.style.SUCCESS(
                f"Product seed complete for '{organization_slug}': "
                f"{created_count} created, {existing_count} already existed; "
                f"{created_option_count} options created, "
                f"{existing_option_set_count} option sets already existed."
            )
        )
