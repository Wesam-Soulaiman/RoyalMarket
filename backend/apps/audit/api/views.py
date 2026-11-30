from uuid import UUID

from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import OrganizationAPIView
from apps.audit.api.serializers import AuditLogFilterSerializer, AuditLogSerializer
from apps.audit.models import AuditLog
from apps.common.pagination import StandardPageNumberPagination


class AuditLogListView(OrganizationAPIView):
    required_permissions = {"GET": "audit.view"}

    @extend_schema(
        parameters=[AuditLogFilterSerializer],
        responses={status.HTTP_200_OK: AuditLogSerializer(many=True)},
    )
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        filters = AuditLogFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        logs = AuditLog.objects.filter(organization=self.organization).select_related(
            "actor__user"
        )

        search = str(values.get("search", "")).strip()
        if search:
            logs = logs.filter(
                Q(action__icontains=search)
                | Q(resource_type__icontains=search)
                | Q(resource_id__icontains=search)
                | Q(actor_employee_code__icontains=search)
                | Q(actor__user__full_name__icontains=search)
            )
        action = str(values.get("action", ""))
        if action:
            logs = logs.filter(action=action)
        resource_type = str(values.get("resource_type", ""))
        if resource_type:
            logs = logs.filter(resource_type=resource_type)
        resource_id = str(values.get("resource_id", "")).strip()
        if resource_id:
            logs = logs.filter(resource_id=resource_id)
        if actor_id := values.get("actor_id"):
            logs = logs.filter(actor_id=actor_id)
        if event_source := values.get("event_source"):
            logs = logs.filter(source=event_source)
        if created_from := values.get("created_from"):
            logs = logs.filter(created_at__gte=created_from)
        if created_to := values.get("created_to"):
            logs = logs.filter(created_at__lte=created_to)

        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(
            logs.order_by("-created_at", "id"),
            request,
            view=self,
        )
        return paginator.get_paginated_response(AuditLogSerializer(page, many=True).data)
