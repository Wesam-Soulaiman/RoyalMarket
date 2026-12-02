from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from rest_framework import serializers

from apps.catalog.media import public_media_url
from apps.catalog.models import (
    Brand,
    Category,
    Product,
    ProductImage,
    ProductOption,
    ProductOptionValue,
    ProductVariant,
    ProductVariantOptionValue,
)


class StorefrontCategorySummarySerializer(serializers.ModelSerializer[Category]):
    class Meta:
        model = Category
        fields = ("id", "name_ar", "name_en", "slug")
        read_only_fields = fields


class StorefrontBrandSerializer(serializers.ModelSerializer[Brand]):
    class Meta:
        model = Brand
        fields = ("id", "name_ar", "name_en", "slug")
        read_only_fields = fields


class StorefrontOptionValueSerializer(serializers.ModelSerializer[ProductOptionValue]):
    class Meta:
        model = ProductOptionValue
        fields = ("id", "code", "name_ar", "name_en", "color_hex", "sort_order")
        read_only_fields = fields


class StorefrontOptionSerializer(serializers.ModelSerializer[ProductOption]):
    values = StorefrontOptionValueSerializer(
        source="storefront_values",
        many=True,
        read_only=True,
    )

    class Meta:
        model = ProductOption
        fields = ("id", "code", "name_ar", "name_en", "is_required", "sort_order", "values")
        read_only_fields = fields


class StorefrontVariantOptionSerializer(serializers.ModelSerializer[ProductVariantOptionValue]):
    option_code = serializers.CharField(source="option.code", read_only=True)
    value_code = serializers.CharField(source="value.code", read_only=True)
    value_name_ar = serializers.CharField(source="value.name_ar", read_only=True)
    value_name_en = serializers.CharField(source="value.name_en", read_only=True)
    color_hex = serializers.CharField(source="value.color_hex", read_only=True)

    class Meta:
        model = ProductVariantOptionValue
        fields = (
            "option_code",
            "value_code",
            "value_name_ar",
            "value_name_en",
            "color_hex",
        )
        read_only_fields = fields


class StorefrontVariantSerializer(serializers.ModelSerializer[ProductVariant]):
    option_selections = StorefrontVariantOptionSerializer(
        source="option_value_links",
        many=True,
        read_only=True,
    )
    available_quantity = serializers.SerializerMethodField()
    sale_price_syp = serializers.SerializerMethodField()
    offer_price_syp = serializers.SerializerMethodField()
    promotion = serializers.SerializerMethodField()

    def _exchange_rate(self) -> Decimal | None:
        value = self.context.get("exchange_rate")
        return value if isinstance(value, Decimal) else None

    def _to_syp(self, amount: Decimal | None, currency: str) -> str | None:
        if amount is None:
            return None
        if currency == ProductVariant.Currency.USD:
            exchange_rate = self._exchange_rate()
            if exchange_rate is None:
                return None
            amount *= exchange_rate
        return str(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def get_available_quantity(self, variant: ProductVariant) -> str:
        available = getattr(variant, "available_quantity", Decimal("0"))
        return str(available)

    def get_sale_price_syp(self, variant: ProductVariant) -> str | None:
        return self._to_syp(variant.sale_price, variant.sale_currency)

    def get_offer_price_syp(self, variant: ProductVariant) -> str | None:
        return self._to_syp(variant.offer_price, variant.sale_currency)

    def get_promotion(self, variant: ProductVariant) -> dict[str, Any] | None:
        values = self.context.get("promotion_map")
        if not isinstance(values, dict):
            return None
        promotion = values.get(variant.id)
        return promotion if isinstance(promotion, dict) else None

    class Meta:
        model = ProductVariant
        fields = (
            "id",
            "name_ar",
            "name_en",
            "unit",
            "unit_value",
            "sale_type",
            "sale_price",
            "sale_currency",
            "offer_price",
            "sale_price_syp",
            "offer_price_syp",
            "promotion",
            "available_quantity",
            "sort_order",
            "is_default",
            "option_selections",
        )
        read_only_fields = fields


class StorefrontImageSerializer(serializers.ModelSerializer[ProductImage]):
    thumbnail_url = serializers.SerializerMethodField()
    card_url = serializers.SerializerMethodField()
    detail_url = serializers.SerializerMethodField()

    def get_thumbnail_url(self, image: ProductImage) -> str | None:
        return public_media_url(image.thumbnail.name)

    def get_card_url(self, image: ProductImage) -> str | None:
        return public_media_url(image.card.name)

    def get_detail_url(self, image: ProductImage) -> str | None:
        return public_media_url(image.detail.name)

    class Meta:
        model = ProductImage
        fields = (
            "id",
            "alt_text_ar",
            "alt_text_en",
            "thumbnail_url",
            "thumbnail_width",
            "thumbnail_height",
            "card_url",
            "card_width",
            "card_height",
            "detail_url",
            "detail_width",
            "detail_height",
            "sort_order",
            "is_primary",
        )
        read_only_fields = fields


class StorefrontProductSerializer(serializers.ModelSerializer[Product]):
    category = StorefrontCategorySummarySerializer(read_only=True)
    brand = StorefrontBrandSerializer(read_only=True)
    variants = StorefrontVariantSerializer(
        source="storefront_variants",
        many=True,
        read_only=True,
    )
    options = StorefrontOptionSerializer(
        source="storefront_options",
        many=True,
        read_only=True,
    )
    images = StorefrontImageSerializer(
        source="storefront_images",
        many=True,
        read_only=True,
    )

    class Meta:
        model = Product
        fields = (
            "id",
            "category",
            "brand",
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "options",
            "variants",
            "images",
        )
        read_only_fields = fields


class StorefrontCategoryTreeSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    parent_id = serializers.UUIDField(allow_null=True)
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    slug = serializers.CharField()
    description_ar = serializers.CharField()
    description_en = serializers.CharField()
    product_count = serializers.IntegerField()
    children = serializers.JSONField()


class StorefrontMetaSerializer(serializers.Serializer[Any]):
    organization_id = serializers.UUIDField()
    organization_slug = serializers.CharField()
    organization_name_ar = serializers.CharField()
    organization_name_en = serializers.CharField()
    branch_id = serializers.UUIDField()
    branch_name_ar = serializers.CharField()
    branch_name_en = serializers.CharField()
    warehouse_id = serializers.UUIDField()
    currency = serializers.CharField()
    exchange_rate_usd_to_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=4,
        allow_null=True,
    )
