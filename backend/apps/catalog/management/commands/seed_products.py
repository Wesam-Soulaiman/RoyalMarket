from argparse import ArgumentParser
from decimal import Decimal
from io import StringIO
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.catalog.models import Brand, Category, Product
from apps.catalog.seed_data import PRODUCT_SEEDS, ProductVariantSeed
from apps.catalog.services import VariantInput, create_product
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

        self.stdout.write(
            self.style.SUCCESS(
                f"Product seed complete for '{organization_slug}': "
                f"{created_count} created, {existing_count} already existed."
            )
        )
