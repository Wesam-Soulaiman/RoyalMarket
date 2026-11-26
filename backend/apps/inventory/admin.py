from django.contrib import admin

from apps.inventory.models import InventoryBalance, StockMovement


class ReadOnlyInventoryAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(InventoryBalance)
class InventoryBalanceAdmin(ReadOnlyInventoryAdmin):
    list_display = (
        "variant",
        "warehouse",
        "on_hand",
        "reserved",
        "low_stock_threshold",
        "nearest_expiry_date",
    )
    list_filter = ("organization", "warehouse")
    search_fields = (
        "variant__product__name_ar",
        "variant__product__name_en",
        "variant__sku",
        "variant__barcode",
    )
    readonly_fields = tuple(field.name for field in InventoryBalance._meta.fields)


@admin.register(StockMovement)
class StockMovementAdmin(ReadOnlyInventoryAdmin):
    list_display = (
        "movement_type",
        "variant",
        "warehouse",
        "on_hand_delta",
        "reserved_delta",
        "actor",
        "created_at",
    )
    list_filter = ("organization", "warehouse", "movement_type")
    search_fields = (
        "variant__product__name_ar",
        "variant__product__name_en",
        "variant__sku",
        "variant__barcode",
        "reason",
        "reference_id",
    )
    readonly_fields = tuple(field.name for field in StockMovement._meta.fields)
