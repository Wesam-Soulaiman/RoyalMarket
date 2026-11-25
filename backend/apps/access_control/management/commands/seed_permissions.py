from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.access_control.catalog import PERMISSION_CATALOG
from apps.access_control.models import Permission


class Command(BaseCommand):
    help = "Create or update the canonical RoyalMarket permission catalog."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        created_count = 0
        updated_count = 0

        for spec in PERMISSION_CATALOG:
            permission, created = Permission.objects.get_or_create(
                code=spec.code,
                defaults={
                    "name_ar": spec.name_ar,
                    "name_en": spec.name_en,
                },
            )
            permission.name_ar = spec.name_ar
            permission.name_en = spec.name_en
            permission.is_active = True
            permission.full_clean()
            permission.save()
            if created:
                created_count += 1
            else:
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Permission catalog synchronized: {created_count} created, "
                f"{updated_count} updated."
            )
        )
