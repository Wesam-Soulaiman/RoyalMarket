from datetime import timedelta
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import (
    OrganizationAPIView,
    audit_context_from_request,
    raise_api_validation_error,
)
from apps.common.pagination import StandardPageNumberPagination
from apps.inventory.api.serializers import (
    InventoryAdjustmentSerializer,
    InventoryBalanceSerializer,
    InventorySettingsSerializer,
    InventorySummarySerializer,
    StockMovementSerializer,
)
from apps.inventory.models import InventoryBalance, StockMovement
from apps.inventory.services import adjust_on_hand, update_inventory_settings


def _available_expression() -> Any:
    return ExpressionWrapper(
        F("on_hand") - F("reserved"),
        output_field=DecimalField(max_digits=18, decimal_places=3),
    )


def _balance_queryset(organization_id: UUID) -> QuerySet[InventoryBalance]:
    return (
        InventoryBalance.objects.filter(organization_id=organization_id)
        .select_related(
            "warehouse",
            "variant",
            "variant__product",
            "variant__product__category",
        )
        .annotate(available_quantity=_available_expression())
    )


def _filtered_balances(
    queryset: QuerySet[InventoryBalance],
    request: Request,
) -> QuerySet[InventoryBalance]:
    search = request.query_params.get("search", "").strip()
    if search:
        queryset = queryset.filter(
            Q(variant__product__name_ar__icontains=search)
            | Q(variant__product__name_en__icontains=search)
            | Q(variant__name_ar__icontains=search)
            | Q(variant__name_en__icontains=search)
            | Q(variant__sku__icontains=search)
            | Q(variant__barcode__icontains=search)
        )

    warehouse_id = request.query_params.get("warehouse_id", "").strip()
    if warehouse_id:
        queryset = queryset.filter(warehouse_id=warehouse_id)
    category_id = request.query_params.get("category_id", "").strip()
    if category_id:
        queryset = queryset.filter(variant__product__category_id=category_id)

    stock_status = request.query_params.get("stock_status", "").strip()
    if stock_status == "out_of_stock":
        queryset = queryset.filter(**{"available_quantity__lte": 0})
    elif stock_status == "low_stock":
        queryset = queryset.filter(
            **{
                "available_quantity__gt": 0,
                "available_quantity__lte": F("low_stock_threshold"),
            }
        )
    elif stock_status == "in_stock":
        queryset = queryset.filter(**{"available_quantity__gt": 0})
    elif stock_status not in {"", "all"}:
        raise ValidationError({"stock_status": "Unknown stock status."})

    expiry = request.query_params.get("expiry", "").strip()
    today = timezone.localdate()
    if expiry == "expired":
        queryset = queryset.filter(nearest_expiry_date__lt=today)
    elif expiry == "none":
        queryset = queryset.filter(nearest_expiry_date__isnull=True)
    elif expiry in {"7", "15", "30"}:
        queryset = queryset.filter(
            nearest_expiry_date__gte=today,
            nearest_expiry_date__lte=today + timedelta(days=int(expiry)),
        )
    elif expiry not in {"", "all"}:
        raise ValidationError({"expiry": "Unknown expiry filter."})
    return queryset


def _paginated_response(
    *,
    request: Request,
    view: OrganizationAPIView,
    queryset: QuerySet[Any],
    serializer_class: type[Any],
) -> Response:
    paginator = StandardPageNumberPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    return paginator.get_paginated_response(serializer_class(page, many=True).data)


class InventoryBalanceListView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: InventoryBalanceSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        queryset = _filtered_balances(_balance_queryset(organization_id), request)
        return _paginated_response(
            request=request,
            view=self,
            queryset=queryset.order_by(
                "variant__product__sort_order",
                "variant__product__name_ar",
                "variant__sort_order",
                "id",
            ),
            serializer_class=InventoryBalanceSerializer,
        )


class InventorySummaryView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: InventorySummarySerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        today = timezone.localdate()
        soon = today + timedelta(days=30)
        summary = _balance_queryset(organization_id).aggregate(
            total=Count("id"),
            in_stock=Count("id", filter=Q(available_quantity__gt=0)),
            low_stock=Count(
                "id",
                filter=Q(
                    available_quantity__gt=0,
                    available_quantity__lte=F("low_stock_threshold"),
                ),
            ),
            out_of_stock=Count("id", filter=Q(available_quantity__lte=0)),
            expired=Count("id", filter=Q(nearest_expiry_date__lt=today)),
            expiring_soon=Count(
                "id",
                filter=Q(nearest_expiry_date__gte=today, nearest_expiry_date__lte=soon),
            ),
        )
        return Response(InventorySummarySerializer(summary).data)


class InventoryBalanceAdjustmentView(OrganizationAPIView):
    required_permissions = {"POST": "inventory.adjust"}

    def _balance(self, balance_id: UUID) -> InventoryBalance:
        return get_object_or_404(
            _balance_queryset(self.organization.id),
            id=balance_id,
        )

    @extend_schema(
        request=InventoryAdjustmentSerializer,
        responses={status.HTTP_200_OK: InventoryBalanceSerializer},
    )
    def post(
        self,
        request: Request,
        organization_id: UUID,
        balance_id: UUID,
    ) -> Response:
        del organization_id
        serializer = InventoryAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            balance, _movement = adjust_on_hand(
                self._balance(balance_id),
                new_on_hand=cast(Decimal, data["new_on_hand"]),
                reason=cast(str, data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        balance = _balance_queryset(self.organization.id).get(id=balance.id)
        return Response(InventoryBalanceSerializer(balance).data)


class InventoryBalanceSettingsView(OrganizationAPIView):
    required_permissions = {"PATCH": "inventory.adjust"}

    @extend_schema(
        request=InventorySettingsSerializer,
        responses={status.HTTP_200_OK: InventoryBalanceSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        balance_id: UUID,
    ) -> Response:
        del organization_id
        balance = get_object_or_404(
            _balance_queryset(self.organization.id),
            id=balance_id,
        )
        serializer = InventorySettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            balance = update_inventory_settings(
                balance,
                low_stock_threshold=cast(Decimal, data["low_stock_threshold"]),
                nearest_expiry_date=data["nearest_expiry_date"],
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        balance = _balance_queryset(self.organization.id).get(id=balance.id)
        return Response(InventoryBalanceSerializer(balance).data)


class StockMovementListView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: StockMovementSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        movements = StockMovement.objects.filter(organization_id=organization_id).select_related(
            "warehouse",
            "variant",
            "variant__product",
            "actor",
            "actor__user",
        )
        balance_id = request.query_params.get("balance_id", "").strip()
        if balance_id:
            try:
                parsed_balance_id = UUID(balance_id)
            except ValueError as exc:
                raise ValidationError({"balance_id": "Enter a valid UUID."}) from exc
            movements = movements.filter(balance_id=parsed_balance_id)
        variant_id = request.query_params.get("variant_id", "").strip()
        if variant_id:
            try:
                parsed_variant_id = UUID(variant_id)
            except ValueError as exc:
                raise ValidationError({"variant_id": "Enter a valid UUID."}) from exc
            movements = movements.filter(variant_id=parsed_variant_id)
        movement_type = request.query_params.get("movement_type", "").strip()
        if movement_type:
            if movement_type not in StockMovement.Type.values:
                raise ValidationError({"movement_type": "Unknown movement type."})
            movements = movements.filter(movement_type=movement_type)
        return _paginated_response(
            request=request,
            view=self,
            queryset=movements.order_by("-created_at", "-id"),
            serializer_class=StockMovementSerializer,
        )
