from django.urls import path

from apps.orders.api.views import (
    CurrentExchangeRateView,
    CustomerAddressView,
    CustomerListView,
    DeliveryZoneDetailView,
    DeliveryZoneListCreateView,
    OrderAcceptView,
    OrderCancelView,
    OrderDetailView,
    OrderInvoiceReportView,
    OrderLinesReviewView,
    OrderListCreateView,
    OrderPickingReportView,
    OrderReadyView,
    OrderRejectView,
    OrderReturnCreateView,
    OrderStartPickingView,
    OrderSummaryView,
)

app_name = "orders-api"

urlpatterns = [
    path("zones/", DeliveryZoneListCreateView.as_view(), name="zone-list"),
    path("zones/<uuid:zone_id>/", DeliveryZoneDetailView.as_view(), name="zone-detail"),
    path("exchange-rate/", CurrentExchangeRateView.as_view(), name="exchange-rate"),
    path("customers/", CustomerListView.as_view(), name="customer-list"),
    path(
        "customers/<uuid:customer_id>/address/",
        CustomerAddressView.as_view(),
        name="customer-address",
    ),
    path("summary/", OrderSummaryView.as_view(), name="order-summary"),
    path("", OrderListCreateView.as_view(), name="order-list"),
    path("<uuid:order_id>/", OrderDetailView.as_view(), name="order-detail"),
    path("<uuid:order_id>/accept/", OrderAcceptView.as_view(), name="order-accept"),
    path(
        "<uuid:order_id>/start-picking/",
        OrderStartPickingView.as_view(),
        name="order-start-picking",
    ),
    path("<uuid:order_id>/lines/", OrderLinesReviewView.as_view(), name="order-lines-review"),
    path("<uuid:order_id>/ready/", OrderReadyView.as_view(), name="order-ready"),
    path(
        "<uuid:order_id>/picking-report/",
        OrderPickingReportView.as_view(),
        name="order-picking-report",
    ),
    path(
        "<uuid:order_id>/invoice/",
        OrderInvoiceReportView.as_view(),
        name="order-invoice-report",
    ),
    path("<uuid:order_id>/reject/", OrderRejectView.as_view(), name="order-reject"),
    path("<uuid:order_id>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
    path("<uuid:order_id>/returns/", OrderReturnCreateView.as_view(), name="order-return"),
]
