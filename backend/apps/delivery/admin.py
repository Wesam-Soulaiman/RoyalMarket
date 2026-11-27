from django.contrib import admin

from apps.delivery.models import DeliveryAssignment


@admin.register(DeliveryAssignment)
class DeliveryAssignmentAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("order", "driver", "status", "amount_due_syp", "assigned_at")
    list_filter = ("organization", "status", "driver")
    search_fields = (
        "order__order_number",
        "order__customer_name",
        "order__customer_phone",
        "driver__employee_code",
    )
    readonly_fields = tuple(field.name for field in DeliveryAssignment._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False
