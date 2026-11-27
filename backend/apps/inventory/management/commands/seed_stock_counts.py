from argparse import ArgumentParser
from decimal import Decimal
from io import StringIO
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.inventory.models import InventoryBalance, StockCountSession, StockMovement
from apps.inventory.stock_count_services import (
    StockCountLineInput,
    complete_stock_count_session,
    create_stock_count_session,
    update_stock_count_lines,
)
from apps.organizations.models import Organization, Warehouse


class Command(BaseCommand):
    help = "Create safe, idempotent demo stock count sessions."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        slug = str(options["organization_slug"]).strip().lower()
        try:
            organization = Organization.objects.get(slug=slug)
        except Organization.DoesNotExist as exc:
            raise CommandError(f"Organization '{slug}' does not exist.") from exc

        call_command("seed_inventory", organization_slug=slug, stdout=StringIO())
        warehouse = (
            Warehouse.objects.filter(organization=organization, is_active=True)
            .order_by("-is_default", "id")
            .first()
        )
        if warehouse is None:
            raise CommandError(f"Organization '{slug}' has no active warehouse.")
        balances = list(
            InventoryBalance.objects.filter(
                organization=organization,
                warehouse=warehouse,
            )
            .select_related("variant")
            .order_by("variant__product__sort_order", "variant__sort_order", "id")
        )
        if not balances:
            raise CommandError(f"Organization '{slug}' has no inventory balances.")

        created_sessions = 0
        completed_sessions = 0
        completed_code = "COUNT-DEMO-COMPLETED"
        has_other_draft = StockCountSession.objects.filter(
            organization=organization,
            warehouse=warehouse,
            status=StockCountSession.Status.DRAFT,
        ).exclude(code="COUNT-DEMO-DRAFT")
        if (
            not StockCountSession.objects.filter(
                organization=organization,
                code=completed_code,
            ).exists()
            and not has_other_draft.exists()
        ):
            selected = balances[: min(3, len(balances))]
            session = create_stock_count_session(
                organization=organization,
                warehouse=warehouse,
                title="Demo completed stock count",
                scope=StockCountSession.Scope.SELECTED,
                variant_ids=[balance.variant_id for balance in selected],
                notes="Generated demo count with one documented variance.",
                code=completed_code,
            )
            lines = list(session.lines.order_by("sort_order", "id"))
            updates = [
                StockCountLineInput(
                    line_id=line.id,
                    counted_quantity=(
                        line.expected_on_hand + Decimal("1.000")
                        if index == 0
                        else line.expected_on_hand
                    ),
                    reason="Demo shelf surplus" if index == 0 else "",
                )
                for index, line in enumerate(lines)
            ]
            update_stock_count_lines(session, lines=updates, performed_by=None)
            complete_stock_count_session(session, performed_by=None)
            created_sessions += 1
            completed_sessions += 1

        draft_code = "COUNT-DEMO-DRAFT"
        if (
            not StockCountSession.objects.filter(
                organization=organization,
                code=draft_code,
            ).exists()
            and not StockCountSession.objects.filter(
                organization=organization,
                warehouse=warehouse,
                status=StockCountSession.Status.DRAFT,
            ).exists()
        ):
            selected = balances[-min(3, len(balances)) :]
            draft = create_stock_count_session(
                organization=organization,
                warehouse=warehouse,
                title="Demo open stock count",
                scope=StockCountSession.Scope.SELECTED,
                variant_ids=[balance.variant_id for balance in selected],
                notes="Continue entering the remaining physical quantities.",
                code=draft_code,
            )
            first_line = draft.lines.order_by("sort_order", "id").first()
            if first_line is not None:
                update_stock_count_lines(
                    draft,
                    lines=[
                        StockCountLineInput(
                            line_id=first_line.id,
                            counted_quantity=first_line.expected_on_hand,
                        )
                    ],
                    performed_by=None,
                )
            created_sessions += 1

        movement_count = StockMovement.objects.filter(
            organization=organization,
            movement_type=StockMovement.Type.COUNT_ADJUSTMENT,
            reference_type="inventory.stock_count_session",
        ).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Stock count seed complete for '{slug}': {created_sessions} sessions created, "
                f"{completed_sessions} sessions completed, {movement_count} count movements total."
            )
        )
