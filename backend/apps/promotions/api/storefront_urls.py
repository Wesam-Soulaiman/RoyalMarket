from django.urls import path

from apps.promotions.api.storefront_views import StorefrontCheckoutQuoteView

app_name = "storefront-promotions-api"

urlpatterns = [
    path("checkout/quote/", StorefrontCheckoutQuoteView.as_view(), name="checkout-quote"),
]
