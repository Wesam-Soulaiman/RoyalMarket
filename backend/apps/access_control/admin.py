from django.contrib import admin

from apps.access_control.models import EmployeeRole, Permission, Role, RolePermission


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("code", "name_ar", "name_en", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name_ar", "name_en")
    ordering = ("code",)
    readonly_fields = (
        "id",
        "code",
        "name_ar",
        "name_en",
        "description_ar",
        "description_en",
        "is_active",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "name_en", "organization", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name_ar", "name_en", "organization__name_ar")
    readonly_fields = ("id", "organization", "is_active", "created_at", "updated_at")

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("role", "permission", "organization", "created_at")
    list_filter = ("organization", "permission")
    search_fields = ("role__name_ar", "role__name_en", "permission__code")
    readonly_fields = (
        "id",
        "organization",
        "role",
        "permission",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(EmployeeRole)
class EmployeeRoleAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("employee", "role", "organization", "is_active", "expires_at")
    list_filter = ("organization", "role", "is_active")
    search_fields = (
        "employee__employee_code",
        "employee__user__phone_number",
        "role__name_ar",
        "role__name_en",
    )
    readonly_fields = (
        "id",
        "organization",
        "employee",
        "role",
        "assigned_by",
        "is_active",
        "expires_at",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False
