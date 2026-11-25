from datetime import date
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q, QuerySet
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
from apps.access_control.api.serializers import (
    AssignEmployeeRoleSerializer,
    EmployeeCreateSerializer,
    EmployeeRoleSerializer,
    EmployeeSerializer,
    EmployeeStatusSerializer,
    EmployeeUpdateSerializer,
    PermissionSerializer,
    RoleCopySerializer,
    RolePermissionWriteSerializer,
    RoleSerializer,
    RoleStatusSerializer,
    RoleUpdateSerializer,
    RoleWriteSerializer,
)
from apps.access_control.models import EmployeeRole, Permission, Role
from apps.access_control.services import (
    activate_role,
    assign_role,
    copy_role,
    create_role,
    deactivate_role,
    revoke_role_assignment,
    set_role_permissions,
    update_role,
)
from apps.accounts.models import EmployeeProfile
from apps.accounts.services.profiles import (
    create_employee_account,
    set_employee_active,
    update_employee_profile,
)
from apps.common.pagination import StandardPageNumberPagination
from apps.organizations.models import Branch


def _paginated_response(
    *,
    request: Request,
    view: OrganizationAPIView,
    queryset: QuerySet[Any],
    serializer_class: type[Any],
) -> Response:
    paginator = StandardPageNumberPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    serializer = serializer_class(page, many=True)
    return paginator.get_paginated_response(serializer.data)


class PermissionListView(OrganizationAPIView):
    required_permissions = {"GET": "roles.view"}

    @extend_schema(responses={status.HTTP_200_OK: PermissionSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        permissions = Permission.objects.filter(is_active=True)
        module = request.query_params.get("module", "").strip().lower()
        if module:
            permissions = permissions.filter(code__startswith=f"{module}.")
        return _paginated_response(
            request=request,
            view=self,
            queryset=permissions.order_by("code", "id"),
            serializer_class=PermissionSerializer,
        )


class RoleListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "roles.view", "POST": "roles.manage"}

    @extend_schema(responses={status.HTTP_200_OK: RoleSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        roles = Role.objects.filter(organization=self.organization).prefetch_related(
            "role_permissions__permission"
        )
        search = request.query_params.get("search", "").strip()
        if search:
            roles = roles.filter(Q(name_ar__icontains=search) | Q(name_en__icontains=search))
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            roles = roles.filter(is_active=active == "true")
        return _paginated_response(
            request=request,
            view=self,
            queryset=roles.order_by("name_ar", "id"),
            serializer_class=RoleSerializer,
        )

    @extend_schema(
        request=RoleWriteSerializer,
        responses={status.HTTP_201_CREATED: RoleSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = RoleWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            role = create_role(
                organization=self.organization,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                description_ar=cast(str, data.get("description_ar", "")),
                description_en=cast(str, data.get("description_en", "")),
                permission_codes=cast(list[str], data.get("permission_codes", [])),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(RoleSerializer(role).data, status=status.HTTP_201_CREATED)


class RoleDetailView(OrganizationAPIView):
    required_permissions = {
        "GET": "roles.view",
        "PATCH": "roles.manage",
        "DELETE": "roles.manage",
    }

    def _role(self, role_id: UUID) -> Role:
        return get_object_or_404(
            Role.objects.prefetch_related("role_permissions__permission"),
            id=role_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: RoleSerializer})
    def get(self, request: Request, organization_id: UUID, role_id: UUID) -> Response:
        del request, organization_id
        return Response(RoleSerializer(self._role(role_id)).data)

    @extend_schema(
        request=RoleUpdateSerializer,
        responses={status.HTTP_200_OK: RoleSerializer},
    )
    def patch(self, request: Request, organization_id: UUID, role_id: UUID) -> Response:
        del organization_id
        role = self._role(role_id)
        serializer = RoleUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            role = update_role(
                role,
                name_ar=cast(str, data.get("name_ar", role.name_ar)),
                name_en=cast(str, data.get("name_en", role.name_en)),
                description_ar=cast(
                    str,
                    data.get("description_ar", role.description_ar),
                ),
                description_en=cast(
                    str,
                    data.get("description_en", role.description_en),
                ),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(RoleSerializer(role).data)

    @extend_schema(request=None, responses={status.HTTP_204_NO_CONTENT: None})
    def delete(self, request: Request, organization_id: UUID, role_id: UUID) -> Response:
        del organization_id
        try:
            deactivate_role(
                self._role(role_id),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RolePermissionsView(OrganizationAPIView):
    required_permissions = {"PUT": "roles.manage"}

    @extend_schema(
        request=RolePermissionWriteSerializer,
        responses={status.HTTP_200_OK: RoleSerializer},
    )
    def put(self, request: Request, organization_id: UUID, role_id: UUID) -> Response:
        del organization_id
        role = get_object_or_404(Role, id=role_id, organization=self.organization)
        serializer = RolePermissionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            set_role_permissions(
                role,
                cast(list[str], serializer.validated_data["permission_codes"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        role = Role.objects.prefetch_related("role_permissions__permission").get(pk=role.pk)
        return Response(RoleSerializer(role).data)


class RoleStatusView(OrganizationAPIView):
    required_permissions = {"PUT": "roles.manage"}

    @extend_schema(
        request=RoleStatusSerializer,
        responses={status.HTTP_200_OK: RoleSerializer},
    )
    def put(self, request: Request, organization_id: UUID, role_id: UUID) -> Response:
        del organization_id
        role = get_object_or_404(Role, id=role_id, organization=self.organization)
        serializer = RoleStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            if serializer.validated_data["is_active"]:
                role = activate_role(
                    role,
                    performed_by=self.employee_profile,
                    audit_context=audit_context_from_request(request),
                )
            else:
                role = deactivate_role(
                    role,
                    performed_by=self.employee_profile,
                    audit_context=audit_context_from_request(request),
                )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(RoleSerializer(role).data)


class RoleCopyView(OrganizationAPIView):
    required_permissions = {"POST": "roles.manage"}

    @extend_schema(
        request=RoleCopySerializer,
        responses={status.HTTP_201_CREATED: RoleSerializer},
    )
    def post(self, request: Request, organization_id: UUID, role_id: UUID) -> Response:
        del organization_id
        source_role = get_object_or_404(
            Role,
            id=role_id,
            organization=self.organization,
        )
        serializer = RoleCopySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            role = copy_role(
                source_role,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                description_ar=cast(str | None, data.get("description_ar")),
                description_en=cast(str | None, data.get("description_en")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(RoleSerializer(role).data, status=status.HTTP_201_CREATED)


class EmployeeListView(OrganizationAPIView):
    required_permissions = {"GET": "employees.view", "POST": "employees.manage"}

    @extend_schema(responses={status.HTTP_200_OK: EmployeeSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        employees = EmployeeProfile.objects.filter(organization=self.organization).select_related(
            "user", "branch"
        )
        search = request.query_params.get("search", "").strip()
        if search:
            employees = employees.filter(
                Q(employee_code__icontains=search)
                | Q(user__full_name__icontains=search)
                | Q(user__phone_number__icontains=search)
            )
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            employees = employees.filter(is_active=active == "true")
        return _paginated_response(
            request=request,
            view=self,
            queryset=employees.order_by("employee_code", "id"),
            serializer_class=EmployeeSerializer,
        )

    @extend_schema(
        request=EmployeeCreateSerializer,
        responses={status.HTTP_201_CREATED: EmployeeSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = EmployeeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        branch_id = data.get("branch_id")
        if branch_id is None:
            branch = get_object_or_404(
                Branch,
                organization=self.organization,
                is_default=True,
                is_active=True,
            )
        else:
            branch = get_object_or_404(
                Branch,
                id=branch_id,
                organization=self.organization,
                is_active=True,
            )
        try:
            employee = create_employee_account(
                phone_number=cast(str, data["phone_number"]),
                full_name=cast(str, data["full_name"]),
                organization=self.organization,
                employee_code=cast(str, data["employee_code"]),
                branch=branch,
                job_title_ar=cast(str, data.get("job_title_ar", "")),
                job_title_en=cast(str, data.get("job_title_en", "")),
                hired_at=cast(date | None, data.get("hired_at")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            EmployeeSerializer(employee).data,
            status=status.HTTP_201_CREATED,
        )


class EmployeeDetailView(OrganizationAPIView):
    required_permissions = {"GET": "employees.view", "PATCH": "employees.manage"}

    def _employee(self, employee_id: UUID) -> EmployeeProfile:
        return get_object_or_404(
            EmployeeProfile.objects.select_related("user", "branch"),
            id=employee_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: EmployeeSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        employee_id: UUID,
    ) -> Response:
        del request, organization_id
        return Response(EmployeeSerializer(self._employee(employee_id)).data)

    @extend_schema(
        request=EmployeeUpdateSerializer,
        responses={status.HTTP_200_OK: EmployeeSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        employee_id: UUID,
    ) -> Response:
        del organization_id
        employee = self._employee(employee_id)
        serializer = EmployeeUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if "branch_id" not in data:
            branch = employee.branch
        elif data["branch_id"] is None:
            branch = None
        else:
            branch = get_object_or_404(
                Branch,
                id=data["branch_id"],
                organization=self.organization,
                is_active=True,
            )
        try:
            employee = update_employee_profile(
                employee,
                employee_code=cast(
                    str,
                    data.get("employee_code", employee.employee_code),
                ),
                branch=branch,
                job_title_ar=cast(
                    str,
                    data.get("job_title_ar", employee.job_title_ar),
                ),
                job_title_en=cast(
                    str,
                    data.get("job_title_en", employee.job_title_en),
                ),
                hired_at=cast(date | None, data.get("hired_at", employee.hired_at)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(EmployeeSerializer(employee).data)


class EmployeeStatusView(OrganizationAPIView):
    required_permissions = {"PUT": "employees.manage"}

    @extend_schema(
        request=EmployeeStatusSerializer,
        responses={status.HTTP_200_OK: EmployeeSerializer},
    )
    def put(
        self,
        request: Request,
        organization_id: UUID,
        employee_id: UUID,
    ) -> Response:
        del organization_id
        employee = get_object_or_404(
            EmployeeProfile,
            id=employee_id,
            organization=self.organization,
        )
        serializer = EmployeeStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            employee = set_employee_active(
                employee,
                is_active=cast(bool, serializer.validated_data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        employee = EmployeeProfile.objects.select_related("user", "branch").get(pk=employee.pk)
        return Response(EmployeeSerializer(employee).data)


class EmployeeRoleListCreateView(OrganizationAPIView):
    required_permissions = {
        "GET": "employees.view",
        "POST": "employees.assign_roles",
    }

    def _employee(self, employee_id: UUID) -> EmployeeProfile:
        return get_object_or_404(
            EmployeeProfile,
            id=employee_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: EmployeeRoleSerializer(many=True)})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        employee_id: UUID,
    ) -> Response:
        del organization_id
        assignments = EmployeeRole.objects.filter(
            organization=self.organization,
            employee=self._employee(employee_id),
        ).select_related("role", "assigned_by")
        return _paginated_response(
            request=request,
            view=self,
            queryset=assignments.order_by("role__name_ar", "id"),
            serializer_class=EmployeeRoleSerializer,
        )

    @extend_schema(
        request=AssignEmployeeRoleSerializer,
        responses={status.HTTP_201_CREATED: EmployeeRoleSerializer},
    )
    def post(
        self,
        request: Request,
        organization_id: UUID,
        employee_id: UUID,
    ) -> Response:
        del organization_id
        employee = self._employee(employee_id)
        serializer = AssignEmployeeRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = get_object_or_404(
            Role,
            id=serializer.validated_data["role_id"],
            organization=self.organization,
        )
        try:
            assignment = assign_role(
                employee=employee,
                role=role,
                expires_at=serializer.validated_data.get("expires_at"),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            EmployeeRoleSerializer(assignment).data,
            status=status.HTTP_201_CREATED,
        )


class EmployeeRoleDetailView(OrganizationAPIView):
    required_permissions = {"DELETE": "employees.assign_roles"}

    @extend_schema(request=None, responses={status.HTTP_204_NO_CONTENT: None})
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        employee_id: UUID,
        assignment_id: UUID,
    ) -> Response:
        del organization_id
        assignment = get_object_or_404(
            EmployeeRole,
            id=assignment_id,
            organization=self.organization,
            employee_id=employee_id,
        )
        try:
            revoke_role_assignment(
                assignment,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)
