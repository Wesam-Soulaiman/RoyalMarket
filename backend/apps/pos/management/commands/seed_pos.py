from argparse import ArgumentParser
from io import StringIO
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.access_control.models import Role
from apps.access_control.services import create_role, set_role_permissions
from apps.organizations.models import Branch, Organization, Warehouse
from apps.pos.models import POSRegister

POS_PERMISSION_CODES = (
    "pos.open_shift",
    "pos.close_shift",
    "pos.sell",
    "pos.return",
)


class Command(BaseCommand):
    help = "Create an idempotent default POS register and cashier role."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=slug, is_active=True).first()
        if organization is None:
            raise CommandError(f"Active organization '{slug}' was not found.")
        branch = (
            Branch.objects.filter(organization=organization, is_active=True)
            .order_by("-is_default", "id")
            .first()
        )
        if branch is None:
            raise CommandError("The organization needs an active branch.")
        warehouse = (
            Warehouse.objects.filter(
                organization=organization,
                branch=branch,
                is_active=True,
            )
            .order_by("-is_default", "id")
            .first()
        )
        if warehouse is None:
            raise CommandError("The branch needs an active warehouse.")
        call_command("seed_permissions", stdout=StringIO())

        register, register_created = POSRegister.objects.get_or_create(
            organization=organization,
            code="POS-01",
            defaults={
                "branch": branch,
                "warehouse": warehouse,
                "name_ar": "الكاشير الرئيسي",
                "name_en": "Main register",
            },
        )
        if register_created:
            register.full_clean()
            register.save()

        role = Role.objects.filter(organization=organization, name_en="Cashier").first()
        role_created = role is None
        if role is None:
            role = create_role(
                organization=organization,
                name_ar="موظف كاشير",
                name_en="Cashier",
                description_ar="بيع داخل المتجر وإدارة وردية الصندوق",
                description_en="In-store sales and cash shift operations",
                permission_codes=POS_PERMISSION_CODES,
            )
        else:
            existing_codes = set(
                role.role_permissions.filter(permission__is_active=True).values_list(
                    "permission__code",
                    flat=True,
                )
            )
            set_role_permissions(role, existing_codes | set(POS_PERMISSION_CODES))

        self.stdout.write(
            self.style.SUCCESS(
                f"POS seed ready for '{slug}': {int(register_created)} registers created, "
                f"{int(role_created)} roles created."
            )
        )
