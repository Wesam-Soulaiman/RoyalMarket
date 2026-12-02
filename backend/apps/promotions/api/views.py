from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Count, Q, QuerySet, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import (
    OrganizationAPIView,
    audit_context_from_request,
    raise_api_validation_error,
)
from apps.common.pagination import StandardPageNumberPagination
from apps.orders.models import Order
from apps.promotions.api.serializers import (
    CouponSerializer,
    CouponWriteSerializer,
    MarketingBannerSerializer,
    MarketingBannerWriteSerializer,
    PromotionSerializer,
    PromotionSummarySerializer,
    PromotionWriteSerializer,
)
from apps.promotions.banner_services import delete_marketing_banner, save_marketing_banner
from apps.promotions.models import (
    Coupon,
    CouponRedemption,
    MarketingBanner,
    OrderDiscount,
    Promotion,
)
from apps.promotions.services import promotion_usage_counts, save_coupon, save_promotion


def _page(
    request: Request,
    view: OrganizationAPIView,
    queryset: QuerySet[Any],
    serializer_class: type[Any],
) -> Response:
    paginator = StandardPageNumberPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    return paginator.get_paginated_response(serializer_class(page, many=True).data)


def _promotions(organization_id: UUID) -> QuerySet[Promotion]:
    return (
        Promotion.objects.filter(organization_id=organization_id)
        .prefetch_related("targets")
        .annotate(usage_count=Count("order_discounts", distinct=True))
    )


def _coupons(organization_id: UUID) -> QuerySet[Coupon]:
    return (
        Coupon.objects.filter(organization_id=organization_id)
        .prefetch_related("targets")
        .annotate(
            redemption_count=Count(
                "redemptions",
                filter=Q(redemptions__is_active=True),
                distinct=True,
            )
        )
    )


def _banners(organization_id: UUID) -> QuerySet[MarketingBanner]:
    return MarketingBanner.objects.filter(organization_id=organization_id).select_related(
        "target_category",
        "target_product",
    )


def _promotion_values(data: dict[str, Any], current: Promotion | None = None) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "description_ar": "",
        "description_en": "",
        "buy_quantity": None,
        "get_quantity": None,
        "minimum_order_syp": None,
        "maximum_discount_syp": None,
        "priority": 100,
        "is_combinable_with_coupon": False,
        "is_active": True,
    }
    fields = (
        "name_ar",
        "name_en",
        "description_ar",
        "description_en",
        "discount_type",
        "scope",
        "value",
        "buy_quantity",
        "get_quantity",
        "minimum_order_syp",
        "maximum_discount_syp",
        "starts_at",
        "ends_at",
        "priority",
        "is_combinable_with_coupon",
        "is_active",
    )
    return {
        field: data.get(
            field, getattr(current, field) if current is not None else defaults.get(field)
        )
        for field in fields
    }


def _coupon_values(data: dict[str, Any], current: Coupon | None = None) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "description_ar": "",
        "description_en": "",
        "minimum_order_syp": None,
        "maximum_discount_syp": None,
        "usage_limit_total": None,
        "usage_limit_per_customer": 1,
        "is_combinable_with_promotions": False,
        "is_active": True,
    }
    fields = (
        "code",
        "name_ar",
        "name_en",
        "description_ar",
        "description_en",
        "discount_type",
        "scope",
        "value",
        "minimum_order_syp",
        "maximum_discount_syp",
        "usage_limit_total",
        "usage_limit_per_customer",
        "starts_at",
        "ends_at",
        "is_combinable_with_promotions",
        "is_active",
    )
    return {
        field: data.get(
            field, getattr(current, field) if current is not None else defaults.get(field)
        )
        for field in fields
    }


def _banner_values(
    data: dict[str, Any],
    current: MarketingBanner | None = None,
) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "description_ar": "",
        "description_en": "",
        "button_label_ar": "",
        "button_label_en": "",
        "alt_text_ar": "",
        "alt_text_en": "",
        "target_type": MarketingBanner.TargetType.NONE,
        "target_category_id": None,
        "target_product_id": None,
        "external_url": "",
        "background_color": "#E7F7F4",
        "text_color": "#1E3535",
        "sort_order": 100,
        "is_active": True,
    }
    current_values: dict[str, Any] = {}
    if current is not None:
        current_values = {
            "target_category_id": current.target_category_id,
            "target_product_id": current.target_product_id,
        }
    fields = (
        "title_ar",
        "title_en",
        "description_ar",
        "description_en",
        "button_label_ar",
        "button_label_en",
        "alt_text_ar",
        "alt_text_en",
        "target_type",
        "target_category_id",
        "target_product_id",
        "external_url",
        "background_color",
        "text_color",
        "starts_at",
        "ends_at",
        "sort_order",
        "is_active",
    )
    return {
        field: data.get(
            field,
            current_values.get(
                field,
                getattr(current, field) if current is not None else defaults.get(field),
            ),
        )
        for field in fields
    }


def _banner_request_data(request: Request) -> Any:
    data = request.data.copy()
    for field_name in ("target_category_id", "target_product_id"):
        if data.get(field_name) == "":
            data[field_name] = None
    return data


class PromotionListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "promotions.manage", "POST": "promotions.manage"}

    @extend_schema(responses={status.HTTP_200_OK: PromotionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        queryset = _promotions(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(name_ar__icontains=search) | Q(name_en__icontains=search))
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            queryset = queryset.filter(is_active=active == "true")
        return _page(request, self, queryset, PromotionSerializer)

    @extend_schema(
        request=PromotionWriteSerializer,
        responses={status.HTTP_201_CREATED: PromotionSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = PromotionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        try:
            promotion = save_promotion(
                organization=self.organization,
                performed_by=self.employee_profile,
                target_ids=cast(list[UUID], data.get("target_ids", [])),
                audit_context=audit_context_from_request(request),
                **_promotion_values(data),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            PromotionSerializer(_promotions(self.organization.id).get(id=promotion.id)).data,
            status=status.HTTP_201_CREATED,
        )


class PromotionDetailView(OrganizationAPIView):
    required_permissions = {"GET": "promotions.manage", "PATCH": "promotions.manage"}

    def _object(self, promotion_id: UUID) -> Promotion:
        return get_object_or_404(_promotions(self.organization.id), id=promotion_id)

    @extend_schema(responses={status.HTTP_200_OK: PromotionSerializer})
    def get(self, request: Request, organization_id: UUID, promotion_id: UUID) -> Response:
        del request, organization_id
        return Response(PromotionSerializer(self._object(promotion_id)).data)

    @extend_schema(
        request=PromotionWriteSerializer,
        responses={status.HTTP_200_OK: PromotionSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, promotion_id: UUID) -> Response:
        del organization_id
        current = self._object(promotion_id)
        serializer = PromotionWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        current_targets = [
            target.category_id or target.product_id or target.variant_id
            for target in current.targets.all()
        ]
        try:
            promotion = save_promotion(
                organization=self.organization,
                promotion=current,
                performed_by=self.employee_profile,
                target_ids=cast(list[UUID], data.get("target_ids", current_targets)),
                audit_context=audit_context_from_request(request),
                **_promotion_values(data, current),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            PromotionSerializer(_promotions(self.organization.id).get(id=promotion.id)).data
        )


class CouponListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "promotions.manage", "POST": "promotions.manage"}

    @extend_schema(responses={status.HTTP_200_OK: CouponSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        queryset = _coupons(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(code__icontains=search)
                | Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
            )
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            queryset = queryset.filter(is_active=active == "true")
        return _page(request, self, queryset, CouponSerializer)

    @extend_schema(
        request=CouponWriteSerializer,
        responses={status.HTTP_201_CREATED: CouponSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = CouponWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        try:
            coupon = save_coupon(
                organization=self.organization,
                performed_by=self.employee_profile,
                target_ids=cast(list[UUID], data.get("target_ids", [])),
                audit_context=audit_context_from_request(request),
                **_coupon_values(data),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            CouponSerializer(_coupons(self.organization.id).get(id=coupon.id)).data,
            status=status.HTTP_201_CREATED,
        )


class CouponDetailView(OrganizationAPIView):
    required_permissions = {"GET": "promotions.manage", "PATCH": "promotions.manage"}

    def _object(self, coupon_id: UUID) -> Coupon:
        return get_object_or_404(_coupons(self.organization.id), id=coupon_id)

    @extend_schema(responses={status.HTTP_200_OK: CouponSerializer})
    def get(self, request: Request, organization_id: UUID, coupon_id: UUID) -> Response:
        del request, organization_id
        return Response(CouponSerializer(self._object(coupon_id)).data)

    @extend_schema(
        request=CouponWriteSerializer,
        responses={status.HTTP_200_OK: CouponSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, coupon_id: UUID) -> Response:
        del organization_id
        current = self._object(coupon_id)
        serializer = CouponWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        current_targets = [
            target.category_id or target.product_id or target.variant_id
            for target in current.targets.all()
        ]
        try:
            coupon = save_coupon(
                organization=self.organization,
                coupon=current,
                performed_by=self.employee_profile,
                target_ids=cast(list[UUID], data.get("target_ids", current_targets)),
                audit_context=audit_context_from_request(request),
                **_coupon_values(data, current),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(CouponSerializer(_coupons(self.organization.id).get(id=coupon.id)).data)


class PromotionSummaryView(OrganizationAPIView):
    required_permissions = {"GET": "promotions.manage"}

    @extend_schema(responses={status.HTTP_200_OK: PromotionSummarySerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        now = timezone.now()
        usage = promotion_usage_counts(self.organization)
        total_discount = (
            OrderDiscount.objects.filter(organization_id=organization_id)
            .exclude(order__status__in=(Order.Status.REJECTED, Order.Status.CANCELLED))
            .aggregate(
                value=Coalesce(
                    Sum(Coalesce("final_amount_syp", "amount_syp")),
                    Decimal("0.00"),
                )
            )["value"]
        )
        data = {
            "active_promotions": Promotion.objects.filter(
                organization_id=organization_id,
                is_active=True,
                starts_at__lte=now,
                ends_at__gt=now,
            ).count(),
            "active_coupons": Coupon.objects.filter(
                organization_id=organization_id,
                is_active=True,
                starts_at__lte=now,
                ends_at__gt=now,
            ).count(),
            **usage,
            "coupon_uses": CouponRedemption.objects.filter(
                organization_id=organization_id,
                is_active=True,
            ).count(),
            "total_discount_syp": total_discount,
        }
        return Response(PromotionSummarySerializer(data).data)


class MarketingBannerListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "promotions.manage", "POST": "promotions.manage"}
    parser_classes = (MultiPartParser, FormParser)

    @extend_schema(responses={status.HTTP_200_OK: MarketingBannerSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        queryset = _banners(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(title_ar__icontains=search) | Q(title_en__icontains=search)
            )
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            queryset = queryset.filter(is_active=active == "true")
        return _page(request, self, queryset, MarketingBannerSerializer)

    @extend_schema(
        request=MarketingBannerWriteSerializer,
        responses={status.HTTP_201_CREATED: MarketingBannerSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = MarketingBannerWriteSerializer(data=_banner_request_data(request))
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        try:
            banner = save_marketing_banner(
                organization=self.organization,
                performed_by=self.employee_profile,
                image=cast(UploadedFile | None, data.get("image")),
                audit_context=audit_context_from_request(request),
                **_banner_values(data),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            MarketingBannerSerializer(_banners(self.organization.id).get(id=banner.id)).data,
            status=status.HTTP_201_CREATED,
        )


class MarketingBannerDetailView(OrganizationAPIView):
    required_permissions = {
        "GET": "promotions.manage",
        "PATCH": "promotions.manage",
        "DELETE": "promotions.manage",
    }
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    def _object(self, banner_id: UUID) -> MarketingBanner:
        return get_object_or_404(_banners(self.organization.id), id=banner_id)

    @extend_schema(responses={status.HTTP_200_OK: MarketingBannerSerializer})
    def get(self, request: Request, organization_id: UUID, banner_id: UUID) -> Response:
        del request, organization_id
        return Response(MarketingBannerSerializer(self._object(banner_id)).data)

    @extend_schema(
        request=MarketingBannerWriteSerializer,
        responses={status.HTTP_200_OK: MarketingBannerSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        banner_id: UUID,
    ) -> Response:
        del organization_id
        current = self._object(banner_id)
        serializer = MarketingBannerWriteSerializer(
            data=_banner_request_data(request),
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        try:
            banner = save_marketing_banner(
                organization=self.organization,
                performed_by=self.employee_profile,
                banner=current,
                image=cast(UploadedFile | None, data.get("image")),
                audit_context=audit_context_from_request(request),
                **_banner_values(data, current),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            MarketingBannerSerializer(_banners(self.organization.id).get(id=banner.id)).data
        )

    @extend_schema(responses={status.HTTP_204_NO_CONTENT: None})
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        banner_id: UUID,
    ) -> Response:
        del organization_id
        try:
            delete_marketing_banner(
                self._object(banner_id),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)
