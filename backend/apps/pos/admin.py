from django.contrib import admin

from apps.pos.models import (
    POSCashMovement,
    POSRegister,
    POSReturn,
    POSReturnLine,
    POSSale,
    POSSaleLine,
    POSShift,
)


@admin.register(POSRegister)
class POSRegisterAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("code", "name_ar", "organization", "branch", "warehouse", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("code", "name_ar", "name_en")


@admin.register(POSShift)
class POSShiftAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("register", "cashier", "status", "opening_cash_syp", "opened_at")
    list_filter = ("organization", "status")
    search_fields = ("register__code", "cashier__employee_code", "cashier__user__full_name")
    readonly_fields = ("opened_at", "created_at", "updated_at")


class POSSaleLineInline(admin.TabularInline):  # type: ignore[type-arg]
    model = POSSaleLine
    extra = 0
    can_delete = False
    readonly_fields = (
        "variant",
        "quantity",
        "returned_quantity",
        "refunded_syp",
        "unit_price_syp",
        "discount_syp",
        "line_total_syp",
    )


@admin.register(POSSale)
class POSSaleAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("sale_number", "register", "cashier", "status", "total_syp", "completed_at")
    list_filter = ("organization", "status", "register")
    search_fields = ("sale_number", "lines__barcode", "lines__sku")
    readonly_fields = ("completed_at", "created_at", "updated_at")
    inlines = (POSSaleLineInline,)


class POSReturnLineInline(admin.TabularInline):  # type: ignore[type-arg]
    model = POSReturnLine
    extra = 0
    can_delete = False
    readonly_fields = (
        "sale_line",
        "variant",
        "quantity",
        "condition",
        "unit_refund_syp",
        "refund_amount_syp",
    )


@admin.register(POSReturn)
class POSReturnAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "return_number",
        "sale",
        "shift",
        "total_refund_syp",
        "processed_by",
        "processed_at",
    )
    list_filter = ("organization", "processed_at")
    search_fields = ("return_number", "sale__sale_number", "lines__barcode", "reason")
    readonly_fields = ("processed_at", "created_at", "updated_at")
    inlines = (POSReturnLineInline,)


@admin.register(POSCashMovement)
class POSCashMovementAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("shift", "movement_type", "amount_syp", "performed_by", "created_at")
    list_filter = ("organization", "movement_type")
    search_fields = ("reason", "sale__sale_number", "performed_by__employee_code")
    readonly_fields = ("created_at", "updated_at")
