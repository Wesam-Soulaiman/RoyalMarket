from argparse import ArgumentParser
from decimal import Decimal
from io import StringIO
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.accounts.models import EmployeeProfile
from apps.orders.models import Order, OrderReturn, OrderReturnLine
from apps.orders.services import OrderReturnLineInput, create_order_return
from apps.organizations.models import Organization

DEMO_NOTE = "RoyalMarket demo return seed"


class Command(BaseCommand):
    help = "Create one safe, idempotent demo return and cash refund."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=organization_slug).first()
        if organization is None:
            raise CommandError(f"Organization '{organization_slug}' does not exist.")
        existing = OrderReturn.objects.filter(
            organization=organization,
            notes=DEMO_NOTE,
        ).first()
        if existing is not None:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Return seed complete for '{organization_slug}': 0 created; "
                    f"{existing.return_number} already exists."
                )
            )
            return
        prerequisite_output = StringIO()
        call_command(
            "seed_reports",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        employee = (
            EmployeeProfile.objects.filter(
                organization=organization,
                is_active=True,
                user__is_active=True,
            )
            .order_by("employee_code", "id")
            .first()
        )
        if employee is None:
            raise CommandError("An active employee is required to process the demo return.")
        order = (
            Order.objects.filter(
                organization=organization,
                status=Order.Status.DELIVERED,
                invoice__isnull=False,
            )
            .exclude(returns__notes=DEMO_NOTE)
            .select_related("invoice")
            .prefetch_related("invoice__lines", "invoice__lines__return_lines")
            .order_by("created_at", "id")
            .first()
        )
        if order is None or not hasattr(order, "invoice"):
            raise CommandError("No delivered invoiced order is available for a demo return.")
        invoice_line = next(
            (
                line
                for line in order.invoice.lines.all()
                if sum(
                    (item.quantity for item in line.return_lines.all()),
                    Decimal("0.000"),
                )
                < line.quantity
            ),
            None,
        )
        if invoice_line is None:
            raise CommandError("The selected delivered order has no returnable invoice line.")
        returned_quantity = sum(
            (item.quantity for item in invoice_line.return_lines.all()),
            Decimal("0.000"),
        )
        return_record = create_order_return(
            order,
            lines=(
                OrderReturnLineInput(
                    invoice_line_id=invoice_line.id,
                    quantity=invoice_line.quantity - returned_quantity,
                    condition=OrderReturnLine.Condition.SALEABLE,
                ),
            ),
            reason="Demo customer return",
            notes=DEMO_NOTE,
            refund_delivery_fee=False,
            performed_by=employee,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Return seed complete for '{organization_slug}': 1 created; "
                f"{return_record.return_number}, refund {return_record.total_refund_syp} SYP."
            )
        )
