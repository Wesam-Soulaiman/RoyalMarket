from django.urls import path

from apps.orders.api.storefront_views import (
    StorefrontCustomerAddressView,
    StorefrontDeliveryZoneListView,
    StorefrontOrderDetailView,
    StorefrontOrderListCreateView,
)

app_name = "storefront-orders-api"

urlpatterns = [
    path("delivery-zones/", StorefrontDeliveryZoneListView.as_view(), name="zone-list"),
    path("address/", StorefrontCustomerAddressView.as_view(), name="address"),
    path("orders/", StorefrontOrderListCreateView.as_view(), name="order-list"),
    path(
        "orders/<uuid:order_id>/",
        StorefrontOrderDetailView.as_view(),
        name="order-detail",
    ),
]
