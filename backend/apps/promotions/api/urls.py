from django.urls import path

from apps.promotions.api.views import (
    CouponDetailView,
    CouponListCreateView,
    MarketingBannerDetailView,
    MarketingBannerListCreateView,
    PromotionDetailView,
    PromotionListCreateView,
    PromotionSummaryView,
)

app_name = "promotions-api"

urlpatterns = [
    path("promotions/", PromotionListCreateView.as_view(), name="promotion-list"),
    path(
        "promotions/<uuid:promotion_id>/",
        PromotionDetailView.as_view(),
        name="promotion-detail",
    ),
    path("coupons/", CouponListCreateView.as_view(), name="coupon-list"),
    path("coupons/<uuid:coupon_id>/", CouponDetailView.as_view(), name="coupon-detail"),
    path("summary/", PromotionSummaryView.as_view(), name="summary"),
    path("banners/", MarketingBannerListCreateView.as_view(), name="banner-list"),
    path(
        "banners/<uuid:banner_id>/",
        MarketingBannerDetailView.as_view(),
        name="banner-detail",
    ),
]
