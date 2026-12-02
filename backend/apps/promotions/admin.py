from django.contrib import admin

from apps.promotions.models import (
    Coupon,
    CouponRedemption,
    CouponTarget,
    MarketingBanner,
    OrderDiscount,
    OrderLineDiscount,
    Promotion,
    PromotionTarget,
)


@admin.register(MarketingBanner)
class MarketingBannerAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("title_ar", "organization", "status", "starts_at", "ends_at", "is_active")
    list_filter = ("status", "target_type", "is_active")
    search_fields = ("title_ar", "title_en")
    readonly_fields = (
        "status",
        "processing_error",
        "desktop",
        "mobile",
        "desktop_width",
        "desktop_height",
        "mobile_width",
        "mobile_height",
    )


class PromotionTargetInline(admin.TabularInline):  # type: ignore[type-arg]
    model = PromotionTarget
    extra = 0


@admin.register(Promotion)
class PromotionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "name_ar",
        "organization",
        "discount_type",
        "scope",
        "starts_at",
        "ends_at",
        "is_active",
    )
    list_filter = ("discount_type", "scope", "is_active")
    search_fields = ("name_ar", "name_en")
    inlines = (PromotionTargetInline,)


class CouponTargetInline(admin.TabularInline):  # type: ignore[type-arg]
    model = CouponTarget
    extra = 0


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "code",
        "organization",
        "discount_type",
        "scope",
        "starts_at",
        "ends_at",
        "is_active",
    )
    list_filter = ("discount_type", "scope", "is_active")
    search_fields = ("code", "name_ar", "name_en")
    inlines = (CouponTargetInline,)


class OrderLineDiscountInline(admin.TabularInline):  # type: ignore[type-arg]
    model = OrderLineDiscount
    extra = 0
    readonly_fields = (
        "organization",
        "order_line",
        "amount_syp",
        "final_amount_syp",
        "created_at",
    )
    can_delete = False


@admin.register(OrderDiscount)
class OrderDiscountAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("order", "source", "code", "amount_syp", "final_amount_syp", "created_at")
    list_filter = ("source", "discount_type")
    search_fields = ("order__order_number", "code", "source_name_ar", "source_name_en")
    readonly_fields = [field.name for field in OrderDiscount._meta.fields]
    inlines = (OrderLineDiscountInline,)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(CouponRedemption)
class CouponRedemptionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("code", "customer", "order", "discount_syp", "is_active", "redeemed_at")
    list_filter = ("is_active",)
    search_fields = ("code", "order__order_number", "customer__user__phone_number")
    readonly_fields = [field.name for field in CouponRedemption._meta.fields]

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False
