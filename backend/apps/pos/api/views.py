from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, cast
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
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
from apps.catalog.models import ProductVariant
from apps.common.pagination import StandardPageNumberPagination
from apps.inventory.models import InventoryBalance
from apps.orders.models import SalesExchangeRate
from apps.organizations.models import Branch, Warehouse
from apps.pos.api.serializers import (
    POSAdminListQuerySerializer,
    POSCashMovementSerializer,
    POSCashMovementWriteSerializer,
    POSProductSerializer,
    POSQuoteSerializer,
    POSRegisterOptionsSerializer,
    POSRegisterSerializer,
    POSRegisterWriteSerializer,
    POSReportExportQuerySerializer,
    POSReportQuerySerializer,
    POSReportSerializer,
    POSReturnCreateSerializer,
    POSReturnSerializer,
    POSSaleCreateSerializer,
    POSSaleListQuerySerializer,
    POSSaleQuoteWriteSerializer,
    POSSaleSerializer,
    POSShiftCloseSerializer,
    POSShiftListQuerySerializer,
    POSShiftOpenSerializer,
    POSShiftSerializer,
)
from apps.pos.models import POSRegister, POSReturn, POSSale, POSShift
from apps.pos.report_exports import (
    build_pos_report_pdf,
    build_pos_report_workbook,
    export_row_limit,
)
from apps.pos.services import (
    POSLineInput,
    POSReturnLineInput,
    close_pos_shift,
    create_pos_register,
    create_pos_return,
    create_pos_sale,
    open_pos_shift,
    quote_pos_sale,
    record_manual_cash_movement,
    update_pos_register,
)

ZERO_SYP = Decimal("0.00")
SYP_FIELD: DecimalField[Decimal, Decimal] = DecimalField(max_digits=24, decimal_places=2)


def _shift_queryset(organization_id: UUID) -> QuerySet[POSShift]:
    return POSShift.objects.filter(organization_id=organization_id).select_related(
        "register",
        "register__warehouse",
        "cashier",
        "cashier__user",
        "closed_by",
    )


def _sale_queryset(organization_id: UUID) -> QuerySet[POSSale]:
    return (
        POSSale.objects.filter(organization_id=organization_id)
        .select_related("shift", "register", "warehouse", "cashier", "cashier__user")
        .prefetch_related("lines", "returns", "returns__lines")
    )


def _return_queryset(organization_id: UUID) -> QuerySet[POSReturn]:
    return (
        POSReturn.objects.filter(organization_id=organization_id)
        .select_related("sale", "shift", "processed_by", "processed_by__user")
        .prefetch_related("lines")
    )


def _line_inputs(data: list[dict[str, Any]]) -> list[POSLineInput]:
    return [
        POSLineInput(
            variant_id=cast(UUID, item["variant_id"]),
            quantity=cast(Decimal, item["quantity"]),
        )
        for item in data
    ]


def _date_bounds(
    date_from: date | None, date_to: date | None
) -> tuple[datetime | None, datetime | None]:
    current_timezone = timezone.get_current_timezone()
    start_at = (
        timezone.make_aware(datetime.combine(date_from, time.min), current_timezone)
        if date_from is not None
        else None
    )
    end_at = (
        timezone.make_aware(
            datetime.combine(date_to + timedelta(days=1), time.min),
            current_timezone,
        )
        if date_to is not None
        else None
    )
    return start_at, end_at


def _summary_period(
    preset: str,
    *,
    date_from: date | None,
    date_to: date | None,
) -> tuple[date, date, datetime, datetime]:
    today = timezone.localdate()
    if preset == "today":
        start_date = today
        end_date = today
    elif preset == "week":
        start_date = today - timedelta(days=today.weekday())
        end_date = today
    elif preset == "month":
        start_date = today.replace(day=1)
        end_date = today
    else:
        assert date_from is not None and date_to is not None
        start_date = date_from
        end_date = date_to
    start_at, end_at = _date_bounds(start_date, end_date)
    assert start_at is not None and end_at is not None
    return start_date, end_date, start_at, end_at


class POSAdminRegisterListCreateView(OrganizationAPIView):
    required_permissions = {
        "GET": "pos.view",
        "POST": "pos.manage_registers",
    }

    @extend_schema(
        parameters=[POSAdminListQuerySerializer],
        responses={status.HTTP_200_OK: POSRegisterSerializer(many=True)},
    )
    def get(self, request: Request, organization_id: UUID) -> Response:
        query = POSAdminListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        search = cast(str, query.validated_data.get("search", "")).strip()
        registers = POSRegister.objects.filter(organization_id=organization_id).select_related(
            "branch", "warehouse"
        )
        if search:
            registers = registers.filter(
                Q(code__icontains=search)
                | Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
            )
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(registers, request, view=self)
        return paginator.get_paginated_response(POSRegisterSerializer(page, many=True).data)

    @extend_schema(
        request=POSRegisterWriteSerializer,
        responses={status.HTTP_201_CREATED: POSRegisterSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        serializer = POSRegisterWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        branch = get_object_or_404(
            Branch,
            id=data["branch_id"],
            organization_id=organization_id,
            is_active=True,
        )
        warehouse = get_object_or_404(
            Warehouse,
            id=data["warehouse_id"],
            organization_id=organization_id,
            is_active=True,
        )
        try:
            register = create_pos_register(
                organization=self.organization,
                branch=branch,
                warehouse=warehouse,
                code=cast(str, data["code"]),
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                is_active=cast(bool, data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        register = POSRegister.objects.select_related("branch", "warehouse").get(pk=register.pk)
        return Response(POSRegisterSerializer(register).data, status=status.HTTP_201_CREATED)


class POSAdminRegisterDetailView(OrganizationAPIView):
    required_permissions = {
        "GET": "pos.view",
        "PUT": "pos.manage_registers",
    }

    def _register(self, organization_id: UUID, register_id: UUID) -> POSRegister:
        return get_object_or_404(
            POSRegister.objects.select_related("branch", "warehouse"),
            organization_id=organization_id,
            id=register_id,
        )

    @extend_schema(responses={status.HTTP_200_OK: POSRegisterSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        register_id: UUID,
    ) -> Response:
        del request
        return Response(POSRegisterSerializer(self._register(organization_id, register_id)).data)

    @extend_schema(
        request=POSRegisterWriteSerializer,
        responses={status.HTTP_200_OK: POSRegisterSerializer},
    )
    def put(
        self,
        request: Request,
        organization_id: UUID,
        register_id: UUID,
    ) -> Response:
        serializer = POSRegisterWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        branch = get_object_or_404(
            Branch,
            id=data["branch_id"],
            organization_id=organization_id,
            is_active=True,
        )
        warehouse = get_object_or_404(
            Warehouse,
            id=data["warehouse_id"],
            organization_id=organization_id,
            is_active=True,
        )
        try:
            register = update_pos_register(
                self._register(organization_id, register_id),
                branch=branch,
                warehouse=warehouse,
                code=cast(str, data["code"]),
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                is_active=cast(bool, data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        register = POSRegister.objects.select_related("branch", "warehouse").get(pk=register.pk)
        return Response(POSRegisterSerializer(register).data)


class POSAdminRegisterOptionsView(OrganizationAPIView):
    required_permissions = {"GET": "pos.manage_registers"}

    @extend_schema(responses={status.HTTP_200_OK: POSRegisterOptionsSerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        branches = Branch.objects.filter(
            organization_id=organization_id,
            is_active=True,
        ).values("id", "code", "name_ar", "name_en")
        warehouses = Warehouse.objects.filter(
            organization_id=organization_id,
            is_active=True,
            branch__is_active=True,
        ).values("id", "code", "name_ar", "name_en", "branch_id")
        payload = {"branches": list(branches), "warehouses": list(warehouses)}
        return Response(POSRegisterOptionsSerializer(payload).data)


class POSAdminShiftListView(OrganizationAPIView):
    required_permissions = {"GET": "pos.view"}

    @extend_schema(
        parameters=[POSShiftListQuerySerializer],
        responses={status.HTTP_200_OK: POSShiftSerializer(many=True)},
    )
    def get(self, request: Request, organization_id: UUID) -> Response:
        query = POSShiftListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = cast(dict[str, Any], query.validated_data)
        shifts = _shift_queryset(organization_id)
        search = cast(str, data.get("search", "")).strip()
        if search:
            shifts = shifts.filter(
                Q(register__code__icontains=search)
                | Q(cashier__employee_code__icontains=search)
                | Q(cashier__user__full_name__icontains=search)
            )
        if data.get("status"):
            shifts = shifts.filter(status=data["status"])
        if data.get("register_id"):
            shifts = shifts.filter(register_id=data["register_id"])
        start_at, end_at = _date_bounds(data.get("date_from"), data.get("date_to"))
        if start_at is not None:
            shifts = shifts.filter(opened_at__gte=start_at)
        if end_at is not None:
            shifts = shifts.filter(opened_at__lt=end_at)
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(shifts, request, view=self)
        return paginator.get_paginated_response(POSShiftSerializer(page, many=True).data)


class POSAdminSaleListView(OrganizationAPIView):
    required_permissions = {"GET": "reports.view_sales"}

    @extend_schema(
        parameters=[POSSaleListQuerySerializer],
        responses={status.HTTP_200_OK: POSSaleSerializer(many=True)},
    )
    def get(self, request: Request, organization_id: UUID) -> Response:
        query = POSSaleListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = cast(dict[str, Any], query.validated_data)
        sales = _sale_queryset(organization_id)
        search = cast(str, data.get("search", "")).strip()
        if search:
            sales = sales.filter(
                Q(sale_number__icontains=search)
                | Q(register__code__icontains=search)
                | Q(cashier__employee_code__icontains=search)
                | Q(cashier__user__full_name__icontains=search)
            )
        if data.get("status"):
            sales = sales.filter(status=data["status"])
        if data.get("register_id"):
            sales = sales.filter(register_id=data["register_id"])
        start_at, end_at = _date_bounds(data.get("date_from"), data.get("date_to"))
        if start_at is not None:
            sales = sales.filter(completed_at__gte=start_at)
        if end_at is not None:
            sales = sales.filter(completed_at__lt=end_at)
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(sales, request, view=self)
        return paginator.get_paginated_response(POSSaleSerializer(page, many=True).data)


def _admin_report_payload(
    organization_id: UUID,
    *,
    preset: str,
    date_from: date | None,
    date_to: date | None,
) -> tuple[dict[str, Any], datetime, datetime]:
    start_date, end_date, start_at, end_at = _summary_period(
        preset,
        date_from=date_from,
        date_to=date_to,
    )
    registers = POSRegister.objects.filter(organization_id=organization_id)
    sales = POSSale.objects.filter(
        organization_id=organization_id,
        completed_at__gte=start_at,
        completed_at__lt=end_at,
    )
    returns = POSReturn.objects.filter(
        organization_id=organization_id,
        processed_at__gte=start_at,
        processed_at__lt=end_at,
    )
    sales_metrics = sales.aggregate(
        sale_count=Count("id"),
        gross_sales_syp=Coalesce(Sum("total_syp"), Value(ZERO_SYP), output_field=SYP_FIELD),
        discounts_syp=Coalesce(Sum("discount_syp"), Value(ZERO_SYP), output_field=SYP_FIELD),
    )
    return_metrics = returns.aggregate(
        refunds_syp=Coalesce(Sum("total_refund_syp"), Value(ZERO_SYP), output_field=SYP_FIELD)
    )
    closed_shift_metrics = POSShift.objects.filter(
        organization_id=organization_id,
        status=POSShift.Status.CLOSED,
        closed_at__gte=start_at,
        closed_at__lt=end_at,
    ).aggregate(
        closed_shift_count=Count("id"),
        cash_difference_syp=Coalesce(
            Sum("difference_syp"), Value(ZERO_SYP), output_field=SYP_FIELD
        ),
    )
    gross_sales = Decimal(sales_metrics["gross_sales_syp"])
    refunds = Decimal(return_metrics["refunds_syp"])
    sale_count = int(sales_metrics["sale_count"])

    sales_by_register = {
        row["register_id"]: row
        for row in sales.values("register_id").annotate(
            sale_count=Count("id"),
            gross_sales_syp=Coalesce(Sum("total_syp"), Value(ZERO_SYP), output_field=SYP_FIELD),
        )
    }
    refunds_by_register = {
        row["sale__register_id"]: Decimal(row["refunds_syp"])
        for row in returns.values("sale__register_id").annotate(
            refunds_syp=Coalesce(Sum("total_refund_syp"), Value(ZERO_SYP), output_field=SYP_FIELD)
        )
    }
    by_register: list[dict[str, Any]] = []
    for register in registers.order_by("code", "id"):
        row = sales_by_register.get(register.id, {})
        register_gross = Decimal(row.get("gross_sales_syp", ZERO_SYP))
        register_refunds = refunds_by_register.get(register.id, ZERO_SYP)
        by_register.append(
            {
                "register_id": register.id,
                "code": register.code,
                "name_ar": register.name_ar,
                "name_en": register.name_en,
                "sale_count": int(row.get("sale_count", 0)),
                "gross_sales_syp": register_gross,
                "refunds_syp": register_refunds,
                "net_sales_syp": register_gross - register_refunds,
            }
        )

    payload = {
        "period": {
            "preset": preset,
            "date_from": start_date,
            "date_to": end_date,
            "timezone": settings.TIME_ZONE,
        },
        "totals": {
            "register_count": registers.count(),
            "active_register_count": registers.filter(is_active=True).count(),
            "open_shift_count": POSShift.objects.filter(
                organization_id=organization_id,
                status=POSShift.Status.OPEN,
            ).count(),
            "closed_shift_count": closed_shift_metrics["closed_shift_count"],
            "sale_count": sale_count,
            "gross_sales_syp": gross_sales,
            "discounts_syp": sales_metrics["discounts_syp"],
            "refunds_syp": refunds,
            "net_sales_syp": gross_sales - refunds,
            "average_sale_syp": (
                (gross_sales / sale_count).quantize(Decimal("0.01")) if sale_count else ZERO_SYP
            ),
            "cash_difference_syp": closed_shift_metrics["cash_difference_syp"],
        },
        "by_register": by_register,
        "generated_at": timezone.now(),
    }
    return payload, start_at, end_at


class POSAdminReportView(OrganizationAPIView):
    required_permissions = {"GET": "reports.view_sales"}

    @extend_schema(
        parameters=[POSReportQuerySerializer],
        responses={status.HTTP_200_OK: POSReportSerializer},
    )
    def get(self, request: Request, organization_id: UUID) -> Response:
        query = POSReportQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = cast(dict[str, Any], query.validated_data)
        payload, _, _ = _admin_report_payload(
            organization_id,
            preset=cast(str, data["period"]),
            date_from=cast(date | None, data.get("date_from")),
            date_to=cast(date | None, data.get("date_to")),
        )
        return Response(POSReportSerializer(payload).data)


class POSAdminReportExportView(OrganizationAPIView):
    required_permissions = {"GET": "reports.view_sales"}

    @extend_schema(
        parameters=[POSReportExportQuerySerializer],
        responses={
            (
                status.HTTP_200_OK,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ): OpenApiTypes.BINARY,
            (status.HTTP_200_OK, "application/pdf"): OpenApiTypes.BINARY,
        },
    )
    def get(self, request: Request, organization_id: UUID) -> HttpResponse:
        query = POSReportExportQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = cast(dict[str, Any], query.validated_data)
        file_format = cast(str, data["file_format"])
        language = cast(str, data["language"])
        payload, start_at, end_at = _admin_report_payload(
            organization_id,
            preset=cast(str, data["period"]),
            date_from=cast(date | None, data.get("date_from")),
            date_to=cast(date | None, data.get("date_to")),
        )
        sales = _sale_queryset(organization_id).filter(
            completed_at__gte=start_at,
            completed_at__lt=end_at,
        )
        shifts = _shift_queryset(organization_id).filter(
            opened_at__gte=start_at,
            opened_at__lt=end_at,
        )
        limit = export_row_limit(file_format)
        sale_count = sales.count()
        shift_count = shifts.count()
        if sale_count > limit or shift_count > limit:
            raise ValidationError(
                {
                    "date_to": (
                        f"The selected period contains too many rows to export as {file_format}. "
                        f"Narrow the period to at most {limit} sales and {limit} shifts."
                    )
                }
            )

        if file_format == "pdf":
            content = build_pos_report_pdf(
                organization=self.organization,
                report=payload,
                sales=sales,
                shifts=shifts,
                language=language,
            )
            content_type = "application/pdf"
        else:
            content = build_pos_report_workbook(
                organization=self.organization,
                report=payload,
                sales=sales,
                shifts=shifts,
                language=language,
            )
            content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

        start_date = payload["period"]["date_from"]
        end_date = payload["period"]["date_to"]
        filename = f"{self.organization.slug}-pos-report-{start_date}-to-{end_date}.{file_format}"
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["Cache-Control"] = "no-store"
        return response


class POSRegisterListView(OrganizationAPIView):
    required_permissions = {"GET": "pos.open_shift"}

    @extend_schema(responses={status.HTTP_200_OK: POSRegisterSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        registers = POSRegister.objects.filter(
            organization_id=organization_id,
            is_active=True,
            branch__is_active=True,
            warehouse__is_active=True,
        ).select_related("branch", "warehouse")
        return Response(POSRegisterSerializer(registers, many=True).data)


class POSCurrentShiftView(OrganizationAPIView):
    required_permissions = {"GET": "pos.sell"}

    @extend_schema(responses={status.HTTP_200_OK: POSShiftSerializer(allow_null=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        shift = (
            _shift_queryset(organization_id)
            .filter(cashier=self.employee_profile, status=POSShift.Status.OPEN)
            .first()
        )
        return Response(POSShiftSerializer(shift).data if shift is not None else None)


class POSShiftOpenView(OrganizationAPIView):
    required_permissions = {"POST": "pos.open_shift"}

    @extend_schema(
        request=POSShiftOpenSerializer,
        responses={status.HTTP_201_CREATED: POSShiftSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        serializer = POSShiftOpenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        register = get_object_or_404(
            POSRegister.objects.select_related("organization", "branch", "warehouse"),
            id=data["register_id"],
            organization_id=organization_id,
        )
        try:
            shift = open_pos_shift(
                register,
                cashier=self.employee_profile,
                opening_cash_syp=cast(Decimal, data["opening_cash_syp"]),
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            POSShiftSerializer(_shift_queryset(organization_id).get(id=shift.id)).data,
            status=status.HTTP_201_CREATED,
        )


class POSShiftCloseView(OrganizationAPIView):
    required_permissions = {"POST": "pos.close_shift"}

    @extend_schema(
        request=POSShiftCloseSerializer,
        responses={status.HTTP_200_OK: POSShiftSerializer},
    )
    def post(self, request: Request, organization_id: UUID, shift_id: UUID) -> Response:
        serializer = POSShiftCloseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        shift = get_object_or_404(_shift_queryset(organization_id), id=shift_id)
        try:
            closed = close_pos_shift(
                shift,
                actual_cash_syp=cast(Decimal, data["actual_cash_syp"]),
                closing_note=cast(str, data.get("closing_note", "")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(POSShiftSerializer(_shift_queryset(organization_id).get(id=closed.id)).data)


class POSCashMovementCreateView(OrganizationAPIView):
    required_permissions = {"POST": "pos.sell"}

    @extend_schema(
        request=POSCashMovementWriteSerializer,
        responses={status.HTTP_201_CREATED: POSCashMovementSerializer},
    )
    def post(self, request: Request, organization_id: UUID, shift_id: UUID) -> Response:
        serializer = POSCashMovementWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        shift = get_object_or_404(_shift_queryset(organization_id), id=shift_id)
        try:
            movement = record_manual_cash_movement(
                shift,
                movement_type=cast(str, data["movement_type"]),
                amount_syp=cast(Decimal, data["amount_syp"]),
                reason=cast(str, data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(POSCashMovementSerializer(movement).data, status=status.HTTP_201_CREATED)


class POSProductListView(OrganizationAPIView):
    required_permissions = {"GET": "pos.sell"}

    @extend_schema(responses={status.HTTP_200_OK: POSProductSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        register_id = request.query_params.get("register_id", "").strip()
        if not register_id:
            return Response(
                {"register_id": ["Select a register first."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        register = get_object_or_404(
            POSRegister,
            id=register_id,
            organization_id=organization_id,
            is_active=True,
        )
        search = request.query_params.get("search", "").strip()
        barcode = request.query_params.get("barcode", "").strip()
        available = ExpressionWrapper(
            F("on_hand") - F("reserved"),
            output_field=DecimalField(max_digits=18, decimal_places=3),
        )
        balances = (
            InventoryBalance.objects.filter(
                organization_id=organization_id,
                warehouse=register.warehouse,
                variant__is_active=True,
                variant__product__is_active=True,
                variant__product__category__is_active=True,
            )
            .select_related("variant", "variant__product")
            .annotate(available_quantity=available)
            .filter(available_quantity__gt=0)
        )
        if barcode:
            balances = balances.filter(variant__barcode=barcode)
        elif search:
            balances = balances.filter(
                Q(variant__barcode__icontains=search)
                | Q(variant__sku__icontains=search)
                | Q(variant__name_ar__icontains=search)
                | Q(variant__name_en__icontains=search)
                | Q(variant__product__name_ar__icontains=search)
                | Q(variant__product__name_en__icontains=search)
            )
        else:
            balances = balances.none()
        rate = (
            SalesExchangeRate.objects.filter(
                organization_id=organization_id,
                is_active=True,
            )
            .order_by("-effective_at", "-created_at")
            .first()
        )
        usd_rate = rate.usd_to_syp if rate is not None else None
        ordered_balances = balances.order_by(
            "variant__product__sort_order", "variant__sort_order", "id"
        )
        paginator: StandardPageNumberPagination | None = None
        balance_page: list[Any]
        if barcode:
            balance_page = list(ordered_balances)
        else:
            paginator = StandardPageNumberPagination()
            balance_page = paginator.paginate_queryset(ordered_balances, request, view=self) or []
        rows: list[dict[str, Any]] = []
        for balance in balance_page:
            variant = balance.variant
            price = variant.offer_price or variant.sale_price
            if variant.sale_currency == ProductVariant.Currency.USD:
                if usd_rate is None:
                    continue
                price *= usd_rate
            rows.append(
                {
                    "variant_id": variant.id,
                    "product_name_ar": variant.product.name_ar,
                    "product_name_en": variant.product.name_en,
                    "variant_name_ar": variant.name_ar,
                    "variant_name_en": variant.name_en,
                    "sku": variant.sku,
                    "barcode": variant.barcode,
                    "unit": variant.unit,
                    "unit_value": variant.unit_value,
                    "sale_type": variant.sale_type,
                    "unit_price_syp": price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    "available_quantity": balance.available_quantity,
                }
            )
        if barcode:
            return Response(POSProductSerializer(rows, many=True).data)
        assert paginator is not None
        return paginator.get_paginated_response(POSProductSerializer(rows, many=True).data)


class POSSaleQuoteView(OrganizationAPIView):
    required_permissions = {"POST": "pos.sell"}

    @extend_schema(
        request=POSSaleQuoteWriteSerializer,
        responses={status.HTTP_200_OK: POSQuoteSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        serializer = POSSaleQuoteWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        shift = get_object_or_404(_shift_queryset(organization_id), id=data["shift_id"])
        try:
            quote = quote_pos_sale(
                shift,
                cashier=self.employee_profile,
                lines=_line_inputs(cast(list[dict[str, Any]], data["lines"])),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        payload = {
            "subtotal_syp": quote.pricing.subtotal_syp,
            "discount_syp": quote.pricing.discount_syp,
            "total_syp": quote.pricing.net_products_syp,
            "lines": [
                {
                    "variant_id": line.variant_id,
                    "quantity": line.quantity,
                    "unit_price_syp": line.unit_price_syp,
                    "gross_syp": line.gross_syp,
                    "discount_syp": line.discount_syp,
                    "net_syp": line.net_syp,
                }
                for line in quote.pricing.lines
            ],
        }
        return Response(POSQuoteSerializer(payload).data)


class POSSaleListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "pos.sell", "POST": "pos.sell"}

    @extend_schema(responses={status.HTTP_200_OK: POSSaleSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        queryset = _sale_queryset(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(sale_number__icontains=search)
                | Q(lines__barcode__icontains=search)
                | Q(lines__product_name_ar__icontains=search)
                | Q(lines__product_name_en__icontains=search)
            ).distinct()
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(POSSaleSerializer(page, many=True).data)

    @extend_schema(
        request=POSSaleCreateSerializer,
        responses={status.HTTP_201_CREATED: POSSaleSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        serializer = POSSaleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        shift = get_object_or_404(_shift_queryset(organization_id), id=data["shift_id"])
        try:
            sale = create_pos_sale(
                organization=self.organization,
                shift=shift,
                cashier=self.employee_profile,
                lines=_line_inputs(cast(list[dict[str, Any]], data["lines"])),
                amount_tendered_syp=cast(Decimal, data["amount_tendered_syp"]),
                idempotency_key=cast(UUID, data["idempotency_key"]),
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            POSSaleSerializer(_sale_queryset(organization_id).get(id=sale.id)).data,
            status=status.HTTP_201_CREATED,
        )


class POSSaleDetailView(OrganizationAPIView):
    required_permissions = {"GET": "pos.sell"}

    @extend_schema(responses={status.HTTP_200_OK: POSSaleSerializer})
    def get(self, request: Request, organization_id: UUID, sale_id: UUID) -> Response:
        del request
        sale = get_object_or_404(_sale_queryset(organization_id), id=sale_id)
        return Response(POSSaleSerializer(sale).data)


class POSReturnCreateView(OrganizationAPIView):
    required_permissions = {"POST": "pos.return"}

    @extend_schema(
        request=POSReturnCreateSerializer,
        responses={status.HTTP_201_CREATED: POSReturnSerializer},
    )
    def post(
        self,
        request: Request,
        organization_id: UUID,
        sale_id: UUID,
    ) -> Response:
        serializer = POSReturnCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = cast(dict[str, Any], serializer.validated_data)
        sale = get_object_or_404(_sale_queryset(organization_id), id=sale_id)
        shift = get_object_or_404(
            _shift_queryset(organization_id),
            id=data["shift_id"],
            cashier=self.employee_profile,
            status=POSShift.Status.OPEN,
        )
        try:
            return_record = create_pos_return(
                sale,
                shift=shift,
                lines=(
                    POSReturnLineInput(
                        sale_line_id=cast(UUID, line["sale_line_id"]),
                        quantity=cast(Decimal, line["quantity"]),
                        condition=cast(str, line["condition"]),
                    )
                    for line in cast(list[dict[str, Any]], data["lines"])
                ),
                reason=cast(str, data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        payload = _return_queryset(organization_id).get(id=return_record.id)
        return Response(POSReturnSerializer(payload).data, status=status.HTTP_201_CREATED)
