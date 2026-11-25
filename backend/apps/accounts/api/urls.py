from django.urls import path

from apps.accounts.api.views import (
    CsrfTokenView,
    CurrentUserView,
    LogoutView,
    OtpRequestView,
    OtpVerifyView,
)

app_name = "accounts-api"

urlpatterns = [
    path("csrf/", CsrfTokenView.as_view(), name="csrf"),
    path("otp/request/", OtpRequestView.as_view(), name="otp-request"),
    path("otp/verify/", OtpVerifyView.as_view(), name="otp-verify"),
    path("me/", CurrentUserView.as_view(), name="me"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
