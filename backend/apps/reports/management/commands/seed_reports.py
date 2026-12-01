from argparse import ArgumentParser
from io import StringIO
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.delivery.models import DeliveryAssignment
from apps.delivery.services import complete_delivery, start_delivery
from apps.organizations.models import Organization


class Command(BaseCommand):
    help = "Create idempotent operational data for testing the reports dashboard."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=organization_slug).first()
        if organization is None:
            raise CommandError(
                f"Organization '{organization_slug}' does not exist. Run bootstrap_store first."
            )

        prerequisite_output = StringIO()
        call_command(
            "seed_procurement",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        call_command(
            "seed_delivery",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )

        assignment = (
            DeliveryAssignment.objects.select_related("driver", "order")
            .filter(
                organization=organization,
                status__in=(
                    DeliveryAssignment.Status.ASSIGNED,
                    DeliveryAssignment.Status.OUT_FOR_DELIVERY,
                ),
            )
            .order_by("assigned_at", "id")
            .first()
        )
        completed = 0
        if assignment is not None:
            if assignment.status == DeliveryAssignment.Status.ASSIGNED:
                assignment = start_delivery(
                    assignment,
                    performed_by=assignment.driver,
                )
            complete_delivery(
                assignment,
                collected_amount_syp=assignment.amount_due_syp,
                collection_note="",
                performed_by=assignment.driver,
            )
            completed = 1

        delivered_count = DeliveryAssignment.objects.filter(
            organization=organization,
            status=DeliveryAssignment.Status.DELIVERED,
        ).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Report seed complete for '{organization_slug}': "
                f"{completed} deliveries completed, "
                f"{delivered_count} delivered orders available."
            )
        )
