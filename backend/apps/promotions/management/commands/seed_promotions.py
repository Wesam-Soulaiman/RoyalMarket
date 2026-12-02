from argparse import ArgumentParser
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmployeeProfile
from apps.organizations.models import Organization
from apps.promotions.models import Coupon, DiscountScope, DiscountType, Promotion
from apps.promotions.services import save_coupon, save_promotion


class Command(BaseCommand):
    help = "Create safe demo promotions and coupons without overwriting employee changes."

    def add_arguments(self, parser: ArgumentParser | CommandParser) -> None:
        parser.add_argument("--organization-slug", default="royal-market")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        organization_slug = str(options["organization_slug"]).strip().lower()
        organization = Organization.objects.filter(
            slug=organization_slug,
            is_active=True,
        ).first()
        if organization is None:
            raise CommandError(f"Active organization not found: {organization_slug}")
        employee = (
            EmployeeProfile.objects.select_related("user")
            .filter(
                organization=organization,
                is_active=True,
                user__is_active=True,
            )
            .order_by("employee_code", "id")
            .first()
        )
        if employee is None:
            raise CommandError(
                "The organization needs an active employee before seeding marketing data."
            )

        now = timezone.now()
        promotion_created = 0
        if not Promotion.objects.filter(
            organization=organization,
            name_en="Royal Market welcome offer",
        ).exists():
            save_promotion(
                organization=organization,
                performed_by=employee,
                target_ids=(),
                name_ar="عرض رويال ماركت الترحيبي",
                name_en="Royal Market welcome offer",
                description_ar="خصم تلقائي تجريبي على كامل الطلب.",
                description_en="Demo automatic discount on the entire order.",
                discount_type=DiscountType.PERCENTAGE,
                scope=DiscountScope.ORDER,
                value=Decimal("5.00"),
                buy_quantity=None,
                get_quantity=None,
                minimum_order_syp=Decimal("50000.00"),
                maximum_discount_syp=Decimal("50000.00"),
                starts_at=now - timedelta(days=1),
                ends_at=now + timedelta(days=90),
                priority=100,
                is_combinable_with_coupon=False,
                is_active=True,
            )
            promotion_created = 1

        coupon_created = 0
        if not Coupon.objects.filter(
            organization=organization,
            code="ROYAL10",
        ).exists():
            save_coupon(
                organization=organization,
                performed_by=employee,
                target_ids=(),
                code="ROYAL10",
                name_ar="كوبون رويال 10",
                name_en="Royal 10 coupon",
                description_ar="كوبون تجريبي يمنح خصم 10% على الطلب.",
                description_en="Demo coupon for 10% off an order.",
                discount_type=DiscountType.PERCENTAGE,
                scope=DiscountScope.ORDER,
                value=Decimal("10.00"),
                minimum_order_syp=Decimal("50000.00"),
                maximum_discount_syp=Decimal("100000.00"),
                usage_limit_total=100,
                usage_limit_per_customer=1,
                starts_at=now - timedelta(days=1),
                ends_at=now + timedelta(days=90),
                is_combinable_with_promotions=False,
                is_active=True,
            )
            coupon_created = 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Promotion seed complete for '{organization_slug}': "
                f"{promotion_created} promotions and {coupon_created} coupons created; "
                "existing records were preserved."
            )
        )
