from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.organizations.models import Organization
from apps.organizations.services import create_organization_with_defaults


class Command(BaseCommand):
    help = "Create the initial organization, branch, and warehouse if they do not exist."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-name-ar", default="رويال ماركت")
        parser.add_argument("--organization-name-en", default="Royal Market")
        parser.add_argument("--organization-slug", default="royal-market")
        parser.add_argument("--branch-name-ar", default="الفرع الرئيسي")
        parser.add_argument("--branch-name-en", default="Main Branch")
        parser.add_argument("--branch-code", default="MAIN")
        parser.add_argument("--warehouse-name-ar", default="المستودع الرئيسي")
        parser.add_argument("--warehouse-name-en", default="Main Warehouse")
        parser.add_argument("--warehouse-code", default="MAIN-WH")

    def handle(self, *args: Any, **options: Any) -> None:
        slug = str(options["organization_slug"]).strip().lower()
        existing = Organization.objects.filter(slug=slug).first()

        if existing is not None:
            default_branch = existing.branches.filter(is_default=True).first()
            default_warehouse = (
                default_branch.warehouses.filter(is_default=True).first()
                if default_branch is not None
                else None
            )
            if default_branch is None or default_warehouse is None:
                raise CommandError(
                    "The organization exists without a complete default branch and warehouse."
                )

            self.stdout.write(
                self.style.WARNING(
                    f"Store already exists: {existing.id} / "
                    f"{default_branch.id} / {default_warehouse.id}"
                )
            )
            return

        setup = create_organization_with_defaults(
            organization_name_ar=str(options["organization_name_ar"]),
            organization_name_en=str(options["organization_name_en"]),
            organization_slug=slug,
            branch_name_ar=str(options["branch_name_ar"]),
            branch_name_en=str(options["branch_name_en"]),
            branch_code=str(options["branch_code"]),
            warehouse_name_ar=str(options["warehouse_name_ar"]),
            warehouse_name_en=str(options["warehouse_name_en"]),
            warehouse_code=str(options["warehouse_code"]),
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Store created: {setup.organization.id} / {setup.branch.id} / {setup.warehouse.id}"
            )
        )
