from argparse import ArgumentParser
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.inventory.services import ensure_variant_balances, set_opening_balance
from apps.organizations.models import Organization, Warehouse


class Command(BaseCommand):
    help = "Create safe demo inventory balances without overwriting operational stock."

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
            "seed_products",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        if not Warehouse.objects.filter(organization=organization, is_active=True).exists():
            raise CommandError(f"Organization '{organization_slug}' has no active warehouse.")

        initialized = 0
        preserved = 0
        today = timezone.localdate()
        variants = ProductVariant.objects.filter(
            organization=organization,
            is_active=True,
        ).order_by("product__sort_order", "product_id", "sort_order", "id")

        for index, variant in enumerate(variants):
            for balance in ensure_variant_balances(variant):
                if balance.movements.exists() or balance.on_hand != 0 or balance.reserved != 0:
                    preserved += 1
                    continue

                balance.low_stock_threshold = Decimal(str(4 + (index % 3))).quantize(
                    Decimal("0.001")
                )
                balance.nearest_expiry_date = today + timedelta(days=20 + (index * 11))
                balance.full_clean()
                balance.save(
                    update_fields=("low_stock_threshold", "nearest_expiry_date", "updated_at")
                )
                set_opening_balance(
                    balance,
                    quantity=Decimal(str(12 + (index * 3))),
                    reason="Demo opening balance",
                )
                initialized += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Inventory seed complete for '{organization_slug}': "
                f"{initialized} initialized, {preserved} preserved."
            )
        )
