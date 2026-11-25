from django.urls import path

from apps.catalog.api.views import (
    BrandDetailView,
    BrandListCreateView,
    BrandStatusView,
    CategoryDetailView,
    CategoryListCreateView,
    CategoryStatusView,
    CategoryTreeView,
)

app_name = "catalog-api"

urlpatterns = [
    path("categories/", CategoryListCreateView.as_view(), name="category-list"),
    path("categories/tree/", CategoryTreeView.as_view(), name="category-tree"),
    path(
        "categories/<uuid:category_id>/",
        CategoryDetailView.as_view(),
        name="category-detail",
    ),
    path(
        "categories/<uuid:category_id>/status/",
        CategoryStatusView.as_view(),
        name="category-status",
    ),
    path("brands/", BrandListCreateView.as_view(), name="brand-list"),
    path(
        "brands/<uuid:brand_id>/",
        BrandDetailView.as_view(),
        name="brand-detail",
    ),
    path(
        "brands/<uuid:brand_id>/status/",
        BrandStatusView.as_view(),
        name="brand-status",
    ),
]
