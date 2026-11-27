from argparse import ArgumentParser
from decimal import Decimal
from io import StringIO
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import get_or_create_customer_profile
from apps.inventory.models import InventoryBalance
from apps.orders.models import CustomerAddress, DeliveryZone, Invoice, Order
from apps.orders.services import (
    OrderLineInput,
    OrderLineReviewInput,
    accept_order,
    create_delivery_zone,
    create_order,
    mark_order_ready,
    review_order_lines,
    set_active_exchange_rate,
    start_order_picking,
    upsert_customer_address,
)
from apps.organizations.models import Branch, Organization, Warehouse


class Command(BaseCommand):
    help = "Create safe demo customers, delivery settings, and orders."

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
        branch = (
            Branch.objects.filter(
                organization=organization,
                is_active=True,
            )
            .order_by("-is_default", "id")
            .first()
        )
        warehouse = (
            Warehouse.objects.filter(
                organization=organization,
                is_active=True,
            )
            .order_by("-is_default", "id")
            .first()
        )
        if branch is None or warehouse is None:
            raise CommandError(
                f"Organization '{organization_slug}' needs an active store location."
            )

        zone = DeliveryZone.objects.filter(
            organization=organization,
            name_en="Royal Market Town",
        ).first()
        zones_created = 0
        if zone is None:
            zone = create_delivery_zone(
                organization=organization,
                name_ar="داخل البلدة",
                name_en="Royal Market Town",
                delivery_fee_syp=Decimal("10000.00"),
                minimum_order_syp=Decimal("25000.00"),
                free_delivery_threshold_syp=Decimal("250000.00"),
            )
            zones_created = 1
        set_active_exchange_rate(
            organization=organization,
            usd_to_syp=Decimal("15000.0000"),
        )

        user, user_created = User.objects.get_or_create(
            phone_number="+963933000001",
            defaults={
                "full_name": "عميل تجريبي",
                "is_phone_verified": True,
                "is_active": True,
            },
        )
        if not user.is_phone_verified:
            user.is_phone_verified = True
            user.save(update_fields=("is_phone_verified",))
        customer, customer_created = get_or_create_customer_profile(
            user=user,
            organization=organization,
        )
        address_existed = CustomerAddress.objects.filter(customer=customer).exists()
        upsert_customer_address(
            customer=customer,
            delivery_zone=zone,
            latitude=Decimal("34.802075"),
            longitude=Decimal("38.996815"),
            description="الشارع الرئيسي، بناء رويال",
            floor_or_landmark="قرب ساحة البلدة",
        )

        balances = list(
            InventoryBalance.objects.select_related("variant", "variant__product")
            .filter(
                organization=organization,
                warehouse=warehouse,
                variant__is_active=True,
                variant__product__is_active=True,
                on_hand__gt=0,
            )
            .order_by("variant__product__sort_order", "variant__sort_order", "id")[:2]
        )
        if not balances:
            raise CommandError("No stocked product variants are available for the demo order.")
        demo_key = uuid5(NAMESPACE_URL, f"royalmarket:{organization.id}:demo-order-001")
        order_existed = Order.objects.filter(
            organization=organization,
            idempotency_key=demo_key,
        ).exists()
        create_order(
            organization=organization,
            branch=branch,
            warehouse=warehouse,
            customer=customer,
            lines=tuple(
                OrderLineInput(
                    variant_id=balance.variant_id,
                    quantity=Decimal("1.000"),
                )
                for balance in balances
            ),
            idempotency_key=demo_key,
            notes="طلب تجريبي جديد",
        )

        ready_key = uuid5(NAMESPACE_URL, f"royalmarket:{organization.id}:demo-order-ready-001")
        ready_order_existed = Order.objects.filter(
            organization=organization,
            idempotency_key=ready_key,
        ).exists()
        employee = (
            EmployeeProfile.objects.filter(
                organization=organization,
                is_active=True,
                user__is_active=True,
            )
            .order_by("employee_code", "id")
            .first()
        )
        if employee is not None:
            ready_order = create_order(
                organization=organization,
                branch=branch,
                warehouse=warehouse,
                customer=customer,
                lines=tuple(
                    OrderLineInput(
                        variant_id=balance.variant_id,
                        quantity=Decimal("1.000"),
                    )
                    for balance in balances
                ),
                idempotency_key=ready_key,
                notes="Demo ready order with invoice",
                performed_by=employee,
            )
            if ready_order.status == Order.Status.NEW:
                ready_order = accept_order(ready_order, performed_by=employee)
            if ready_order.status == Order.Status.ACCEPTED:
                ready_order = start_order_picking(ready_order, performed_by=employee)
            if ready_order.status == Order.Status.PICKING:
                review_order_lines(
                    ready_order,
                    lines=tuple(
                        OrderLineReviewInput(
                            line_id=line.id,
                            fulfilled_quantity=line.requested_quantity,
                        )
                        for line in ready_order.lines.all()
                    ),
                    performed_by=employee,
                )
                mark_order_ready(ready_order, performed_by=employee)

        self.stdout.write(
            self.style.SUCCESS(
                f"Order seed complete for '{organization_slug}': "
                f"{zones_created} zones created, "
                f"{int(user_created or customer_created)} customers created, "
                f"{int(not address_existed)} addresses created, "
                f"{int(not order_existed) + int(employee is not None and not ready_order_existed)} "
                f"orders created, "
                f"{Invoice.objects.filter(organization=organization).count()} invoices available."
            )
        )
