from django.urls import path

from apps.inventory.api.views import (
    InventoryBalanceAdjustmentView,
    InventoryBalanceListView,
    InventoryBalanceSettingsView,
    InventorySummaryView,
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
]
