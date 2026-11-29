from argparse import ArgumentParser
from io import StringIO
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CustomerProfile
from apps.notifications.models import PushDevice, PushNotification
from apps.orders.models import Order
from apps.organizations.models import Organization


class Command(BaseCommand):
    help = "Create safe, inactive demo push-notification records."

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
            "seed_orders",
            organization_slug=organization_slug,
            stdout=prerequisite_output,
        )
        customer = (
            CustomerProfile.objects.filter(organization=organization, is_active=True)
            .select_related("user")
            .order_by("id")
            .first()
        )
        if customer is None:
            raise CommandError("The notification seed requires a demo customer and order.")
        order = (
            Order.objects.filter(organization=organization, customer=customer)
            .order_by("id")
            .first()
        )
        if order is None:
            raise CommandError("The notification seed requires a demo customer and order.")

        device, device_created = PushDevice.objects.get_or_create(
            organization=organization,
            installation_id=f"seed-fid-{organization.slug}-web",
            defaults={
                "customer": customer,
                "platform": PushDevice.Platform.WEB,
                "language": PushDevice.Language.ARABIC,
                "user_agent": "RoyalMarket notification seeder",
                "is_active": False,
                "last_seen_at": timezone.now(),
                "disabled_at": timezone.now(),
            },
        )
        if device.customer_id != customer.id or device.is_active:
            device.customer = customer
            device.is_active = False
            device.disabled_at = device.disabled_at or timezone.now()
            device.full_clean()
            device.save(update_fields=("customer", "is_active", "disabled_at", "updated_at"))

        notification, notification_created = PushNotification.objects.get_or_create(
            organization=organization,
            event_key=f"seed:notification:{organization.slug}",
            defaults={
                "customer": customer,
                "order": order,
                "kind": PushNotification.Kind.ORDER_RECEIVED,
                "title_ar": "استلمنا طلبك التجريبي",
                "title_en": "Demo order received",
                "body_ar": f"هذا سجل تجريبي آمن للطلب {order.order_number}.",
                "body_en": f"This is a safe demo record for order {order.order_number}.",
                "path": f"/account/orders/{order.id}",
                "status": PushNotification.Status.DISABLED,
                "last_error": "Demo notification; no Firebase request was sent.",
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Notification seed complete: "
                f"devices_created={int(device_created)}, "
                f"notifications_created={int(notification_created)}, "
                f"device_id={device.id}, notification_id={notification.id}."
            )
        )
