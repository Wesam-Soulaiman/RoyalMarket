from django.contrib import admin

from apps.inventory.models import (
    InventoryBalance,
    StockCountLine,
    StockCountSession,
    StockMovement,
)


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


@admin.register(StockCountSession)
class StockCountSessionAdmin(ReadOnlyInventoryAdmin):
    list_display = ("code", "title", "warehouse", "scope", "status", "created_at")
    list_filter = ("organization", "warehouse", "scope", "status")
    search_fields = ("code", "title", "notes")
    readonly_fields = tuple(field.name for field in StockCountSession._meta.fields)


@admin.register(StockCountLine)
class StockCountLineAdmin(ReadOnlyInventoryAdmin):
    list_display = (
        "session",
        "product_name_ar",
        "variant_name_ar",
        "expected_on_hand",
        "counted_quantity",
    )
    list_filter = ("organization", "session__warehouse", "session__status")
    search_fields = ("session__code", "product_name_ar", "product_name_en", "sku", "barcode")
    readonly_fields = tuple(field.name for field in StockCountLine._meta.fields)
