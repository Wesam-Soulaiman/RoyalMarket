from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Prefetch, Q, QuerySet, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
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
from apps.catalog.models import ProductVariant
from apps.common.pagination import StandardPageNumberPagination
from apps.organizations.models import Warehouse
from apps.procurement.api.serializers import (
    ProcurementSummarySerializer,
    PurchaseCancelSerializer,
    PurchaseInvoiceSerializer,
    PurchaseInvoiceUpdateSerializer,
    PurchaseInvoiceWriteSerializer,
    PurchaseReceiveSerializer,
    PurchaseVariantOptionSerializer,
    SupplierSerializer,
    SupplierStatusSerializer,
    SupplierUpdateSerializer,
    SupplierWriteSerializer,
    WarehouseOptionSerializer,
)
from apps.procurement.models import PurchaseInvoice, PurchaseInvoiceLine, Supplier
from apps.procurement.services import (
    PurchaseLineInput,
    cancel_purchase_invoice,
    create_purchase_invoice,
    create_supplier,
    receive_purchase_invoice,
    set_supplier_active,
    update_purchase_invoice,
    update_supplier,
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


def _supplier_queryset(organization_id: UUID) -> QuerySet[Supplier]:
    received_due = Coalesce(
        Sum(
            "purchase_invoices__remaining_usd",
            filter=Q(purchase_invoices__status=PurchaseInvoice.Status.RECEIVED),
        ),
        Decimal("0.0000"),
        output_field=DecimalField(max_digits=18, decimal_places=4),
    )
    return Supplier.objects.filter(organization_id=organization_id).annotate(
        outstanding_usd=ExpressionWrapper(
            F("opening_balance_usd") + received_due,
            output_field=DecimalField(max_digits=18, decimal_places=4),
        )
    )


def _invoice_queryset(organization_id: UUID) -> QuerySet[PurchaseInvoice]:
    return (
        PurchaseInvoice.objects.filter(organization_id=organization_id)
        .select_related(
            "supplier",
            "warehouse",
            "created_by",
            "created_by__user",
            "received_by",
            "received_by__user",
            "cancelled_by",
            "cancelled_by__user",
        )
        .prefetch_related(
            Prefetch(
                "lines",
                queryset=PurchaseInvoiceLine.objects.select_related(
                    "variant",
                    "variant__product",
                ).order_by("sort_order", "id"),
            )
        )
    )


def _line_inputs(raw_lines: list[dict[str, Any]]) -> list[PurchaseLineInput]:
    return [
        PurchaseLineInput(
            variant_id=cast(UUID, item["variant_id"]),
            quantity=cast(Decimal, item["quantity"]),
            unit_cost_usd=cast(Decimal, item["unit_cost_usd"]),
            nearest_expiry_date=item.get("nearest_expiry_date"),
            notes=cast(str, item.get("notes", "")),
            sort_order=cast(int, item.get("sort_order", 0)),
        )
        for item in raw_lines
    ]


class SupplierListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "suppliers.view", "POST": "suppliers.manage"}

    @extend_schema(responses={status.HTTP_200_OK: SupplierSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        suppliers = _supplier_queryset(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            suppliers = suppliers.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(contact_name__icontains=search)
                | Q(phone_number__icontains=search)
                | Q(whatsapp_number__icontains=search)
            )
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            suppliers = suppliers.filter(is_active=active == "true")
        return _paginated_response(
            request=request,
            view=self,
            queryset=suppliers.order_by("name_ar", "id"),
            serializer_class=SupplierSerializer,
        )

    @extend_schema(
        request=SupplierWriteSerializer,
        responses={status.HTTP_201_CREATED: SupplierSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = SupplierWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            supplier = create_supplier(
                organization=self.organization,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                contact_name=cast(str, data.get("contact_name", "")),
                phone_number=cast(str, data.get("phone_number", "")),
                whatsapp_number=cast(str, data.get("whatsapp_number", "")),
                email=cast(str, data.get("email", "")),
                address_ar=cast(str, data.get("address_ar", "")),
                address_en=cast(str, data.get("address_en", "")),
                notes=cast(str, data.get("notes", "")),
                opening_balance_usd=cast(Decimal, data.get("opening_balance_usd", Decimal(0))),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        supplier = _supplier_queryset(self.organization.id).get(id=supplier.id)
        return Response(SupplierSerializer(supplier).data, status=status.HTTP_201_CREATED)


class SupplierDetailView(OrganizationAPIView):
    required_permissions = {"GET": "suppliers.view", "PATCH": "suppliers.manage"}

    def _supplier(self, supplier_id: UUID) -> Supplier:
        return get_object_or_404(
            _supplier_queryset(self.organization.id),
            id=supplier_id,
        )

    @extend_schema(responses={status.HTTP_200_OK: SupplierSerializer})
    def get(self, request: Request, organization_id: UUID, supplier_id: UUID) -> Response:
        del request, organization_id
        return Response(SupplierSerializer(self._supplier(supplier_id)).data)

    @extend_schema(
        request=SupplierUpdateSerializer,
        responses={status.HTTP_200_OK: SupplierSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, supplier_id: UUID) -> Response:
        del organization_id
        supplier = self._supplier(supplier_id)
        serializer = SupplierUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            supplier = update_supplier(
                supplier,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                contact_name=cast(str, data.get("contact_name", "")),
                phone_number=cast(str, data.get("phone_number", "")),
                whatsapp_number=cast(str, data.get("whatsapp_number", "")),
                email=cast(str, data.get("email", "")),
                address_ar=cast(str, data.get("address_ar", "")),
                address_en=cast(str, data.get("address_en", "")),
                notes=cast(str, data.get("notes", "")),
                opening_balance_usd=cast(Decimal, data.get("opening_balance_usd", Decimal(0))),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        supplier = _supplier_queryset(self.organization.id).get(id=supplier.id)
        return Response(SupplierSerializer(supplier).data)


class SupplierStatusView(OrganizationAPIView):
    required_permissions = {"PUT": "suppliers.manage"}

    @extend_schema(
        request=SupplierStatusSerializer,
        responses={status.HTTP_200_OK: SupplierSerializer},
    )
    def put(self, request: Request, organization_id: UUID, supplier_id: UUID) -> Response:
        del organization_id
        supplier = get_object_or_404(
            Supplier,
            organization=self.organization,
            id=supplier_id,
        )
        serializer = SupplierStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            supplier = set_supplier_active(
                supplier,
                is_active=cast(bool, serializer.validated_data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        supplier = _supplier_queryset(self.organization.id).get(id=supplier.id)
        return Response(SupplierSerializer(supplier).data)


class PurchaseInvoiceListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "purchases.view", "POST": "purchases.create"}

    @extend_schema(responses={status.HTTP_200_OK: PurchaseInvoiceSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        invoices = _invoice_queryset(organization_id)
        search = request.query_params.get("search", "").strip()
        if search:
            invoices = invoices.filter(
                Q(supplier_invoice_number__icontains=search)
                | Q(supplier__name_ar__icontains=search)
                | Q(supplier__name_en__icontains=search)
            )
        invoice_status = request.query_params.get("status", "").strip()
        if invoice_status:
            if invoice_status not in PurchaseInvoice.Status.values:
                raise APIValidationError({"status": "Unknown purchase invoice status."})
            invoices = invoices.filter(status=invoice_status)
        supplier_id = request.query_params.get("supplier_id", "").strip()
        if supplier_id:
            try:
                normalized_supplier_id = UUID(supplier_id)
            except ValueError as exc:
                raise APIValidationError({"supplier_id": "Enter a valid UUID."}) from exc
            invoices = invoices.filter(supplier_id=normalized_supplier_id)
        return _paginated_response(
            request=request,
            view=self,
            queryset=invoices.order_by("-invoice_date", "-created_at", "id"),
            serializer_class=PurchaseInvoiceSerializer,
        )

    @extend_schema(
        request=PurchaseInvoiceWriteSerializer,
        responses={status.HTTP_201_CREATED: PurchaseInvoiceSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = PurchaseInvoiceWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        supplier = get_object_or_404(
            Supplier,
            organization=self.organization,
            id=data["supplier_id"],
        )
        warehouse = get_object_or_404(
            Warehouse,
            organization=self.organization,
            id=data["warehouse_id"],
        )
        try:
            invoice = create_purchase_invoice(
                organization=self.organization,
                supplier=supplier,
                warehouse=warehouse,
                supplier_invoice_number=cast(str, data.get("supplier_invoice_number", "")),
                invoice_date=data["invoice_date"],
                lines=_line_inputs(cast(list[dict[str, Any]], data["lines"])),
                discount_usd=cast(Decimal, data.get("discount_usd", Decimal(0))),
                paid_usd=cast(Decimal, data.get("paid_usd", Decimal(0))),
                notes=cast(str, data.get("notes", "")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        invoice = _invoice_queryset(self.organization.id).get(id=invoice.id)
        return Response(
            PurchaseInvoiceSerializer(invoice).data,
            status=status.HTTP_201_CREATED,
        )


class PurchaseInvoiceDetailView(OrganizationAPIView):
    required_permissions = {"GET": "purchases.view", "PATCH": "purchases.update"}

    def _invoice(self, invoice_id: UUID) -> PurchaseInvoice:
        return get_object_or_404(
            _invoice_queryset(self.organization.id),
            id=invoice_id,
        )

    @extend_schema(responses={status.HTTP_200_OK: PurchaseInvoiceSerializer})
    def get(self, request: Request, organization_id: UUID, invoice_id: UUID) -> Response:
        del request, organization_id
        return Response(PurchaseInvoiceSerializer(self._invoice(invoice_id)).data)

    @extend_schema(
        request=PurchaseInvoiceUpdateSerializer,
        responses={status.HTTP_200_OK: PurchaseInvoiceSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, invoice_id: UUID) -> Response:
        del organization_id
        invoice = self._invoice(invoice_id)
        serializer = PurchaseInvoiceUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        supplier = get_object_or_404(
            Supplier,
            organization=self.organization,
            id=data["supplier_id"],
        )
        warehouse = get_object_or_404(
            Warehouse,
            organization=self.organization,
            id=data["warehouse_id"],
        )
        try:
            invoice = update_purchase_invoice(
                invoice,
                supplier=supplier,
                warehouse=warehouse,
                supplier_invoice_number=cast(str, data.get("supplier_invoice_number", "")),
                invoice_date=data["invoice_date"],
                lines=_line_inputs(cast(list[dict[str, Any]], data["lines"])),
                discount_usd=cast(Decimal, data.get("discount_usd", Decimal(0))),
                paid_usd=cast(Decimal, data.get("paid_usd", Decimal(0))),
                notes=cast(str, data.get("notes", "")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        invoice = _invoice_queryset(self.organization.id).get(id=invoice.id)
        return Response(PurchaseInvoiceSerializer(invoice).data)


class PurchaseInvoiceReceiveView(OrganizationAPIView):
    required_permissions = {"POST": "purchases.receive"}

    @extend_schema(
        request=PurchaseReceiveSerializer,
        responses={status.HTTP_200_OK: PurchaseInvoiceSerializer},
    )
    def post(self, request: Request, organization_id: UUID, invoice_id: UUID) -> Response:
        del organization_id
        invoice = get_object_or_404(
            PurchaseInvoice,
            organization=self.organization,
            id=invoice_id,
        )
        serializer = PurchaseReceiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            invoice = receive_purchase_invoice(
                invoice,
                idempotency_key=cast(UUID, serializer.validated_data["idempotency_key"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        invoice = _invoice_queryset(self.organization.id).get(id=invoice.id)
        return Response(PurchaseInvoiceSerializer(invoice).data)


class PurchaseInvoiceCancelView(OrganizationAPIView):
    required_permissions = {"POST": "purchases.cancel"}

    @extend_schema(
        request=PurchaseCancelSerializer,
        responses={status.HTTP_200_OK: PurchaseInvoiceSerializer},
    )
    def post(self, request: Request, organization_id: UUID, invoice_id: UUID) -> Response:
        del organization_id
        invoice = get_object_or_404(
            PurchaseInvoice,
            organization=self.organization,
            id=invoice_id,
        )
        serializer = PurchaseCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            invoice = cancel_purchase_invoice(
                invoice,
                reason=cast(str, serializer.validated_data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        invoice = _invoice_queryset(self.organization.id).get(id=invoice.id)
        return Response(PurchaseInvoiceSerializer(invoice).data)


class PurchaseVariantOptionListView(OrganizationAPIView):
    required_permissions = {"GET": "purchases.view"}

    @extend_schema(responses={status.HTTP_200_OK: PurchaseVariantOptionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        variants = ProductVariant.objects.filter(
            organization_id=organization_id,
            is_active=True,
            product__is_active=True,
        ).select_related("product")
        search = request.query_params.get("search", "").strip()
        if search:
            variants = variants.filter(
                Q(product__name_ar__icontains=search)
                | Q(product__name_en__icontains=search)
                | Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(sku__icontains=search)
                | Q(barcode__icontains=search)
            )
        rows = variants.annotate(
            product_name_ar=F("product__name_ar"),
            product_name_en=F("product__name_en"),
            variant_name_ar=F("name_ar"),
            variant_name_en=F("name_en"),
            current_cost_usd=F("purchase_cost_usd"),
        ).values(
            "id",
            "product_id",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "current_cost_usd",
        )
        return _paginated_response(
            request=request,
            view=self,
            queryset=rows.order_by("product__sort_order", "product__name_ar", "sort_order", "id"),
            serializer_class=PurchaseVariantOptionSerializer,
        )


class ProcurementSummaryView(OrganizationAPIView):
    required_permissions = {"GET": "purchases.view"}

    @extend_schema(responses={status.HTTP_200_OK: ProcurementSummarySerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        invoice_summary = PurchaseInvoice.objects.filter(organization_id=organization_id).aggregate(
            drafts=Count("id", filter=Q(status=PurchaseInvoice.Status.DRAFT)),
            received=Count("id", filter=Q(status=PurchaseInvoice.Status.RECEIVED)),
            outstanding_usd=Coalesce(
                Sum(
                    "remaining_usd",
                    filter=Q(status=PurchaseInvoice.Status.RECEIVED),
                ),
                Decimal("0.0000"),
                output_field=DecimalField(max_digits=18, decimal_places=4),
            ),
        )
        payload = {
            "suppliers": Supplier.objects.filter(
                organization_id=organization_id,
                is_active=True,
            ).count(),
            **invoice_summary,
        }
        return Response(ProcurementSummarySerializer(payload).data)


class PurchaseWarehouseOptionListView(OrganizationAPIView):
    required_permissions = {"GET": "purchases.view"}

    @extend_schema(responses={status.HTTP_200_OK: WarehouseOptionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        warehouses = Warehouse.objects.filter(
            organization_id=organization_id,
            is_active=True,
        ).values("id", "name_ar", "name_en", "code", "is_default")
        return _paginated_response(
            request=request,
            view=self,
            queryset=warehouses.order_by("-is_default", "name_ar", "id"),
            serializer_class=WarehouseOptionSerializer,
        )
