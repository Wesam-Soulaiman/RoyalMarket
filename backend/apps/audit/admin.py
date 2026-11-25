from django.contrib import admin

from apps.audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "created_at",
        "action",
        "resource_type",
        "resource_id",
        "actor_employee_code",
        "organization",
        "source",
    )
    list_filter = ("organization", "source", "action", "resource_type")
    search_fields = (
        "action",
        "resource_type",
        "resource_id",
        "actor_employee_code",
        "request_id",
    )
    date_hierarchy = "created_at"
    ordering = ("-created_at", "id")
    readonly_fields = (
        "id",
        "organization",
        "actor",
        "actor_employee_code",
        "action",
        "resource_type",
        "resource_id",
        "old_values",
        "new_values",
        "metadata",
        "source",
        "request_id",
        "ip_address",
        "user_agent",
        "created_at",
    )

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False
