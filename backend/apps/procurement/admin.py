from django.contrib import admin

from apps.procurement.models import PurchaseInvoice, PurchaseInvoiceLine, Supplier


class ReadOnlyProcurementAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(Supplier)
class SupplierAdmin(ReadOnlyProcurementAdmin):
    list_display = ("name_ar", "name_en", "phone_number", "organization", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name_ar", "name_en", "contact_name", "phone_number")
    readonly_fields = tuple(field.name for field in Supplier._meta.fields)


@admin.register(PurchaseInvoice)
class PurchaseInvoiceAdmin(ReadOnlyProcurementAdmin):
    list_display = (
        "supplier_invoice_number",
        "supplier",
        "invoice_date",
        "status",
        "total_usd",
        "remaining_usd",
        "organization",
    )
    list_filter = ("organization", "status", "warehouse")
    search_fields = ("supplier_invoice_number", "supplier__name_ar", "supplier__name_en")
    readonly_fields = tuple(field.name for field in PurchaseInvoice._meta.fields)


@admin.register(PurchaseInvoiceLine)
class PurchaseInvoiceLineAdmin(ReadOnlyProcurementAdmin):
    list_display = ("invoice", "variant_name_ar", "quantity", "unit_cost_usd", "line_total_usd")
    list_filter = ("organization", "unit")
    search_fields = ("variant_name_ar", "variant_name_en", "sku", "barcode")
    readonly_fields = tuple(field.name for field in PurchaseInvoiceLine._meta.fields)
