from collections.abc import Mapping
from typing import Any, ClassVar, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError as DrfValidationError
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.access_control.services import employee_has_permission
from apps.accounts.models import EmployeeProfile, User
from apps.audit.models import AuditLog
from apps.audit.services import AuditContext
from apps.organizations.models import Organization


class HasOrganizationPermission(BasePermission):
    message = "You do not have permission to access this organization resource."

    def has_permission(self, request: Request, view: APIView) -> bool:
        organization_id = view.kwargs.get("organization_id")
        if organization_id is None:
            return False

        user = cast(User, request.user)
        employee = (
            EmployeeProfile.objects.select_related("organization", "user")
            .filter(
                organization_id=organization_id,
                organization__is_active=True,
                user=user,
                user__is_active=True,
                is_active=True,
            )
            .first()
        )
        if employee is None:
            return False

        organization_view = cast(OrganizationAPIView, view)
        organization_view.employee_profile = employee
        organization_view.organization = employee.organization
        if request.method is None:
            return False
        required_permission = organization_view.get_required_permission(request.method)
        if required_permission is None:
            return False
        return employee_has_permission(employee, required_permission)


class OrganizationAPIView(APIView):
    permission_classes = [IsAuthenticated, HasOrganizationPermission]
    required_permissions: ClassVar[Mapping[str, str]] = {}
    employee_profile: EmployeeProfile
    organization: Organization

    def get_required_permission(self, method: str) -> str | None:
        return self.required_permissions.get(method.upper())


def audit_context_from_request(request: Request) -> AuditContext:
    raw_request_id = getattr(request, "request_id", None)
    request_id: UUID | None = None
    if raw_request_id is not None:
        try:
            request_id = UUID(str(raw_request_id))
        except ValueError:
            request_id = None
    raw_ip_address = request.META.get("REMOTE_ADDR")
    return AuditContext(
        source=AuditLog.Source.API,
        request_id=request_id,
        ip_address=str(raw_ip_address) if raw_ip_address else None,
        user_agent=str(request.META.get("HTTP_USER_AGENT", ""))[:500],
    )


def raise_api_validation_error(exc: DjangoValidationError) -> None:
    if hasattr(exc, "message_dict"):
        detail: Any = exc.message_dict
    else:
        detail = {"non_field_errors": exc.messages}
    raise DrfValidationError(detail) from exc
