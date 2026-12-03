from django.urls import path

from apps.pos.api.views import (
    POSCashMovementCreateView,
    POSCurrentShiftView,
    POSProductListView,
    POSRegisterListView,
    POSReturnCreateView,
    POSSaleDetailView,
    POSSaleListCreateView,
    POSSaleQuoteView,
    POSShiftCloseView,
    POSShiftOpenView,
)

app_name = "pos-api"

urlpatterns = [
    path("registers/", POSRegisterListView.as_view(), name="register-list"),
    path("shifts/current/", POSCurrentShiftView.as_view(), name="current-shift"),
    path("shifts/open/", POSShiftOpenView.as_view(), name="shift-open"),
    path("shifts/<uuid:shift_id>/close/", POSShiftCloseView.as_view(), name="shift-close"),
    path(
        "shifts/<uuid:shift_id>/cash-movements/",
        POSCashMovementCreateView.as_view(),
        name="cash-movement-create",
    ),
    path("products/", POSProductListView.as_view(), name="product-list"),
    path("sales/quote/", POSSaleQuoteView.as_view(), name="sale-quote"),
    path("sales/", POSSaleListCreateView.as_view(), name="sale-list-create"),
    path("sales/<uuid:sale_id>/", POSSaleDetailView.as_view(), name="sale-detail"),
    path(
        "sales/<uuid:sale_id>/returns/",
        POSReturnCreateView.as_view(),
        name="return-create",
    ),
]
