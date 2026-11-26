from argparse import ArgumentParser
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.catalog.models import Brand
from apps.catalog.seed_data import BRAND_SEEDS
from apps.catalog.services import create_brand
from apps.organizations.models import Organization


class Command(BaseCommand):
    help = "Create initial product brands without overwriting existing brands."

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

        created_count = 0
        existing_count = 0

        for spec in BRAND_SEEDS:
            brand = Brand.objects.filter(organization=organization, slug=spec.slug).first()
            if brand is not None:
                existing_count += 1
                continue

            try:
                create_brand(
                    organization=organization,
                    name_ar=spec.name_ar,
                    name_en=spec.name_en,
                    slug=spec.slug,
                    sort_order=spec.sort_order,
                )
            except ValidationError as error:
                raise CommandError(
                    f"Could not seed brand '{spec.slug}': {error.message_dict}"
                ) from error
            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Brand seed complete for '{organization_slug}': "
                f"{created_count} created, {existing_count} already existed."
            )
        )
