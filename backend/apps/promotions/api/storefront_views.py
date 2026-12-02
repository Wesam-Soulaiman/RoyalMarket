from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access_control.api.base import raise_api_validation_error
from apps.accounts.models import CustomerProfile, User
from apps.orders.models import CustomerAddress, SalesExchangeRate
from apps.orders.services import OrderLineInput, prepare_order_lines
from apps.organizations.models import Organization, Warehouse
from apps.promotions.api.storefront_serializers import (
    StorefrontCheckoutQuoteSerializer,
    StorefrontMarketingBannerSerializer,
    StorefrontQuoteRequestSerializer,
)
from apps.promotions.cache import active_banner_ids
from apps.promotions.models import MarketingBanner
from apps.promotions.services import PricingLineInput, calculate_checkout_pricing


class StorefrontCheckoutQuoteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=StorefrontQuoteRequestSerializer,
        responses={status.HTTP_200_OK: StorefrontCheckoutQuoteSerializer},
    )
    def post(self, request: Request, organization_slug: str) -> Response:
        organization = get_object_or_404(
            Organization,
            slug=organization_slug.strip().lower(),
            is_active=True,
        )
        customer = get_object_or_404(
            CustomerProfile.objects.select_related("user"),
            organization=organization,
            user=cast(User, request.user),
            is_active=True,
            user__is_active=True,
        )
        address = get_object_or_404(
            CustomerAddress.objects.select_related("delivery_zone"),
            organization=organization,
            customer=customer,
            is_active=True,
            delivery_zone__is_active=True,
        )
        warehouse = get_object_or_404(
            Warehouse.objects.select_related("branch"),
            organization=organization,
            branch__is_default=True,
            branch__is_active=True,
            is_default=True,
            is_active=True,
        )
        serializer = StorefrontQuoteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        rate = (
            SalesExchangeRate.objects.filter(organization=organization, is_active=True)
            .order_by("-effective_at", "-created_at")
            .first()
        )
        exchange_rate = rate.usd_to_syp if rate is not None else Decimal("1.0000")
        raw_lines = [
            OrderLineInput(
                variant_id=cast(UUID, line["variant_id"]),
                quantity=cast(Decimal, line["quantity"]),
            )
            for line in data["lines"]
        ]
        try:
            prepared = prepare_order_lines(
                organization=organization,
                warehouse=warehouse,
                lines=raw_lines,
                exchange_rate=exchange_rate,
                lock_inventory=False,
            )
            if rate is None and any(line.original_currency == "USD" for line in prepared):
                raise DjangoValidationError(
                    {"exchange_rate": "Set an active USD to SYP exchange rate first."}
                )
            pricing = calculate_checkout_pricing(
                organization=organization,
                customer=customer,
                lines=(
                    PricingLineInput(
                        variant=line.variant,
                        quantity=line.quantity,
                        unit_price_syp=line.unit_price_syp,
                        gross_syp=line.line_total_syp,
                    )
                    for line in prepared
                ),
                coupon_code=cast(str, data.get("coupon_code", "")),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        zone = address.delivery_zone
        delivery_fee = zone.delivery_fee_syp
        if (
            zone.free_delivery_threshold_syp is not None
            and pricing.subtotal_syp >= zone.free_delivery_threshold_syp
        ):
            delivery_fee = Decimal("0.00")
        minimum_remaining = (
            max(Decimal("0.00"), zone.minimum_order_syp - pricing.subtotal_syp)
            if zone.minimum_order_syp is not None
            else Decimal("0.00")
        )
        payload = {
            "subtotal_syp": pricing.subtotal_syp,
            "discount_syp": pricing.discount_syp,
            "net_products_syp": pricing.net_products_syp,
            "delivery_fee_syp": delivery_fee,
            "total_syp": pricing.net_products_syp + delivery_fee,
            "minimum_order_syp": zone.minimum_order_syp,
            "minimum_remaining_syp": minimum_remaining,
            "coupon_code": pricing.coupon_code,
            "lines": [
                {
                    "variant_id": line.variant_id,
                    "quantity": line.quantity,
                    "unit_price_syp": line.unit_price_syp,
                    "gross_syp": line.gross_syp,
                    "discount_syp": line.discount_syp,
                    "net_syp": line.net_syp,
                }
                for line in pricing.lines
            ],
            "applications": [
                {
                    "source": application.source,
                    "source_id": application.source_id,
                    "name_ar": application.name_ar,
                    "name_en": application.name_en,
                    "code": application.code,
                    "discount_type": application.discount_type,
                    "amount_syp": application.amount_syp,
                }
                for application in pricing.applications
            ],
        }
        return Response(StorefrontCheckoutQuoteSerializer(payload).data)


class StorefrontMarketingBannerListView(APIView):
    authentication_classes: list[type[Any]] = []
    permission_classes = [AllowAny]

    @extend_schema(responses={status.HTTP_200_OK: StorefrontMarketingBannerSerializer(many=True)})
    def get(self, request: Request, organization_slug: str) -> Response:
        del request
        organization = get_object_or_404(
            Organization,
            slug=organization_slug.strip().lower(),
            is_active=True,
        )
        ids = active_banner_ids(organization.id)
        now = timezone.now()
        banners = (
            MarketingBanner.objects.filter(
                id__in=ids,
                organization=organization,
                is_active=True,
                status=MarketingBanner.Status.READY,
                starts_at__lte=now,
                ends_at__gt=now,
            )
            .select_related("target_category", "target_product")
            .order_by("sort_order", "-starts_at", "id")
        )
        return Response(StorefrontMarketingBannerSerializer(banners, many=True).data)
