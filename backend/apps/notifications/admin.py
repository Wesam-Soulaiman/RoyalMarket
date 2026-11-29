from django.contrib import admin

from apps.notifications.models import PushDelivery, PushDevice, PushNotification


class ReadOnlyAdminMixin:
    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(PushDevice)
class PushDeviceAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("customer", "platform", "language", "is_active", "last_seen_at")
    list_filter = ("organization", "platform", "language", "is_active")
    search_fields = ("customer__user__phone_number", "installation_id")
    readonly_fields = tuple(field.name for field in PushDevice._meta.fields)


@admin.register(PushNotification)
class PushNotificationAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("kind", "customer", "status", "success_count", "failure_count", "created_at")
    list_filter = ("organization", "kind", "status")
    search_fields = ("event_key", "customer__user__phone_number", "order__order_number")
    readonly_fields = tuple(field.name for field in PushNotification._meta.fields)


@admin.register(PushDelivery)
class PushDeliveryAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("notification", "device", "status", "sent_at")
    list_filter = ("organization", "status")
    search_fields = ("notification__event_key", "device__installation_id")
    readonly_fields = tuple(field.name for field in PushDelivery._meta.fields)
