from argparse import ArgumentParser
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.catalog.models import Category
from apps.catalog.seed_data import CATEGORY_SEEDS, CategorySeed
from apps.catalog.services import create_category
from apps.organizations.models import Organization


class Command(BaseCommand):
    help = "Create the initial nested category tree without overwriting existing categories."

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

        def seed_category(spec: CategorySeed, parent: Category | None) -> None:
            nonlocal created_count, existing_count
            category = (
                Category.objects.select_related("parent")
                .filter(organization=organization, slug=spec.slug)
                .first()
            )

            if category is None:
                try:
                    category = create_category(
                        organization=organization,
                        parent=parent,
                        name_ar=spec.name_ar,
                        name_en=spec.name_en,
                        slug=spec.slug,
                        sort_order=spec.sort_order,
                    )
                except ValidationError as error:
                    raise CommandError(
                        f"Could not seed category '{spec.slug}': {error.message_dict}"
                    ) from error
                created_count += 1
            else:
                existing_count += 1
                expected_parent_id = parent.id if parent is not None else None
                if category.parent_id != expected_parent_id:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Existing category '{spec.slug}' was left unchanged because "
                            "seeders never overwrite employee changes."
                        )
                    )

            for child in spec.children:
                seed_category(child, category)

        for root_category in CATEGORY_SEEDS:
            seed_category(root_category, None)

        self.stdout.write(
            self.style.SUCCESS(
                f"Category seed complete for '{organization_slug}': "
                f"{created_count} created, {existing_count} already existed."
            )
        )
