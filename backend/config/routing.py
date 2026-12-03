from django.urls import URLPattern, URLResolver, path

from apps.orders.consumers import OrderEventsConsumer

websocket_urlpatterns: list[URLPattern | URLResolver] = [
    path(
        "ws/organizations/<uuid:organization_id>/orders/",
        OrderEventsConsumer.as_asgi(),
        name="orders-realtime",
    ),
]
