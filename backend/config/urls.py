from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", include("apps.common.urls")),
    path("api/v1/auth/", include("apps.accounts.api.urls")),
    path(
        "api/v1/storefront/<slug:organization_slug>/account/",
        include("apps.accounts.api.storefront_urls"),
    ),
    path(
        "api/v1/storefront/<slug:organization_slug>/",
        include("apps.notifications.api.storefront_urls"),
    ),
    path(
        "api/v1/storefront/<slug:organization_slug>/",
        include("apps.promotions.api.storefront_urls"),
    ),
    path(
        "api/v1/storefront/<slug:organization_slug>/",
        include("apps.orders.api.storefront_urls"),
    ),
    path(
        "api/v1/storefront/<slug:organization_slug>/",
        include("apps.catalog.api.storefront_urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/access/",
        include("apps.access_control.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/audit/",
        include("apps.audit.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/catalog/",
        include("apps.catalog.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/delivery/",
        include("apps.delivery.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/inventory/",
        include("apps.inventory.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/orders/",
        include("apps.orders.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/procurement/",
        include("apps.procurement.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/pos/",
        include("apps.pos.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/marketing/",
        include("apps.promotions.api.urls"),
    ),
    path(
        "api/v1/organizations/<uuid:organization_id>/reports/",
        include("apps.reports.api.urls"),
    ),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="api-schema"),
        name="api-docs",
    ),
    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="api-schema"),
        name="api-redoc",
    ),
]
