from django.urls import path

from apps.notifications.api.storefront_views import StorefrontPushDeviceView

app_name = "storefront-notifications-api"

urlpatterns = [
    path("push/devices/", StorefrontPushDeviceView.as_view(), name="push-device"),
]
