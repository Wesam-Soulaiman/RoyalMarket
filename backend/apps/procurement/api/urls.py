from django.urls import path

from apps.procurement.api.views import (
    ProcurementSummaryView,
    PurchaseInvoiceCancelView,
    PurchaseInvoiceDetailView,
    PurchaseInvoiceListCreateView,
    PurchaseInvoiceReceiveView,
    PurchaseVariantOptionListView,
    PurchaseWarehouseOptionListView,
    SupplierDetailView,
    SupplierListCreateView,
    SupplierStatusView,
)

app_name = "procurement-api"

urlpatterns = [
    path("suppliers/", SupplierListCreateView.as_view(), name="supplier-list"),
    path("suppliers/<uuid:supplier_id>/", SupplierDetailView.as_view(), name="supplier-detail"),
    path(
        "suppliers/<uuid:supplier_id>/status/",
        SupplierStatusView.as_view(),
        name="supplier-status",
    ),
    path("invoices/", PurchaseInvoiceListCreateView.as_view(), name="invoice-list"),
    path(
        "invoices/<uuid:invoice_id>/",
        PurchaseInvoiceDetailView.as_view(),
        name="invoice-detail",
    ),
    path(
        "invoices/<uuid:invoice_id>/receive/",
        PurchaseInvoiceReceiveView.as_view(),
        name="invoice-receive",
    ),
    path(
        "invoices/<uuid:invoice_id>/cancel/",
        PurchaseInvoiceCancelView.as_view(),
        name="invoice-cancel",
    ),
    path("variants/", PurchaseVariantOptionListView.as_view(), name="variant-list"),
    path("warehouses/", PurchaseWarehouseOptionListView.as_view(), name="warehouse-list"),
    path("summary/", ProcurementSummaryView.as_view(), name="summary"),
]
