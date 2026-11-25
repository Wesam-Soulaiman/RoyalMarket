from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import OrganizationAPIView
from apps.audit.api.serializers import AuditLogSerializer
from apps.audit.models import AuditLog
from apps.common.pagination import StandardPageNumberPagination


class AuditLogListView(OrganizationAPIView):
    required_permissions = {"GET": "audit.view"}

    @extend_schema(responses={status.HTTP_200_OK: AuditLogSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        logs = AuditLog.objects.filter(organization=self.organization).select_related("actor")

        action = request.query_params.get("action", "").strip().lower()
        if action:
            logs = logs.filter(action=action)
        resource_type = request.query_params.get("resource_type", "").strip().lower()
        if resource_type:
            logs = logs.filter(resource_type=resource_type)
        resource_id = request.query_params.get("resource_id", "").strip()
        if resource_id:
            logs = logs.filter(resource_id=resource_id)
        actor_id = request.query_params.get("actor_id", "").strip()
        if actor_id:
            try:
                actor_uuid = UUID(actor_id)
            except ValueError as exc:
                raise ValidationError({"actor_id": "Enter a valid UUID."}) from exc
            logs = logs.filter(actor_id=actor_uuid)

        paginator = StandardPageNumberPagination()
        page = paginator.paginate_queryset(
            logs.order_by("-created_at", "id"),
            request,
            view=self,
        )
        return paginator.get_paginated_response(AuditLogSerializer(page, many=True).data)
