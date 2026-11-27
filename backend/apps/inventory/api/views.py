from datetime import timedelta
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, QuerySet
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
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
from apps.catalog.models import Category
from apps.common.pagination import StandardPageNumberPagination
from apps.inventory.api.serializers import (
    InventoryAdjustmentSerializer,
    InventoryBalanceSerializer,
    InventorySettingsSerializer,
    InventorySummarySerializer,
    StockCountCancelSerializer,
    StockCountCategoryOptionSerializer,
    StockCountCompleteSerializer,
    StockCountCreateSerializer,
    StockCountLineSerializer,
    StockCountLinesWriteSerializer,
    StockCountSessionSerializer,
    StockCountSummarySerializer,
    StockCountVariantOptionSerializer,
    StockCountWarehouseOptionSerializer,
    StockMovementSerializer,
)
from apps.inventory.models import (
    InventoryBalance,
    StockCountLine,
    StockCountSession,
    StockMovement,
)
from apps.inventory.services import adjust_on_hand, update_inventory_settings
from apps.inventory.stock_count_services import (
    StockCountLineInput,
    cancel_stock_count_session,
    complete_stock_count_session,
    create_stock_count_session,
    update_stock_count_lines,
)
from apps.organizations.models import Warehouse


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


def _stock_count_queryset(organization_id: UUID) -> QuerySet[StockCountSession]:
    return (
        StockCountSession.objects.filter(organization_id=organization_id)
        .select_related(
            "warehouse",
            "category",
            "created_by",
            "created_by__user",
            "completed_by",
            "completed_by__user",
            "cancelled_by",
            "cancelled_by__user",
        )
        .annotate(
            line_count=Count("lines", distinct=True),
            counted_count=Count(
                "lines",
                filter=Q(lines__counted_quantity__isnull=False),
                distinct=True,
            ),
            variance_count=Count(
                "lines",
                filter=Q(lines__counted_quantity__isnull=False)
                & ~Q(lines__counted_quantity=F("lines__expected_on_hand")),
                distinct=True,
            ),
        )
    )


class StockCountSessionListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view", "POST": "inventory.count"}

    @extend_schema(responses={status.HTTP_200_OK: StockCountSessionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        sessions = _stock_count_queryset(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            sessions = sessions.filter(
                Q(code__icontains=search) | Q(title__icontains=search) | Q(notes__icontains=search)
            )
        session_status = request.query_params.get("status", "").strip()
        if session_status:
            if session_status not in StockCountSession.Status.values:
                raise ValidationError({"status": "Unknown stock count status."})
            sessions = sessions.filter(status=session_status)
        warehouse_id = request.query_params.get("warehouse_id", "").strip()
        if warehouse_id:
            try:
                parsed_warehouse_id = UUID(warehouse_id)
            except ValueError as exc:
                raise ValidationError({"warehouse_id": "Enter a valid UUID."}) from exc
            sessions = sessions.filter(warehouse_id=parsed_warehouse_id)
        return _paginated_response(
            request=request,
            view=self,
            queryset=sessions.order_by("-created_at", "-id"),
            serializer_class=StockCountSessionSerializer,
        )

    @extend_schema(
        request=StockCountCreateSerializer,
        responses={status.HTTP_201_CREATED: StockCountSessionSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = StockCountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        warehouse = get_object_or_404(
            Warehouse,
            organization=self.organization,
            id=data["warehouse_id"],
        )
        category_id = data.get("category_id")
        category = (
            get_object_or_404(
                Category,
                organization=self.organization,
                id=category_id,
            )
            if category_id is not None
            else None
        )
        try:
            session = create_stock_count_session(
                organization=self.organization,
                warehouse=warehouse,
                title=cast(str, data["title"]),
                scope=cast(str, data["scope"]),
                category=category,
                variant_ids=cast(list[UUID], data.get("variant_ids", [])),
                notes=cast(str, data.get("notes", "")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        session = _stock_count_queryset(self.organization.id).get(id=session.id)
        return Response(
            StockCountSessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )


class StockCountSessionDetailView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: StockCountSessionSerializer})
    def get(self, request: Request, organization_id: UUID, session_id: UUID) -> Response:
        del request, organization_id
        session = get_object_or_404(
            _stock_count_queryset(self.organization.id),
            id=session_id,
        )
        return Response(StockCountSessionSerializer(session).data)


class StockCountLineListUpdateView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view", "PATCH": "inventory.count"}

    def _session(self, session_id: UUID) -> StockCountSession:
        return get_object_or_404(
            StockCountSession,
            organization=self.organization,
            id=session_id,
        )

    @extend_schema(responses={status.HTTP_200_OK: StockCountLineSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID, session_id: UUID) -> Response:
        del organization_id
        session = self._session(session_id)
        lines = StockCountLine.objects.filter(session=session).select_related(
            "counted_by",
            "counted_by__user",
        )
        search = request.query_params.get("search", "").strip()
        if search:
            lines = lines.filter(
                Q(product_name_ar__icontains=search)
                | Q(product_name_en__icontains=search)
                | Q(variant_name_ar__icontains=search)
                | Q(variant_name_en__icontains=search)
                | Q(sku__icontains=search)
                | Q(barcode__icontains=search)
            )
        line_status = request.query_params.get("line_status", "").strip()
        if line_status == "uncounted":
            lines = lines.filter(counted_quantity__isnull=True)
        elif line_status == "counted":
            lines = lines.filter(counted_quantity__isnull=False)
        elif line_status == "variance":
            lines = lines.filter(counted_quantity__isnull=False).exclude(
                counted_quantity=F("expected_on_hand")
            )
        elif line_status == "matched":
            lines = lines.filter(counted_quantity=F("expected_on_hand"))
        elif line_status not in {"", "all"}:
            raise ValidationError({"line_status": "Unknown stock count line status."})
        return _paginated_response(
            request=request,
            view=self,
            queryset=lines.order_by("sort_order", "id"),
            serializer_class=StockCountLineSerializer,
        )

    @extend_schema(
        request=StockCountLinesWriteSerializer,
        responses={status.HTTP_200_OK: StockCountLineSerializer(many=True)},
    )
    def patch(self, request: Request, organization_id: UUID, session_id: UUID) -> Response:
        del organization_id
        session = self._session(session_id)
        serializer = StockCountLinesWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            lines = update_stock_count_lines(
                session,
                lines=[
                    StockCountLineInput(
                        line_id=cast(UUID, item["line_id"]),
                        counted_quantity=cast(Decimal | None, item["counted_quantity"]),
                        reason=cast(str, item.get("reason", "")),
                    )
                    for item in serializer.validated_data["lines"]
                ],
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(StockCountLineSerializer(lines, many=True).data)


class StockCountCompleteView(OrganizationAPIView):
    required_permissions = {"POST": "inventory.adjust"}

    @extend_schema(
        request=StockCountCompleteSerializer,
        responses={status.HTTP_200_OK: StockCountSessionSerializer},
    )
    def post(self, request: Request, organization_id: UUID, session_id: UUID) -> Response:
        del organization_id
        serializer = StockCountCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = get_object_or_404(
            StockCountSession,
            organization=self.organization,
            id=session_id,
        )
        try:
            session = complete_stock_count_session(
                session,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        session = _stock_count_queryset(self.organization.id).get(id=session.id)
        return Response(StockCountSessionSerializer(session).data)


class StockCountCancelView(OrganizationAPIView):
    required_permissions = {"POST": "inventory.count"}

    @extend_schema(
        request=StockCountCancelSerializer,
        responses={status.HTTP_200_OK: StockCountSessionSerializer},
    )
    def post(self, request: Request, organization_id: UUID, session_id: UUID) -> Response:
        del organization_id
        serializer = StockCountCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = get_object_or_404(
            StockCountSession,
            organization=self.organization,
            id=session_id,
        )
        try:
            session = cancel_stock_count_session(
                session,
                reason=cast(str, serializer.validated_data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        session = _stock_count_queryset(self.organization.id).get(id=session.id)
        return Response(StockCountSessionSerializer(session).data)


class StockCountReportView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={(status.HTTP_200_OK, "text/html"): OpenApiTypes.STR})
    def get(self, request: Request, organization_id: UUID, session_id: UUID) -> HttpResponse:
        del organization_id
        session = get_object_or_404(
            StockCountSession.objects.select_related(
                "warehouse",
                "category",
                "created_by",
                "created_by__user",
                "completed_by",
                "completed_by__user",
                "cancelled_by",
                "cancelled_by__user",
            ),
            organization=self.organization,
            id=session_id,
        )
        language = request.query_params.get("lang", "ar").strip().lower()
        if language not in {"ar", "en"}:
            raise ValidationError({"lang": "Supported languages are ar and en."})
        lines = list(session.lines.order_by("sort_order", "id"))
        arabic = language == "ar"
        labels = {
            "title": "تقرير جلسة الجرد" if arabic else "Stock count report",
            "code": "رمز الجلسة" if arabic else "Session code",
            "warehouse": "المستودع" if arabic else "Warehouse",
            "status": "الحالة" if arabic else "Status",
            "scope": "النطاق" if arabic else "Scope",
            "snapshot_at": "وقت اللقطة" if arabic else "Snapshot time",
            "created_by": "أنشأها" if arabic else "Created by",
            "completed_by": "اعتمدها" if arabic else "Approved by",
            "product": "المنتج والخيار" if arabic else "Product and variant",
            "sku": "SKU",
            "expected": "كمية النظام" if arabic else "System quantity",
            "reserved": "المحجوز" if arabic else "Reserved",
            "counted": "الكمية الفعلية" if arabic else "Physical quantity",
            "difference": "الفرق" if arabic else "Difference",
            "reason": "سبب الفرق" if arabic else "Variance reason",
            "summary": "الملخص" if arabic else "Summary",
            "total": "إجمالي الأصناف" if arabic else "Total products",
            "counted_total": "الأصناف المعدودة" if arabic else "Counted products",
            "variances": "الفروقات" if arabic else "Variances",
            "print": "طباعة" if arabic else "Print",
        }
        status_labels = {
            "draft": "مفتوحة" if arabic else "Open",
            "completed": "معتمدة" if arabic else "Completed",
            "cancelled": "ملغاة" if arabic else "Cancelled",
        }
        scope_labels = {
            "all": "جميع المنتجات" if arabic else "All products",
            "category": "قسم مع فروعه" if arabic else "Category and descendants",
            "selected": "منتجات محددة" if arabic else "Selected products",
        }
        rows = [
            {
                "product_name": line.product_name_ar if arabic else line.product_name_en,
                "variant_name": line.variant_name_ar if arabic else line.variant_name_en,
                "sku": line.sku,
                "expected": line.expected_on_hand,
                "reserved": line.reserved_at_snapshot,
                "counted": line.counted_quantity,
                "difference": line.difference,
                "reason": line.reason,
            }
            for line in lines
        ]
        context = {
            "language": language,
            "direction": "rtl" if arabic else "ltr",
            "labels": labels,
            "session": session,
            "warehouse_name": session.warehouse.name_ar if arabic else session.warehouse.name_en,
            "status_label": status_labels[session.status],
            "scope_label": scope_labels[session.scope],
            "created_by_name": session.created_by.user.full_name if session.created_by else "—",
            "completed_by_name": (
                session.completed_by.user.full_name if session.completed_by else "—"
            ),
            "rows": rows,
            "line_count": len(lines),
            "counted_count": sum(line.counted_quantity is not None for line in lines),
            "variance_count": sum(
                line.counted_quantity is not None and line.counted_quantity != line.expected_on_hand
                for line in lines
            ),
        }
        return render(request, "inventory/stock_count_report.html", context)


class StockCountSummaryView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: StockCountSummarySerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        summary = StockCountSession.objects.filter(organization_id=organization_id).aggregate(
            draft=Count("id", filter=Q(status=StockCountSession.Status.DRAFT)),
            completed=Count("id", filter=Q(status=StockCountSession.Status.COMPLETED)),
            cancelled=Count("id", filter=Q(status=StockCountSession.Status.CANCELLED)),
        )
        return Response(StockCountSummarySerializer(summary).data)


class StockCountWarehouseOptionListView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: StockCountWarehouseOptionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        warehouses = Warehouse.objects.filter(
            organization_id=organization_id,
            is_active=True,
        ).values("id", "name_ar", "name_en", "code", "is_default")
        return _paginated_response(
            request=request,
            view=self,
            queryset=warehouses.order_by("-is_default", "name_ar", "id"),
            serializer_class=StockCountWarehouseOptionSerializer,
        )


class StockCountCategoryOptionListView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: StockCountCategoryOptionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        categories = (
            Category.objects.filter(organization_id=organization_id, is_active=True)
            .select_related("parent")
            .annotate(
                parent_name_ar=F("parent__name_ar"),
                parent_name_en=F("parent__name_en"),
            )
            .values(
                "id",
                "name_ar",
                "name_en",
                "parent_id",
                "parent_name_ar",
                "parent_name_en",
            )
        )
        return _paginated_response(
            request=request,
            view=self,
            queryset=categories.order_by("sort_order", "name_ar", "id"),
            serializer_class=StockCountCategoryOptionSerializer,
        )


class StockCountVariantOptionListView(OrganizationAPIView):
    required_permissions = {"GET": "inventory.view"}

    @extend_schema(responses={status.HTTP_200_OK: StockCountVariantOptionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        warehouse_id = request.query_params.get("warehouse_id", "").strip()
        if not warehouse_id:
            raise ValidationError({"warehouse_id": "This query parameter is required."})
        try:
            parsed_warehouse_id = UUID(warehouse_id)
        except ValueError as exc:
            raise ValidationError({"warehouse_id": "Enter a valid UUID."}) from exc
        balances = InventoryBalance.objects.filter(
            organization_id=organization_id,
            warehouse_id=parsed_warehouse_id,
        ).select_related("variant", "variant__product")
        search = request.query_params.get("search", "").strip()
        if search:
            balances = balances.filter(
                Q(variant__product__name_ar__icontains=search)
                | Q(variant__product__name_en__icontains=search)
                | Q(variant__name_ar__icontains=search)
                | Q(variant__name_en__icontains=search)
                | Q(variant__sku__icontains=search)
                | Q(variant__barcode__icontains=search)
            )
        rows = balances.annotate(
            balance_id=F("id"),
            product_name_ar=F("variant__product__name_ar"),
            product_name_en=F("variant__product__name_en"),
            variant_name_ar=F("variant__name_ar"),
            variant_name_en=F("variant__name_en"),
            sku=F("variant__sku"),
            barcode=F("variant__barcode"),
        ).values(
            "balance_id",
            "variant_id",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "barcode",
            "on_hand",
        )
        return _paginated_response(
            request=request,
            view=self,
            queryset=rows.order_by(
                "variant__product__sort_order",
                "variant__product__name_ar",
                "variant__sort_order",
                "id",
            ),
            serializer_class=StockCountVariantOptionSerializer,
        )
