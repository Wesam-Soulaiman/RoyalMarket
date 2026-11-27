from django.urls import path

from apps.inventory.api.views import (
    InventoryBalanceAdjustmentView,
    InventoryBalanceListView,
    InventoryBalanceSettingsView,
    InventorySummaryView,
    StockCountCancelView,
    StockCountCategoryOptionListView,
    StockCountCompleteView,
    StockCountLineListUpdateView,
    StockCountReportView,
    StockCountSessionDetailView,
    StockCountSessionListCreateView,
    StockCountSummaryView,
    StockCountVariantOptionListView,
    StockCountWarehouseOptionListView,
    StockMovementListView,
)

app_name = "inventory-api"

urlpatterns = [
    path("balances/", InventoryBalanceListView.as_view(), name="balance-list"),
    path("summary/", InventorySummaryView.as_view(), name="summary"),
    path(
        "balances/<uuid:balance_id>/adjust/",
        InventoryBalanceAdjustmentView.as_view(),
        name="balance-adjust",
    ),
    path(
        "balances/<uuid:balance_id>/settings/",
        InventoryBalanceSettingsView.as_view(),
        name="balance-settings",
    ),
    path("movements/", StockMovementListView.as_view(), name="movement-list"),
    path("counts/", StockCountSessionListCreateView.as_view(), name="count-list"),
    path("counts/summary/", StockCountSummaryView.as_view(), name="count-summary"),
    path(
        "counts/options/warehouses/",
        StockCountWarehouseOptionListView.as_view(),
        name="count-warehouse-options",
    ),
    path(
        "counts/options/categories/",
        StockCountCategoryOptionListView.as_view(),
        name="count-category-options",
    ),
    path(
        "counts/options/variants/",
        StockCountVariantOptionListView.as_view(),
        name="count-variant-options",
    ),
    path(
        "counts/<uuid:session_id>/",
        StockCountSessionDetailView.as_view(),
        name="count-detail",
    ),
    path(
        "counts/<uuid:session_id>/lines/",
        StockCountLineListUpdateView.as_view(),
        name="count-lines",
    ),
    path(
        "counts/<uuid:session_id>/report/",
        StockCountReportView.as_view(),
        name="count-report",
    ),
    path(
        "counts/<uuid:session_id>/complete/",
        StockCountCompleteView.as_view(),
        name="count-complete",
    ),
    path(
        "counts/<uuid:session_id>/cancel/",
        StockCountCancelView.as_view(),
        name="count-cancel",
    ),
]
