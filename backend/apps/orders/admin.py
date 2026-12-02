from django.contrib import admin

from apps.orders.models import (
    CustomerAddress,
    DeliveryZone,
    Invoice,
    InvoiceLine,
    InvoiceSequence,
    Order,
    OrderLine,
    OrderReturn,
    OrderReturnLine,
    OrderReturnSequence,
    OrderSequence,
    OrderStatusEvent,
    Refund,
    SalesExchangeRate,
)


@admin.register(DeliveryZone)
class DeliveryZoneAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "organization", "delivery_fee_syp", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name_ar", "name_en")


@admin.register(CustomerAddress)
class CustomerAddressAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("customer", "delivery_zone", "organization", "is_active")
    list_filter = ("organization", "delivery_zone", "is_active")
    search_fields = ("customer__user__full_name", "customer__user__phone_number")


@admin.register(SalesExchangeRate)
class SalesExchangeRateAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("usd_to_syp", "organization", "effective_at", "is_active")
    list_filter = ("organization", "is_active")


class OrderLineInline(admin.TabularInline):  # type: ignore[type-arg]
    model = OrderLine
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in OrderLine._meta.fields)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "order_number",
        "customer_name",
        "status",
        "total_syp",
        "created_at",
    )
    list_filter = ("organization", "status", "payment_method")
    search_fields = ("order_number", "customer_name", "customer_phone")
    readonly_fields = tuple(field.name for field in Order._meta.fields)
    inlines = (OrderLineInline,)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(OrderStatusEvent)
class OrderStatusEventAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("order", "from_status", "to_status", "actor", "created_at")
    list_filter = ("organization", "to_status")
    readonly_fields = tuple(field.name for field in OrderStatusEvent._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


admin.site.register(OrderSequence)
admin.site.register(InvoiceSequence)
admin.site.register(OrderReturnSequence)


class InvoiceLineInline(admin.TabularInline):  # type: ignore[type-arg]
    model = InvoiceLine
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in InvoiceLine._meta.fields)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("invoice_number", "order", "status", "total_syp", "issued_at")
    list_filter = ("organization", "status", "payment_method")
    search_fields = ("invoice_number", "order__order_number", "customer_name", "customer_phone")
    readonly_fields = tuple(field.name for field in Invoice._meta.fields)
    inlines = (InvoiceLineInline,)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


class OrderReturnLineInline(admin.TabularInline):  # type: ignore[type-arg]
    model = OrderReturnLine
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in OrderReturnLine._meta.fields)


@admin.register(OrderReturn)
class OrderReturnAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "return_number",
        "order",
        "total_refund_syp",
        "processed_by",
        "processed_at",
    )
    list_filter = ("organization", "refund_delivery_fee")
    search_fields = ("return_number", "order__order_number", "invoice__invoice_number")
    readonly_fields = tuple(field.name for field in OrderReturn._meta.fields)
    inlines = (OrderReturnLineInline,)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("order_return", "invoice", "amount_syp", "method", "processed_at")
    list_filter = ("organization", "method", "status")
    search_fields = ("order_return__return_number", "invoice__invoice_number")
    readonly_fields = tuple(field.name for field in Refund._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False
