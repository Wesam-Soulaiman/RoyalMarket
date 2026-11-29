from django.urls import path

from apps.accounts.api.storefront_views import StorefrontCustomerAccountView

app_name = "storefront-accounts-api"

urlpatterns = [
    path("", StorefrontCustomerAccountView.as_view(), name="account"),
]
