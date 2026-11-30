from decimal import Decimal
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


class CategorySerializer(serializers.ModelSerializer[Category]):
    class Meta:
        model = Category
        fields = (
            "id",
            "parent",
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class CategoryWriteSerializer(serializers.Serializer[Any]):
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    slug = serializers.SlugField(max_length=120)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)


class CategoryUpdateSerializer(serializers.Serializer[Any]):
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    name_ar = serializers.CharField(required=False, max_length=150)
    name_en = serializers.CharField(required=False, max_length=150)
    slug = serializers.SlugField(required=False, max_length=120)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    sort_order = serializers.IntegerField(required=False, min_value=0)


class CatalogStatusSerializer(serializers.Serializer[Any]):
    is_active = serializers.BooleanField()


class CategoryTreeNodeSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    parent_id = serializers.UUIDField(allow_null=True)
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    slug = serializers.CharField()
    description_ar = serializers.CharField()
    description_en = serializers.CharField()
    sort_order = serializers.IntegerField()
    is_active = serializers.BooleanField()
    children = serializers.JSONField()


class BrandSerializer(serializers.ModelSerializer[Brand]):
    class Meta:
        model = Brand
        fields = (
            "id",
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class BrandWriteSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    slug = serializers.SlugField(max_length=120)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)


class BrandUpdateSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(required=False, max_length=150)
    name_en = serializers.CharField(required=False, max_length=150)
    slug = serializers.SlugField(required=False, max_length=120)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    sort_order = serializers.IntegerField(required=False, min_value=0)


class CategorySummarySerializer(serializers.ModelSerializer[Category]):
    class Meta:
        model = Category
        fields = ("id", "name_ar", "name_en", "slug", "is_active")
        read_only_fields = fields


class BrandSummarySerializer(serializers.ModelSerializer[Brand]):
    class Meta:
        model = Brand
        fields = ("id", "name_ar", "name_en", "slug", "is_active")
        read_only_fields = fields


class ProductOptionValueSerializer(serializers.ModelSerializer[ProductOptionValue]):
    class Meta:
        model = ProductOptionValue
        fields = (
            "id",
            "code",
            "name_ar",
            "name_en",
            "color_hex",
            "sort_order",
            "is_active",
        )
        read_only_fields = fields


class ProductOptionSerializer(serializers.ModelSerializer[ProductOption]):
    values = ProductOptionValueSerializer(many=True, read_only=True)

    class Meta:
        model = ProductOption
        fields = (
            "id",
            "code",
            "name_ar",
            "name_en",
            "is_required",
            "sort_order",
            "is_active",
            "values",
        )
        read_only_fields = fields


class VariantOptionSelectionSerializer(serializers.ModelSerializer[ProductVariantOptionValue]):
    option_code = serializers.CharField(source="option.code", read_only=True)
    option_name_ar = serializers.CharField(source="option.name_ar", read_only=True)
    option_name_en = serializers.CharField(source="option.name_en", read_only=True)
    value_code = serializers.CharField(source="value.code", read_only=True)
    value_name_ar = serializers.CharField(source="value.name_ar", read_only=True)
    value_name_en = serializers.CharField(source="value.name_en", read_only=True)
    color_hex = serializers.CharField(source="value.color_hex", read_only=True)

    class Meta:
        model = ProductVariantOptionValue
        fields = (
            "option_id",
            "option_code",
            "option_name_ar",
            "option_name_en",
            "value_id",
            "value_code",
            "value_name_ar",
            "value_name_en",
            "color_hex",
        )
        read_only_fields = fields


class ProductVariantSerializer(serializers.ModelSerializer[ProductVariant]):
    option_selections = VariantOptionSelectionSerializer(
        source="option_value_links",
        many=True,
        read_only=True,
    )

    class Meta:
        model = ProductVariant
        fields = (
            "id",
            "name_ar",
            "name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "sale_type",
            "sale_price",
            "sale_currency",
            "offer_price",
            "purchase_cost_usd",
            "sort_order",
            "is_default",
            "is_active",
            "option_selections",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ProductImageSerializer(serializers.ModelSerializer[ProductImage]):
    thumbnail_url = serializers.SerializerMethodField()
    card_url = serializers.SerializerMethodField()
    detail_url = serializers.SerializerMethodField()

    def get_thumbnail_url(self, obj: ProductImage) -> str | None:
        return public_media_url(obj.thumbnail.name)

    def get_card_url(self, obj: ProductImage) -> str | None:
        return public_media_url(obj.card.name)

    def get_detail_url(self, obj: ProductImage) -> str | None:
        return public_media_url(obj.detail.name)

    class Meta:
        model = ProductImage
        fields = (
            "id",
            "alt_text_ar",
            "alt_text_en",
            "mime_type",
            "file_size",
            "original_width",
            "original_height",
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
            "status",
            "processing_error",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ProductSerializer(serializers.ModelSerializer[Product]):
    category = CategorySummarySerializer(read_only=True)
    brand = BrandSummarySerializer(read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    options = ProductOptionSerializer(many=True, read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)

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
            "sort_order",
            "is_active",
            "options",
            "variants",
            "images",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ProductImageUploadSerializer(serializers.Serializer[Any]):
    image = serializers.ImageField(write_only=True)
    alt_text_ar = serializers.CharField(required=False, allow_blank=True, max_length=180)
    alt_text_en = serializers.CharField(required=False, allow_blank=True, max_length=180)


class ProductImageUpdateSerializer(serializers.Serializer[Any]):
    alt_text_ar = serializers.CharField(required=False, allow_blank=True, max_length=180)
    alt_text_en = serializers.CharField(required=False, allow_blank=True, max_length=180)
    sort_order = serializers.IntegerField(required=False, min_value=0)
    is_primary = serializers.BooleanField(required=False)


class ProductImageOrderSerializer(serializers.Serializer[Any]):
    image_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
    )
    primary_image_id = serializers.UUIDField(required=False, allow_null=True)


class OptionSelectionWriteSerializer(serializers.Serializer[Any]):
    option_code = serializers.SlugField(max_length=80)
    value_code = serializers.SlugField(max_length=80)


class ProductOptionValueWriteSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField(required=False)
    code = serializers.SlugField(max_length=80)
    name_ar = serializers.CharField(max_length=120)
    name_en = serializers.CharField(max_length=120)
    color_hex = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        required=False,
        allow_blank=True,
        max_length=7,
    )
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)
    is_active = serializers.BooleanField(required=False, default=True)


class ProductOptionWriteSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField(required=False)
    code = serializers.SlugField(max_length=80)
    name_ar = serializers.CharField(max_length=120)
    name_en = serializers.CharField(max_length=120)
    is_required = serializers.BooleanField(required=False, default=True)
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)
    is_active = serializers.BooleanField(required=False, default=True)
    values = ProductOptionValueWriteSerializer(many=True, allow_empty=False)


class ProductVariantWriteSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField(required=False)
    name_ar = serializers.CharField(max_length=180)
    name_en = serializers.CharField(max_length=180)
    sku = serializers.CharField(required=False, allow_blank=True, max_length=80)
    barcode = serializers.CharField(required=False, allow_blank=True, max_length=80)
    unit = serializers.ChoiceField(choices=ProductVariant.Unit.choices)
    unit_value = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    sale_type = serializers.ChoiceField(choices=ProductVariant.SaleType.choices)
    sale_price = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    sale_currency = serializers.ChoiceField(choices=ProductVariant.Currency.choices)
    offer_price = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.01"),
    )
    purchase_cost_usd = serializers.DecimalField(
        max_digits=18,
        decimal_places=4,
        min_value=Decimal("0"),
    )
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)
    is_default = serializers.BooleanField(required=False, default=False)
    is_active = serializers.BooleanField(required=False, default=True)
    option_selections = OptionSelectionWriteSerializer(many=True, required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        offer_price = attrs.get("offer_price")
        sale_price = attrs.get("sale_price")
        if offer_price is not None and sale_price is not None and offer_price > sale_price:
            raise serializers.ValidationError(
                {"offer_price": "The offer price cannot exceed the sale price."}
            )
        return attrs


class ProductWriteSerializer(serializers.Serializer[Any]):
    category_id = serializers.UUIDField()
    brand_id = serializers.UUIDField(required=False, allow_null=True)
    name_ar = serializers.CharField(max_length=180)
    name_en = serializers.CharField(max_length=180)
    slug = serializers.SlugField(max_length=160)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)
    options = ProductOptionWriteSerializer(many=True, required=False)
    variants = ProductVariantWriteSerializer(many=True, allow_empty=False)


class ProductUpdateSerializer(serializers.Serializer[Any]):
    category_id = serializers.UUIDField(required=False)
    brand_id = serializers.UUIDField(required=False, allow_null=True)
    name_ar = serializers.CharField(required=False, max_length=180)
    name_en = serializers.CharField(required=False, max_length=180)
    slug = serializers.SlugField(required=False, max_length=160)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    sort_order = serializers.IntegerField(required=False, min_value=0)
    options = ProductOptionWriteSerializer(many=True, required=False)
    variants = ProductVariantWriteSerializer(many=True, required=False, allow_empty=False)


class ProductExcelImportSerializer(serializers.Serializer[Any]):
    file = serializers.FileField(write_only=True)
    apply = serializers.BooleanField(required=False, default=False)

    def validate_file(self, value: Any) -> Any:
        if not str(value.name).lower().endswith(".xlsx"):
            raise serializers.ValidationError("Upload an .xlsx file.")
        if int(value.size) > 5 * 1024 * 1024:
            raise serializers.ValidationError("The Excel file must be 5 MB or smaller.")
        return value


class ProductBulkUpdateSerializer(ProductExcelImportSerializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs.get("apply") and len(str(attrs.get("reason", "")).strip()) < 3:
            raise serializers.ValidationError(
                {"reason": "Provide a reason of at least 3 characters before applying changes."}
            )
        return attrs
