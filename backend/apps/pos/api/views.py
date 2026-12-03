from decimal import ROUND_HALF_UP, Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import DecimalField, ExpressionWrapper, F, Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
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
from apps.pos.api.serializers import (
    POSCashMovementSerializer,
    POSCashMovementWriteSerializer,
    POSProductSerializer,
    POSQuoteSerializer,
    POSRegisterSerializer,
    POSReturnCreateSerializer,
    POSReturnSerializer,
    POSSaleCreateSerializer,
    POSSaleQuoteWriteSerializer,
    POSSaleSerializer,
    POSShiftCloseSerializer,
    POSShiftOpenSerializer,
    POSShiftSerializer,
)
from apps.pos.models import POSRegister, POSReturn, POSSale, POSShift
from apps.pos.services import (
    POSLineInput,
    POSReturnLineInput,
    close_pos_shift,
    create_pos_return,
    create_pos_sale,
    open_pos_shift,
    quote_pos_sale,
    record_manual_cash_movement,
)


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
