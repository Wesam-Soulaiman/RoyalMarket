from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import DecimalField, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import (
    OrganizationAPIView,
    audit_context_from_request,
    raise_api_validation_error,
)
from apps.access_control.services import employee_has_permission
from apps.accounts.models import EmployeeProfile
from apps.common.pagination import StandardPageNumberPagination
from apps.delivery.api.serializers import (
    DeliveryAssignmentSerializer,
    DeliveryAssignSerializer,
    DeliveryCompleteSerializer,
    DeliveryDriverSerializer,
    DeliveryFailSerializer,
    DeliveryOrderSerializer,
    DeliverySummarySerializer,
)
from apps.delivery.models import DeliveryAssignment
from apps.delivery.services import (
    assign_order_delivery,
    complete_delivery,
    eligible_delivery_drivers,
    fail_delivery,
    start_delivery,
)
from apps.orders.models import Order


def _assignment_queryset(organization_id: UUID) -> QuerySet[DeliveryAssignment]:
    return DeliveryAssignment.objects.filter(organization_id=organization_id).select_related(
        "order",
        "driver",
        "driver__user",
        "driver__branch",
        "assigned_by",
        "started_by",
        "completed_by",
        "failed_by",
    )


def _paginate(
    request: Request,
    view: OrganizationAPIView,
    queryset: QuerySet[Any] | list[Any],
    serializer_class: type[Any],
) -> Response:
    paginator = StandardPageNumberPagination()
    page = paginator.paginate_queryset(cast(QuerySet[Any], queryset), request, view=view)
    return paginator.get_paginated_response(serializer_class(page, many=True).data)


def _filter_assignments(
    queryset: QuerySet[DeliveryAssignment],
    request: Request,
) -> QuerySet[DeliveryAssignment]:
    delivery_status = request.query_params.get("status", "").strip()
    if delivery_status:
        if delivery_status not in DeliveryAssignment.Status.values:
            raise APIValidationError({"status": "Unknown delivery status."})
        queryset = queryset.filter(status=delivery_status)
    search = request.query_params.get("search", "").strip()
    if search:
        queryset = queryset.filter(
            Q(order__order_number__icontains=search)
            | Q(order__customer_name__icontains=search)
            | Q(order__customer_phone__icontains=search)
            | Q(driver__employee_code__icontains=search)
            | Q(driver__user__full_name__icontains=search)
        )
    return queryset


class DeliveryAssignmentListCreateView(OrganizationAPIView):
    required_permissions = {
        "GET": "orders.assign_delivery",
        "POST": "orders.assign_delivery",
    }

    @extend_schema(responses={status.HTTP_200_OK: DeliveryAssignmentSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        assignments = _filter_assignments(_assignment_queryset(organization_id), request)
        driver_id = request.query_params.get("driver_id", "").strip()
        if driver_id:
            try:
                assignments = assignments.filter(driver_id=UUID(driver_id))
            except ValueError as exc:
                raise APIValidationError({"driver_id": "Enter a valid driver ID."}) from exc
        return _paginate(request, self, assignments, DeliveryAssignmentSerializer)

    @extend_schema(
        request=DeliveryAssignSerializer,
        responses={status.HTTP_201_CREATED: DeliveryAssignmentSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        serializer = DeliveryAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        order = get_object_or_404(
            Order,
            organization_id=organization_id,
            id=data["order_id"],
        )
        driver = get_object_or_404(
            EmployeeProfile.objects.select_related("user"),
            organization_id=organization_id,
            id=data["driver_id"],
        )
        existed = DeliveryAssignment.objects.filter(order=order).exists()
        try:
            assignment = assign_order_delivery(
                order,
                driver=driver,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        assignment = _assignment_queryset(organization_id).get(pk=assignment.pk)
        return Response(
            DeliveryAssignmentSerializer(assignment).data,
            status=status.HTTP_200_OK if existed else status.HTTP_201_CREATED,
        )


class DeliveryMyAssignmentsView(OrganizationAPIView):
    required_permissions = {"GET": "delivery.view_assigned"}

    @extend_schema(responses={status.HTTP_200_OK: DeliveryAssignmentSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        assignments = _filter_assignments(
            _assignment_queryset(organization_id).filter(driver=self.employee_profile),
            request,
        )
        return _paginate(request, self, assignments, DeliveryAssignmentSerializer)


class DeliveryReadyOrdersView(OrganizationAPIView):
    required_permissions = {"GET": "orders.assign_delivery"}

    @extend_schema(responses={status.HTTP_200_OK: DeliveryOrderSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        orders = (
            Order.objects.filter(
                organization_id=organization_id,
                status=Order.Status.READY,
                delivery_assignment__isnull=True,
            )
            .select_related("invoice")
            .order_by("ready_at", "id")
        )
        return _paginate(request, self, orders, DeliveryOrderSerializer)


class DeliveryDriverListView(OrganizationAPIView):
    required_permissions = {"GET": "orders.assign_delivery"}

    @extend_schema(responses={status.HTTP_200_OK: DeliveryDriverSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        drivers = eligible_delivery_drivers(self.organization.id)
        search = request.query_params.get("search", "").strip().lower()
        if search:
            drivers = [
                driver
                for driver in drivers
                if search in driver.employee_code.lower()
                or search in driver.user.full_name.lower()
                or search in driver.user.phone_number.lower()
            ]
        return _paginate(request, self, drivers, DeliveryDriverSerializer)


class DeliveryStartView(OrganizationAPIView):
    required_permissions = {"POST": "delivery.update_status"}

    @extend_schema(request=None, responses={status.HTTP_200_OK: DeliveryAssignmentSerializer})
    def post(self, request: Request, organization_id: UUID, assignment_id: UUID) -> Response:
        assignment = get_object_or_404(
            _assignment_queryset(organization_id),
            id=assignment_id,
        )
        try:
            assignment = start_delivery(
                assignment,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        assignment = _assignment_queryset(organization_id).get(pk=assignment.pk)
        return Response(DeliveryAssignmentSerializer(assignment).data)


class DeliveryCompleteView(OrganizationAPIView):
    required_permissions = {"POST": "delivery.update_status"}

    @extend_schema(
        request=DeliveryCompleteSerializer,
        responses={status.HTTP_200_OK: DeliveryAssignmentSerializer},
    )
    def post(self, request: Request, organization_id: UUID, assignment_id: UUID) -> Response:
        if not employee_has_permission(self.employee_profile, "delivery.collect"):
            raise PermissionDenied("Recording collection requires delivery.collect.")
        serializer = DeliveryCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = get_object_or_404(
            _assignment_queryset(organization_id),
            id=assignment_id,
        )
        try:
            assignment = complete_delivery(
                assignment,
                collected_amount_syp=cast(
                    Decimal,
                    serializer.validated_data["collected_amount_syp"],
                ),
                collection_note=cast(
                    str,
                    serializer.validated_data.get("collection_note", ""),
                ),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        assignment = _assignment_queryset(organization_id).get(pk=assignment.pk)
        return Response(DeliveryAssignmentSerializer(assignment).data)


class DeliveryFailView(OrganizationAPIView):
    required_permissions = {"POST": "delivery.update_status"}

    @extend_schema(
        request=DeliveryFailSerializer,
        responses={status.HTTP_200_OK: DeliveryAssignmentSerializer},
    )
    def post(self, request: Request, organization_id: UUID, assignment_id: UUID) -> Response:
        serializer = DeliveryFailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = get_object_or_404(
            _assignment_queryset(organization_id),
            id=assignment_id,
        )
        try:
            assignment = fail_delivery(
                assignment,
                reason=cast(str, serializer.validated_data["reason"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        assignment = _assignment_queryset(organization_id).get(pk=assignment.pk)
        return Response(DeliveryAssignmentSerializer(assignment).data)


class DeliverySummaryView(OrganizationAPIView):
    required_permissions = {"GET": "orders.assign_delivery"}

    @extend_schema(responses={status.HTTP_200_OK: DeliverySummarySerializer})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del request
        assignments = DeliveryAssignment.objects.filter(organization_id=organization_id)
        delivered_today = assignments.filter(
            status=DeliveryAssignment.Status.DELIVERED,
            completed_at__date=timezone.localdate(),
        )
        data = {
            "ready_unassigned": Order.objects.filter(
                organization_id=organization_id,
                status=Order.Status.READY,
                delivery_assignment__isnull=True,
            ).count(),
            "assigned": assignments.filter(status=DeliveryAssignment.Status.ASSIGNED).count(),
            "out_for_delivery": assignments.filter(
                status=DeliveryAssignment.Status.OUT_FOR_DELIVERY
            ).count(),
            "failed": assignments.filter(status=DeliveryAssignment.Status.FAILED).count(),
            "delivered_today": delivered_today.count(),
            "collected_today_syp": delivered_today.aggregate(
                total=Coalesce(
                    Sum("collected_amount_syp"),
                    Value(Decimal("0.00")),
                    output_field=DecimalField(max_digits=18, decimal_places=2),
                )
            )["total"],
        }
        return Response(DeliverySummarySerializer(data).data)
