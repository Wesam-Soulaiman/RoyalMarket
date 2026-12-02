from decimal import Decimal
from typing import Any

from django.utils import timezone
from rest_framework import serializers

from apps.catalog.media import public_media_url
from apps.promotions.models import (
    Coupon,
    CouponDiscountType,
    DiscountScope,
    DiscountType,
    MarketingBanner,
    Promotion,
)


class PromotionSerializer(serializers.ModelSerializer[Promotion]):
    target_ids = serializers.SerializerMethodField()
    usage_count = serializers.IntegerField(read_only=True, default=0)
    is_current = serializers.BooleanField(read_only=True)

    def get_target_ids(self, promotion: Promotion) -> list[str]:
        values: list[str] = []
        for target in promotion.targets.all():
            target_id = target.category_id or target.product_id or target.variant_id
            if target_id is not None:
                values.append(str(target_id))
        return values

    class Meta:
        model = Promotion
        fields = (
            "id",
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "discount_type",
            "scope",
            "value",
            "buy_quantity",
            "get_quantity",
            "minimum_order_syp",
            "maximum_discount_syp",
            "starts_at",
            "ends_at",
            "priority",
            "is_combinable_with_coupon",
            "is_active",
            "is_current",
            "target_ids",
            "usage_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class CouponSerializer(serializers.ModelSerializer[Coupon]):
    target_ids = serializers.SerializerMethodField()
    redemption_count = serializers.IntegerField(read_only=True, default=0)
    is_current = serializers.BooleanField(read_only=True)

    def get_target_ids(self, coupon: Coupon) -> list[str]:
        values: list[str] = []
        for target in coupon.targets.all():
            target_id = target.category_id or target.product_id or target.variant_id
            if target_id is not None:
                values.append(str(target_id))
        return values

    class Meta:
        model = Coupon
        fields = (
            "id",
            "code",
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "discount_type",
            "scope",
            "value",
            "minimum_order_syp",
            "maximum_discount_syp",
            "usage_limit_total",
            "usage_limit_per_customer",
            "starts_at",
            "ends_at",
            "is_combinable_with_promotions",
            "is_active",
            "is_current",
            "target_ids",
            "redemption_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PromotionWriteSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(max_length=180, trim_whitespace=True)
    name_en = serializers.CharField(max_length=180, trim_whitespace=True)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    discount_type = serializers.ChoiceField(choices=DiscountType.choices)
    scope = serializers.ChoiceField(choices=DiscountScope.choices)
    value = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0"))
    buy_quantity = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    get_quantity = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    minimum_order_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )
    maximum_discount_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        allow_null=True,
    )
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    priority = serializers.IntegerField(required=False, min_value=0, default=100)
    is_combinable_with_coupon = serializers.BooleanField(required=False, default=False)
    is_active = serializers.BooleanField(required=False, default=True)
    target_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )


class CouponWriteSerializer(serializers.Serializer[Any]):
    code = serializers.CharField(max_length=40, trim_whitespace=True)
    name_ar = serializers.CharField(max_length=180, trim_whitespace=True)
    name_en = serializers.CharField(max_length=180, trim_whitespace=True)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    discount_type = serializers.ChoiceField(choices=CouponDiscountType.choices)
    scope = serializers.ChoiceField(choices=DiscountScope.choices)
    value = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    minimum_order_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )
    maximum_discount_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        allow_null=True,
    )
    usage_limit_total = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    usage_limit_per_customer = serializers.IntegerField(required=False, min_value=1, default=1)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    is_combinable_with_promotions = serializers.BooleanField(required=False, default=False)
    is_active = serializers.BooleanField(required=False, default=True)
    target_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )


class PromotionSummarySerializer(serializers.Serializer[Any]):
    active_promotions = serializers.IntegerField()
    active_coupons = serializers.IntegerField()
    promotion_uses = serializers.IntegerField()
    coupon_uses = serializers.IntegerField()
    total_discount_syp = serializers.DecimalField(max_digits=24, decimal_places=2)


class MarketingBannerSerializer(serializers.ModelSerializer[MarketingBanner]):
    desktop_url = serializers.SerializerMethodField()
    mobile_url = serializers.SerializerMethodField()
    is_current = serializers.BooleanField(read_only=True)
    schedule_state = serializers.SerializerMethodField()

    def get_desktop_url(self, banner: MarketingBanner) -> str | None:
        return public_media_url(banner.desktop.name)

    def get_mobile_url(self, banner: MarketingBanner) -> str | None:
        return public_media_url(banner.mobile.name)

    def get_schedule_state(self, banner: MarketingBanner) -> str:
        now = timezone.now()
        if banner.starts_at > now:
            return "upcoming"
        if banner.ends_at <= now:
            return "expired"
        return "current"

    class Meta:
        model = MarketingBanner
        fields = (
            "id",
            "title_ar",
            "title_en",
            "description_ar",
            "description_en",
            "button_label_ar",
            "button_label_en",
            "alt_text_ar",
            "alt_text_en",
            "desktop_url",
            "mobile_url",
            "original_width",
            "original_height",
            "desktop_width",
            "desktop_height",
            "mobile_width",
            "mobile_height",
            "status",
            "processing_error",
            "target_type",
            "target_category_id",
            "target_product_id",
            "external_url",
            "background_color",
            "text_color",
            "starts_at",
            "ends_at",
            "sort_order",
            "is_active",
            "is_current",
            "schedule_state",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class MarketingBannerWriteSerializer(serializers.Serializer[Any]):
    image = serializers.ImageField(required=False, write_only=True)
    title_ar = serializers.CharField(max_length=180, trim_whitespace=True)
    title_en = serializers.CharField(max_length=180, trim_whitespace=True)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    button_label_ar = serializers.CharField(required=False, allow_blank=True, max_length=80)
    button_label_en = serializers.CharField(required=False, allow_blank=True, max_length=80)
    alt_text_ar = serializers.CharField(required=False, allow_blank=True, max_length=180)
    alt_text_en = serializers.CharField(required=False, allow_blank=True, max_length=180)
    target_type = serializers.ChoiceField(
        choices=MarketingBanner.TargetType.choices,
        required=False,
        default=MarketingBanner.TargetType.NONE,
    )
    target_category_id = serializers.UUIDField(required=False, allow_null=True)
    target_product_id = serializers.UUIDField(required=False, allow_null=True)
    external_url = serializers.URLField(required=False, allow_blank=True, max_length=500)
    background_color = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        required=False,
        default="#E7F7F4",
    )
    text_color = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        required=False,
        default="#1E3535",
    )
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    sort_order = serializers.IntegerField(required=False, min_value=0, default=100)
    is_active = serializers.BooleanField(required=False, default=True)
