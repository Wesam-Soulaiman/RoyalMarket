from django.urls import path

from apps.accounts.api.views import (
    AccountActivationCompleteView,
    AccountActivationRequestView,
    CsrfTokenView,
    CurrentUserView,
    LoginView,
    LogoutView,
    PasswordResetCompleteView,
    PasswordResetRequestView,
)

app_name = "accounts-api"

urlpatterns = [
    path("csrf/", CsrfTokenView.as_view(), name="csrf"),
    path("login/", LoginView.as_view(), name="login"),
    path(
        "activation/request/",
        AccountActivationRequestView.as_view(),
        name="activation-request",
    ),
    path(
        "activation/complete/",
        AccountActivationCompleteView.as_view(),
        name="activation-complete",
    ),
    path(
        "password/reset/request/",
        PasswordResetRequestView.as_view(),
        name="password-reset-request",
    ),
    path(
        "password/reset/complete/",
        PasswordResetCompleteView.as_view(),
        name="password-reset-complete",
    ),
    path("me/", CurrentUserView.as_view(), name="me"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
