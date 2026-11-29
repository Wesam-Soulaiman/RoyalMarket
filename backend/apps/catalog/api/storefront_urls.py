from django.urls import path

from apps.catalog.api.storefront_views import (
    StorefrontCategoryTreeView,
    StorefrontMetaView,
    StorefrontProductDetailView,
    StorefrontProductListView,
)

app_name = "storefront-api"

urlpatterns = [
    path("meta/", StorefrontMetaView.as_view(), name="meta"),
    path("categories/", StorefrontCategoryTreeView.as_view(), name="category-tree"),
    path("products/", StorefrontProductListView.as_view(), name="product-list"),
    path(
        "products/<slug:product_slug>/",
        StorefrontProductDetailView.as_view(),
        name="product-detail",
    ),
]
