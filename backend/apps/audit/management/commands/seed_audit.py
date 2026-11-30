from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.audit.models import AuditLog
from apps.audit.services import AuditContext, record_audit_event
from apps.organizations.models import Organization

SEED_ACTION = "system.audit.demo_created"
SEED_RESOURCE_TYPE = "system.audit_demo"
SEED_RESOURCE_ID = "royalmarket-audit-demo"


class Command(BaseCommand):
    help = "Create one idempotent system event for demonstrating the audit log UI."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(slug=organization_slug, is_active=True).first()
        if organization is None:
            raise CommandError(
                f"Active organization '{organization_slug}' does not exist. "
                "Run bootstrap_store first."
            )

        existing = AuditLog.objects.filter(
            organization=organization,
            action=SEED_ACTION,
            resource_type=SEED_RESOURCE_TYPE,
            resource_id=SEED_RESOURCE_ID,
        ).first()
        if existing is not None:
            self.stdout.write(self.style.WARNING(f"Audit demo event already exists: {existing.id}"))
            return

        event = record_audit_event(
            organization=organization,
            action=SEED_ACTION,
            resource_type=SEED_RESOURCE_TYPE,
            resource_id=SEED_RESOURCE_ID,
            new_values={"status": "ready"},
            metadata={
                "description_ar": "سجل تجريبي للتحقق من واجهة سجل النشاط",
                "description_en": "Demo event for verifying the audit log UI",
            },
            context=AuditContext(source=AuditLog.Source.SYSTEM),
        )
        self.stdout.write(self.style.SUCCESS(f"Audit demo event created: {event.id}"))
