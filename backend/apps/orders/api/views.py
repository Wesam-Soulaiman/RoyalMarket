from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, DecimalField, Max, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import (
    OrganizationAPIView,
    audit_context_from_request,
    raise_api_validation_error,
)
from apps.accounts.models import CustomerProfile
from apps.common.pagination import StandardPageNumberPagination
from apps.orders.api.serializers import (
    CustomerAddressSerializer,
    CustomerAddressWriteSerializer,
    CustomerSerializer,
    DeliveryZoneSerializer,
    DeliveryZoneWriteSerializer,
    OrderCreateSerializer,
    OrderLinesReviewSerializer,
    OrderReadySerializer,
    OrderReasonSerializer,
    OrderReturnCreateSerializer,
    OrderReturnSerializer,
    OrderSerializer,
    OrderSummarySerializer,
    SalesExchangeRateSerializer,
    SalesExchangeRateWriteSerializer,
)
from apps.orders.models import (
    CustomerAddress,
    DeliveryZone,
    Order,
    OrderLine,
    OrderReturn,
    SalesExchangeRate,
)
from apps.orders.services import (
    OrderLineInput,
    OrderLineReviewInput,
    OrderReturnLineInput,
    accept_order,
    cancel_order,
    create_delivery_zone,
    create_order,
    create_order_return,
    mark_order_ready,
    reject_order,
    review_order_lines,
    set_active_exchange_rate,
    start_order_picking,
    update_delivery_zone,
    upsert_customer_address,
)
from apps.organizations.models import Branch, Warehouse


def _order_queryset(organization_id: UUID) -> QuerySet[Order]:
    return (
        Order.objects.filter(organization_id=organization_id)
        .select_related(
            "branch",
            "warehouse",
            "customer",
            "customer__user",
            "delivery_zone",
            "accepted_by",
            "picking_by",
            "ready_by",
            "rejected_by",
            "cancelled_by",
            "invoice",
            "invoice__issued_by",
        )
        .prefetch_related(
            "lines",
            "lines__reviewed_by",
            "status_events",
            "status_events__actor",
            "invoice__lines",
            "invoice__lines__return_lines",
            "invoice__refunds",
            "returns",
            "returns__processed_by",
            "returns__lines",
            "returns__refund",
            "returns__refund__processed_by",
            "discounts",
            "discounts__line_allocations",
        )
    )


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


def _customer_queryset(organization_id: UUID) -> QuerySet[CustomerProfile]:
    terminal_sales = (Order.Status.DELIVERED, Order.Status.PARTIALLY_RETURNED)
    return (
        CustomerProfile.objects.filter(organization_id=organization_id)
        .select_related("user", "address", "address__delivery_zone")
        .annotate(
            order_count=Count("orders", distinct=True),
            total_spent_syp=Coalesce(
                Sum("orders__total_syp", filter=Q(orders__status__in=terminal_sales)),
                Value(Decimal("0.00")),
                output_field=DecimalField(max_digits=18, decimal_places=2),
            ),
            last_order_at=Max("orders__created_at"),
        )
        .order_by("-created_at", "id")
    )


class DeliveryZoneListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view", "POST": "orders.edit"}

    @extend_schema(responses={status.HTTP_200_OK: DeliveryZoneSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        zones = DeliveryZone.objects.filter(organization_id=organization_id)
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            zones = zones.filter(is_active=active == "true")
        search = request.query_params.get("search", "").strip()
        if search:
            zones = zones.filter(Q(name_ar__icontains=search) | Q(name_en__icontains=search))
        return _paginated_response(
            request=request,
            view=self,
            queryset=zones,
            serializer_class=DeliveryZoneSerializer,
        )

    @extend_schema(
        request=DeliveryZoneWriteSerializer,
        responses={status.HTTP_201_CREATED: DeliveryZoneSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = DeliveryZoneWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            zone = create_delivery_zone(
                organization=self.organization,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                delivery_fee_syp=cast(Decimal, data["delivery_fee_syp"]),
                minimum_order_syp=cast(Decimal | None, data.get("minimum_order_syp")),
                free_delivery_threshold_syp=cast(
                    Decimal | None,
                    data.get("free_delivery_threshold_syp"),
                ),
                sort_order=cast(int, data.get("sort_order", 0)),
                is_active=cast(bool, data.get("is_active", True)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(DeliveryZoneSerializer(zone).data, status=status.HTTP_201_CREATED)


class DeliveryZoneDetailView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view", "PATCH": "orders.edit"}

    def _zone(self, zone_id: UUID) -> DeliveryZone:
        return get_object_or_404(
            DeliveryZone,
            organization=self.organization,
            id=zone_id,
        )

    @extend_schema(responses={status.HTTP_200_OK: DeliveryZoneSerializer})
    def get(self, request: Request, organization_id: UUID, zone_id: UUID) -> Response:
        del request, organization_id
        return Response(DeliveryZoneSerializer(self._zone(zone_id)).data)

    @extend_schema(
        request=DeliveryZoneWriteSerializer,
        responses={status.HTTP_200_OK: DeliveryZoneSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, zone_id: UUID) -> Response:
        del organization_id
        zone = self._zone(zone_id)
        initial = DeliveryZoneSerializer(zone).data
        serializer = DeliveryZoneWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data: dict[str, Any] = {**initial, **serializer.validated_data}
        try:
            zone = update_delivery_zone(
                zone,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                delivery_fee_syp=cast(str | Decimal, data["delivery_fee_syp"]),
                minimum_order_syp=cast(Decimal | str | None, data.get("minimum_order_syp")),
                free_delivery_threshold_syp=cast(
                    Decimal | str | None,
                    data.get("free_delivery_threshold_syp"),
                ),
                sort_order=cast(int, data["sort_order"]),
                is_active=cast(bool, data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(DeliveryZoneSerializer(zone).data)


class CurrentExchangeRateView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view", "PUT": "products.change_price"}

    @extend_schema(responses={status.HTTP_200_OK: SalesExchangeRateSerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        rate = (
            SalesExchangeRate.objects.filter(organization_id=organization_id, is_active=True)
            .select_related("created_by")
            .first()
        )
        if rate is None:
            return Response(None, status=status.HTTP_200_OK)
        return Response(SalesExchangeRateSerializer(rate).data)

    @extend_schema(
        request=SalesExchangeRateWriteSerializer,
        responses={status.HTTP_200_OK: SalesExchangeRateSerializer},
    )
    def put(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = SalesExchangeRateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            rate = set_active_exchange_rate(
                organization=self.organization,
                usd_to_syp=cast(Decimal, serializer.validated_data["usd_to_syp"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(SalesExchangeRateSerializer(rate).data)


class CustomerListView(OrganizationAPIView):
    required_permissions = {"GET": "customers.view"}

    @extend_schema(responses={status.HTTP_200_OK: CustomerSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        customers = _customer_queryset(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            customers = customers.filter(
                Q(user__full_name__icontains=search) | Q(user__phone_number__icontains=search)
            )
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            customers = customers.filter(is_active=active == "true")
        return _paginated_response(
            request=request,
            view=self,
            queryset=customers,
            serializer_class=CustomerSerializer,
        )


class CustomerAddressView(OrganizationAPIView):
    required_permissions = {"GET": "customers.view", "PUT": "orders.edit"}

    def _customer(self, customer_id: UUID) -> CustomerProfile:
        return get_object_or_404(
            CustomerProfile.objects.select_related("user"),
            organization=self.organization,
            id=customer_id,
        )

    @extend_schema(responses={status.HTTP_200_OK: CustomerAddressSerializer})
    def get(self, request: Request, organization_id: UUID, customer_id: UUID) -> Response:
        del request, organization_id
        address = (
            CustomerAddress.objects.filter(customer=self._customer(customer_id))
            .select_related("delivery_zone")
            .first()
        )
        if address is None:
            return Response(None)
        return Response(CustomerAddressSerializer(address).data)

    @extend_schema(
        request=CustomerAddressWriteSerializer,
        responses={status.HTTP_200_OK: CustomerAddressSerializer},
    )
    def put(self, request: Request, organization_id: UUID, customer_id: UUID) -> Response:
        del organization_id
        customer = self._customer(customer_id)
        serializer = CustomerAddressWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        zone = get_object_or_404(
            DeliveryZone,
            organization=self.organization,
            id=data["delivery_zone_id"],
        )
        try:
            address = upsert_customer_address(
                customer=customer,
                delivery_zone=zone,
                latitude=cast(Decimal, data["latitude"]),
                longitude=cast(Decimal, data["longitude"]),
                description=cast(str, data["description"]),
                floor_or_landmark=cast(str, data.get("floor_or_landmark", "")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(CustomerAddressSerializer(address).data)


class OrderListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view", "POST": "orders.edit"}

    @extend_schema(responses={status.HTTP_200_OK: OrderSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        orders = _order_queryset(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            orders = orders.filter(
                Q(order_number__icontains=search)
                | Q(customer_name__icontains=search)
                | Q(customer_phone__icontains=search)
            )
        order_status = request.query_params.get("status", "").strip()
        if order_status:
            if order_status not in Order.Status.values:
                raise APIValidationError({"status": "Unknown order status."})
            orders = orders.filter(status=order_status)
        return _paginated_response(
            request=request,
            view=self,
            queryset=orders,
            serializer_class=OrderSerializer,
        )

    @extend_schema(
        request=OrderCreateSerializer,
        responses={status.HTTP_201_CREATED: OrderSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        branch = get_object_or_404(
            Branch,
            organization=self.organization,
            id=data["branch_id"],
        )
        warehouse = get_object_or_404(
            Warehouse,
            organization=self.organization,
            id=data["warehouse_id"],
        )
        customer = get_object_or_404(
            CustomerProfile,
            organization=self.organization,
            id=data["customer_id"],
        )
        lines = [
            OrderLineInput(
                variant_id=cast(UUID, item["variant_id"]),
                quantity=cast(Decimal, item["quantity"]),
            )
            for item in cast(list[dict[str, object]], data["lines"])
        ]
        try:
            order = create_order(
                organization=self.organization,
                branch=branch,
                warehouse=warehouse,
                customer=customer,
                lines=lines,
                idempotency_key=cast(UUID, data["idempotency_key"]),
                notes=cast(str, data.get("notes", "")),
                discount_syp=cast(Decimal, data.get("discount_syp", Decimal("0"))),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(self.organization.id).get(id=order.id)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view"}

    @extend_schema(responses={status.HTTP_200_OK: OrderSerializer})
    def get(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        del request
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        return Response(OrderSerializer(order).data)


class OrderAcceptView(OrganizationAPIView):
    required_permissions = {"POST": "orders.accept"}

    @extend_schema(request=None, responses={status.HTTP_200_OK: OrderSerializer})
    def post(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        try:
            order = accept_order(
                order,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(organization_id).get(id=order.id)
        return Response(OrderSerializer(order).data)


class OrderStartPickingView(OrganizationAPIView):
    required_permissions = {"POST": "orders.prepare"}

    @extend_schema(request=None, responses={status.HTTP_200_OK: OrderSerializer})
    def post(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        try:
            order = start_order_picking(
                order,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(organization_id).get(id=order.id)
        return Response(OrderSerializer(order).data)


class OrderLinesReviewView(OrganizationAPIView):
    required_permissions = {"PATCH": "orders.prepare"}

    @extend_schema(
        request=OrderLinesReviewSerializer,
        responses={status.HTTP_200_OK: OrderSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        serializer = OrderLinesReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        lines = [
            OrderLineReviewInput(
                line_id=cast(UUID, item["line_id"]),
                fulfilled_quantity=cast(Decimal, item["fulfilled_quantity"]),
                reason=cast(str, item.get("reason", "")),
            )
            for item in cast(list[dict[str, object]], serializer.validated_data["lines"])
        ]
        try:
            order = review_order_lines(
                order,
                lines=lines,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(organization_id).get(id=order.id)
        return Response(OrderSerializer(order).data)


class OrderReadyView(OrganizationAPIView):
    required_permissions = {"POST": "orders.prepare"}

    @extend_schema(
        request=OrderReadySerializer,
        responses={status.HTTP_200_OK: OrderSerializer},
    )
    def post(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        serializer = OrderReadySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        try:
            order, _invoice = mark_order_ready(
                order,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(organization_id).get(id=order.id)
        return Response(OrderSerializer(order).data)


def _report_language(request: Request) -> str:
    language = request.query_params.get("lang", "ar").strip().lower()
    if language not in {"ar", "en"}:
        raise APIValidationError({"lang": "Language must be 'ar' or 'en'."})
    return language


class OrderPickingReportView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view"}

    @extend_schema(responses={(status.HTTP_200_OK, "text/html"): str})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        order_id: UUID,
    ) -> HttpResponse:
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        language = _report_language(request)
        html = render_to_string(
            "orders/picking_report.html",
            {"order": order, "language": language, "rtl": language == "ar"},
        )
        return HttpResponse(html)


class OrderInvoiceReportView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view"}

    @extend_schema(responses={(status.HTTP_200_OK, "text/html"): str})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        order_id: UUID,
    ) -> HttpResponse:
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        if not hasattr(order, "invoice"):
            raise APIValidationError({"invoice": "The order does not have an invoice yet."})
        language = _report_language(request)
        refunded_total = sum(
            (refund.amount_syp for refund in order.invoice.refunds.all()),
            Decimal("0.00"),
        )
        html = render_to_string(
            "orders/invoice.html",
            {
                "order": order,
                "invoice": order.invoice,
                "language": language,
                "rtl": language == "ar",
                "refunded_total": refunded_total,
                "net_paid": max(order.invoice.total_syp - refunded_total, Decimal("0.00")),
            },
        )
        return HttpResponse(html)


class OrderRejectView(OrganizationAPIView):
    required_permissions = {"POST": "orders.reject"}

    @extend_schema(
        request=OrderReasonSerializer,
        responses={status.HTTP_200_OK: OrderSerializer},
    )
    def post(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        serializer = OrderReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        try:
            order = reject_order(
                order,
                reason=cast(str, serializer.validated_data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(organization_id).get(id=order.id)
        return Response(OrderSerializer(order).data)


class OrderCancelView(OrganizationAPIView):
    required_permissions = {"POST": "orders.cancel"}

    @extend_schema(
        request=OrderReasonSerializer,
        responses={status.HTTP_200_OK: OrderSerializer},
    )
    def post(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        serializer = OrderReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        try:
            order = cancel_order(
                order,
                reason=cast(str, serializer.validated_data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(organization_id).get(id=order.id)
        return Response(OrderSerializer(order).data)


class OrderReturnCreateView(OrganizationAPIView):
    required_permissions = {"POST": "orders.refund"}

    @extend_schema(
        request=OrderReturnCreateSerializer,
        responses={status.HTTP_201_CREATED: OrderReturnSerializer},
    )
    def post(self, request: Request, organization_id: UUID, order_id: UUID) -> Response:
        serializer = OrderReturnCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = get_object_or_404(_order_queryset(organization_id), id=order_id)
        data = serializer.validated_data
        lines = [
            OrderReturnLineInput(
                invoice_line_id=cast(UUID, item["invoice_line_id"]),
                quantity=cast(Decimal, item["quantity"]),
                condition=cast(str, item["condition"]),
            )
            for item in cast(list[dict[str, object]], data["lines"])
        ]
        try:
            return_record = create_order_return(
                order,
                lines=lines,
                reason=cast(str, data["reason"]),
                notes=cast(str, data.get("notes", "")),
                refund_delivery_fee=cast(bool, data.get("refund_delivery_fee", False)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return_record = (
            OrderReturn.objects.select_related("processed_by", "refund", "refund__processed_by")
            .prefetch_related("lines")
            .get(id=return_record.id, organization_id=organization_id)
        )
        return Response(OrderReturnSerializer(return_record).data, status=status.HTTP_201_CREATED)


class OrderSummaryView(OrganizationAPIView):
    required_permissions = {"GET": "orders.view"}

    @extend_schema(responses={status.HTTP_200_OK: OrderSummarySerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        orders = Order.objects.filter(organization_id=organization_id)
        terminal = {
            Order.Status.DELIVERED,
            Order.Status.REJECTED,
            Order.Status.CANCELLED,
            Order.Status.DELIVERY_FAILED,
            Order.Status.PARTIALLY_RETURNED,
            Order.Status.RETURNED,
        }
        today_orders = orders.filter(created_at__date=timezone.localdate())
        data = {
            "new": orders.filter(status=Order.Status.NEW).count(),
            "accepted": orders.filter(status=Order.Status.ACCEPTED).count(),
            "active": orders.exclude(status__in=terminal).count(),
            "terminal": orders.filter(status__in=terminal).count(),
            "today_orders": today_orders.count(),
            "today_total_syp": today_orders.aggregate(
                total=Coalesce(
                    Sum("total_syp"),
                    Value(Decimal("0.00")),
                    output_field=DecimalField(max_digits=18, decimal_places=2),
                )
            )["total"],
            "reserved_lines": OrderLine.objects.filter(
                organization_id=organization_id,
                reserved_quantity__gt=0,
            ).count(),
        }
        return Response(OrderSummarySerializer(data).data)
