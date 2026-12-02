from django.urls import path

from apps.promotions.api.storefront_views import (
    StorefrontCheckoutQuoteView,
    StorefrontMarketingBannerListView,
)

app_name = "storefront-promotions-api"

urlpatterns = [
    path("banners/", StorefrontMarketingBannerListView.as_view(), name="banner-list"),
    path("checkout/quote/", StorefrontCheckoutQuoteView.as_view(), name="checkout-quote"),
]
