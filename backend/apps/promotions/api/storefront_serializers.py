from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.catalog.media import public_media_url
from apps.promotions.models import MarketingBanner


class StorefrontQuoteLineInputSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )


class StorefrontQuoteRequestSerializer(serializers.Serializer[Any]):
    coupon_code = serializers.CharField(
        max_length=40,
        allow_blank=True,
        trim_whitespace=True,
        required=False,
        default="",
    )
    lines = StorefrontQuoteLineInputSerializer(many=True, allow_empty=False)


class StorefrontQuoteLineSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=3)
    unit_price_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    gross_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_syp = serializers.DecimalField(max_digits=18, decimal_places=2)


class StorefrontQuoteApplicationSerializer(serializers.Serializer[Any]):
    source_type = serializers.CharField(source="source")
    source_id = serializers.UUIDField(allow_null=True)
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    code = serializers.CharField()
    discount_type = serializers.CharField()
    amount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)


class StorefrontCheckoutQuoteSerializer(serializers.Serializer[Any]):
    subtotal_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_products_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    delivery_fee_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    minimum_order_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        allow_null=True,
    )
    minimum_remaining_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    coupon_code = serializers.CharField()
    lines = StorefrontQuoteLineSerializer(many=True)
    applications = StorefrontQuoteApplicationSerializer(many=True)


class StorefrontMarketingBannerSerializer(serializers.ModelSerializer[MarketingBanner]):
    desktop_url = serializers.SerializerMethodField()
    mobile_url = serializers.SerializerMethodField()
    target_url = serializers.SerializerMethodField()
    is_external = serializers.SerializerMethodField()

    def get_desktop_url(self, banner: MarketingBanner) -> str | None:
        return public_media_url(banner.desktop.name)

    def get_mobile_url(self, banner: MarketingBanner) -> str | None:
        return public_media_url(banner.mobile.name)

    def get_target_url(self, banner: MarketingBanner) -> str:
        if banner.target_type == MarketingBanner.TargetType.PRODUCTS:
            return "/products"
        if banner.target_type == MarketingBanner.TargetType.OFFERS:
            return "/products?offers=true"
        if banner.target_type == MarketingBanner.TargetType.CATEGORY and banner.target_category:
            return f"/products?category={banner.target_category.slug}"
        if banner.target_type == MarketingBanner.TargetType.PRODUCT and banner.target_product:
            return f"/products/{banner.target_product.slug}"
        if banner.target_type == MarketingBanner.TargetType.EXTERNAL:
            return banner.external_url
        return ""

    def get_is_external(self, banner: MarketingBanner) -> bool:
        return banner.target_type == MarketingBanner.TargetType.EXTERNAL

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
            "desktop_width",
            "desktop_height",
            "mobile_width",
            "mobile_height",
            "background_color",
            "text_color",
            "target_url",
            "is_external",
        )
        read_only_fields = fields
