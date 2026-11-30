from django.urls import path

from apps.catalog.api.spreadsheet_views import ProductBulkUpdateView, ProductExcelImportView
from apps.catalog.api.views import (
    BrandDetailView,
    BrandListCreateView,
    BrandStatusView,
    CategoryDetailView,
    CategoryListCreateView,
    CategoryStatusView,
    CategoryTreeView,
    ProductDetailView,
    ProductImageDetailView,
    ProductImageListCreateView,
    ProductImageOrderView,
    ProductListCreateView,
    ProductStatusView,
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
    path("products/", ProductListCreateView.as_view(), name="product-list"),
    path(
        "products/bulk-update/",
        ProductBulkUpdateView.as_view(),
        name="product-bulk-update",
    ),
    path(
        "products/import/",
        ProductExcelImportView.as_view(),
        name="product-excel-import",
    ),
    path(
        "products/<uuid:product_id>/",
        ProductDetailView.as_view(),
        name="product-detail",
    ),
    path(
        "products/<uuid:product_id>/status/",
        ProductStatusView.as_view(),
        name="product-status",
    ),
    path(
        "products/<uuid:product_id>/images/",
        ProductImageListCreateView.as_view(),
        name="product-image-list",
    ),
    path(
        "products/<uuid:product_id>/images/order/",
        ProductImageOrderView.as_view(),
        name="product-image-order",
    ),
    path(
        "products/<uuid:product_id>/images/<uuid:image_id>/",
        ProductImageDetailView.as_view(),
        name="product-image-detail",
    ),
]
