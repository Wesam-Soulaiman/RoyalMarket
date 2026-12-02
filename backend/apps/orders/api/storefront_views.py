from decimal import Decimal
from typing import cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access_control.api.base import audit_context_from_request, raise_api_validation_error
from apps.accounts.models import CustomerProfile, User
from apps.common.pagination import StandardPageNumberPagination
from apps.orders.api.serializers import (
    CustomerAddressSerializer,
    CustomerAddressWriteSerializer,
)
from apps.orders.api.storefront_serializers import (
    StorefrontCheckoutSerializer,
    StorefrontDeliveryZoneSerializer,
    StorefrontOrderSerializer,
)
from apps.orders.models import CustomerAddress, DeliveryZone, Order
from apps.orders.services import OrderLineInput, create_order, upsert_customer_address
from apps.organizations.models import Organization, Warehouse


def _organization(organization_slug: str) -> Organization:
    return get_object_or_404(
        Organization,
        slug=organization_slug.strip().lower(),
        is_active=True,
    )


def _customer(request: Request, organization: Organization) -> CustomerProfile:
    return get_object_or_404(
        CustomerProfile.objects.select_related("user", "organization"),
        organization=organization,
        user=cast(User, request.user),
        is_active=True,
        user__is_active=True,
    )


def _order_queryset(
    organization: Organization,
    customer: CustomerProfile,
) -> QuerySet[Order]:
    return (
        Order.objects.filter(organization=organization, customer=customer)
        .select_related("invoice")
        .prefetch_related("lines", "status_events", "discounts")
        .order_by("-created_at", "id")
    )


class StorefrontDeliveryZoneListView(APIView):
    authentication_classes: list[type] = []
    permission_classes = [AllowAny]

    @extend_schema(responses={status.HTTP_200_OK: StorefrontDeliveryZoneSerializer(many=True)})
    def get(self, request: Request, organization_slug: str) -> Response:
        del request
        organization = _organization(organization_slug)
        zones = DeliveryZone.objects.filter(
            organization=organization,
            is_active=True,
        ).order_by("sort_order", "name_ar", "id")
        return Response(StorefrontDeliveryZoneSerializer(zones, many=True).data)


class StorefrontCustomerAddressView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={status.HTTP_200_OK: CustomerAddressSerializer})
    def get(self, request: Request, organization_slug: str) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        address = (
            CustomerAddress.objects.filter(
                organization=organization,
                customer=customer,
                is_active=True,
            )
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
    def put(self, request: Request, organization_slug: str) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        serializer = CustomerAddressWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        zone = get_object_or_404(
            DeliveryZone,
            organization=organization,
            id=data["delivery_zone_id"],
            is_active=True,
        )
        try:
            address = upsert_customer_address(
                customer=customer,
                delivery_zone=zone,
                latitude=cast(Decimal, data["latitude"]),
                longitude=cast(Decimal, data["longitude"]),
                description=cast(str, data["description"]),
                floor_or_landmark=cast(str, data.get("floor_or_landmark", "")),
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        address = CustomerAddress.objects.select_related("delivery_zone").get(pk=address.pk)
        return Response(CustomerAddressSerializer(address).data)


class StorefrontOrderListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={status.HTTP_200_OK: StorefrontOrderSerializer(many=True)})
    def get(self, request: Request, organization_slug: str) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(
            _order_queryset(organization, customer),
            request,
            view=self,
        )
        return paginator.get_paginated_response(StorefrontOrderSerializer(page, many=True).data)

    @extend_schema(
        request=StorefrontCheckoutSerializer,
        responses={
            status.HTTP_200_OK: StorefrontOrderSerializer,
            status.HTTP_201_CREATED: StorefrontOrderSerializer,
        },
    )
    def post(self, request: Request, organization_slug: str) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        serializer = StorefrontCheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        idempotency_key = cast(UUID, data["idempotency_key"])

        existing_for_organization = Order.objects.filter(
            organization=organization,
            idempotency_key=idempotency_key,
        ).first()
        if existing_for_organization is not None:
            if existing_for_organization.customer_id != customer.id:
                return Response(
                    {
                        "code": "idempotency_key_conflict",
                        "detail": "This checkout key belongs to another customer.",
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            existing = _order_queryset(organization, customer).get(pk=existing_for_organization.pk)
            return Response(StorefrontOrderSerializer(existing).data)

        warehouse = get_object_or_404(
            Warehouse.objects.select_related("branch"),
            organization=organization,
            branch__is_default=True,
            branch__is_active=True,
            is_default=True,
            is_active=True,
        )
        lines = [
            OrderLineInput(
                variant_id=cast(UUID, line["variant_id"]),
                quantity=cast(Decimal, line["quantity"]),
            )
            for line in data["lines"]
        ]
        try:
            order = create_order(
                organization=organization,
                branch=warehouse.branch,
                warehouse=warehouse,
                customer=customer,
                lines=lines,
                idempotency_key=idempotency_key,
                notes=cast(str, data.get("notes", "")),
                coupon_code=cast(str, data.get("coupon_code", "")),
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        order = _order_queryset(organization, customer).get(pk=order.pk)
        return Response(
            StorefrontOrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )


class StorefrontOrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={status.HTTP_200_OK: StorefrontOrderSerializer})
    def get(
        self,
        request: Request,
        organization_slug: str,
        order_id: UUID,
    ) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        order = get_object_or_404(
            _order_queryset(organization, customer),
            pk=order_id,
        )
        return Response(StorefrontOrderSerializer(order).data)
