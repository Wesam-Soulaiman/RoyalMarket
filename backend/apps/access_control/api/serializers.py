from typing import Any

from rest_framework import serializers

from apps.access_control.models import EmployeeRole, Permission, Role
from apps.accounts.models import EmployeeProfile


class PermissionSerializer(serializers.ModelSerializer[Permission]):
    module = serializers.CharField(read_only=True)

    class Meta:
        model = Permission
        fields = ("id", "code", "module", "name_ar", "name_en")
        read_only_fields = fields


class RoleSerializer(serializers.ModelSerializer[Role]):
    permission_codes = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = (
            "id",
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "is_active",
            "permission_codes",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_permission_codes(self, role: Role) -> list[str]:
        return sorted(
            role_permission.permission.code for role_permission in role.role_permissions.all()
        )


class RoleWriteSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    permission_codes = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
    )


class RoleUpdateSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(max_length=150, required=False)
    name_en = serializers.CharField(max_length=150, required=False)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)


class RolePermissionWriteSerializer(serializers.Serializer[Any]):
    permission_codes = serializers.ListField(
        child=serializers.CharField(max_length=100),
        allow_empty=True,
    )


class RoleStatusSerializer(serializers.Serializer[Any]):
    is_active = serializers.BooleanField()


class EmployeeSerializer(serializers.ModelSerializer[EmployeeProfile]):
    phone_number = serializers.CharField(source="user.phone_number", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    branch_name_ar = serializers.CharField(source="branch.name_ar", read_only=True)

    class Meta:
        model = EmployeeProfile
        fields = (
            "id",
            "employee_code",
            "phone_number",
            "full_name",
            "branch",
            "branch_name_ar",
            "job_title_ar",
            "job_title_en",
            "is_active",
            "hired_at",
            "created_at",
        )
        read_only_fields = fields


class EmployeeRoleSerializer(serializers.ModelSerializer[EmployeeRole]):
    role_name_ar = serializers.CharField(source="role.name_ar", read_only=True)
    role_name_en = serializers.CharField(source="role.name_en", read_only=True)
    assigned_by_phone = serializers.CharField(
        source="assigned_by.phone_number",
        read_only=True,
    )

    class Meta:
        model = EmployeeRole
        fields = (
            "id",
            "employee",
            "role",
            "role_name_ar",
            "role_name_en",
            "assigned_by_phone",
            "is_active",
            "expires_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AssignEmployeeRoleSerializer(serializers.Serializer[Any]):
    role_id = serializers.UUIDField()
    expires_at = serializers.DateTimeField(required=False, allow_null=True)
