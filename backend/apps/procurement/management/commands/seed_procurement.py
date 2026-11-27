from argparse import ArgumentParser
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.organizations.models import Organization, Warehouse
from apps.procurement.models import PurchaseInvoice, Supplier
from apps.procurement.services import (
    PurchaseLineInput,
    create_purchase_invoice,
    create_supplier,
    receive_purchase_invoice,
)


class Command(BaseCommand):
    help = "Create demo suppliers and purchase invoices without overwriting operational data."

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
            "seed_inventory",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        warehouse = Warehouse.objects.filter(
            organization=organization,
            is_default=True,
            is_active=True,
        ).first()
        if warehouse is None:
            raise CommandError(f"Organization '{organization_slug}' has no default warehouse.")
        variants = list(
            ProductVariant.objects.filter(
                organization=organization,
                is_active=True,
                product__is_active=True,
            )
            .select_related("product")
            .order_by("product__sort_order", "product_id", "sort_order", "id")[:3]
        )
        if len(variants) < 2:
            raise CommandError("At least two active product variants are required.")

        supplier_specs = (
            {
                "name_ar": "شركة الشام للتوزيع",
                "name_en": "Levant Distribution",
                "contact_name": "قسم المبيعات",
                "phone_number": "+963944000101",
                "whatsapp_number": "+963944000101",
                "address_ar": "دمشق، سوريا",
                "address_en": "Damascus, Syria",
            },
            {
                "name_ar": "مؤسسة الخير للمواد الغذائية",
                "name_en": "Al Khair Food Supplies",
                "contact_name": "إدارة الطلبات",
                "phone_number": "+963944000102",
                "whatsapp_number": "+963944000102",
                "address_ar": "ريف دمشق، سوريا",
                "address_en": "Rif Dimashq, Syria",
            },
        )
        suppliers: list[Supplier] = []
        created_suppliers = 0
        for spec in supplier_specs:
            supplier = Supplier.objects.filter(
                organization=organization,
                name_en=spec["name_en"],
            ).first()
            if supplier is None:
                supplier = create_supplier(
                    organization=organization,
                    name_ar=spec["name_ar"],
                    name_en=spec["name_en"],
                    contact_name=spec["contact_name"],
                    phone_number=spec["phone_number"],
                    whatsapp_number=spec["whatsapp_number"],
                    address_ar=spec["address_ar"],
                    address_en=spec["address_en"],
                )
                created_suppliers += 1
            suppliers.append(supplier)

        created_invoices = 0
        received_invoices = 0
        received_number = "RM-SEED-RECEIVED-001"
        received_invoice = PurchaseInvoice.objects.filter(
            organization=organization,
            supplier=suppliers[0],
            supplier_invoice_number=received_number,
        ).first()
        if received_invoice is None:
            received_invoice = create_purchase_invoice(
                organization=organization,
                supplier=suppliers[0],
                warehouse=warehouse,
                supplier_invoice_number=received_number,
                invoice_date=timezone.localdate() - timedelta(days=3),
                lines=(
                    PurchaseLineInput(
                        variant_id=variants[0].id,
                        quantity=Decimal("4.000"),
                        unit_cost_usd=variants[0].purchase_cost_usd + Decimal("0.1500"),
                        nearest_expiry_date=timezone.localdate() + timedelta(days=90),
                    ),
                ),
                paid_usd=Decimal("2.0000"),
                notes="Demo received purchase invoice",
            )
            created_invoices += 1
        if received_invoice.status == PurchaseInvoice.Status.DRAFT:
            receive_purchase_invoice(
                received_invoice,
                idempotency_key=uuid5(
                    NAMESPACE_URL,
                    f"royalmarket:{organization.id}:{received_number}",
                ),
                performed_by=None,
            )
            received_invoices += 1

        draft_number = "RM-SEED-DRAFT-001"
        if not PurchaseInvoice.objects.filter(
            organization=organization,
            supplier=suppliers[1],
            supplier_invoice_number=draft_number,
        ).exists():
            create_purchase_invoice(
                organization=organization,
                supplier=suppliers[1],
                warehouse=warehouse,
                supplier_invoice_number=draft_number,
                invoice_date=timezone.localdate(),
                lines=(
                    PurchaseLineInput(
                        variant_id=variants[1].id,
                        quantity=Decimal("8.000"),
                        unit_cost_usd=variants[1].purchase_cost_usd,
                        nearest_expiry_date=timezone.localdate() + timedelta(days=120),
                        sort_order=0,
                    ),
                    PurchaseLineInput(
                        variant_id=variants[2].id if len(variants) > 2 else variants[0].id,
                        quantity=Decimal("6.000"),
                        unit_cost_usd=(
                            variants[2].purchase_cost_usd
                            if len(variants) > 2
                            else variants[0].purchase_cost_usd
                        ),
                        nearest_expiry_date=timezone.localdate() + timedelta(days=150),
                        sort_order=1,
                    ),
                ),
                discount_usd=Decimal("1.0000"),
                notes="Demo draft purchase invoice",
            )
            created_invoices += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Procurement seed complete for '{organization_slug}': "
                f"{created_suppliers} suppliers created, {created_invoices} invoices created, "
                f"{received_invoices} invoices received."
            )
        )
