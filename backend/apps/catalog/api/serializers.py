from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.catalog.models import Brand, Category, Product, ProductVariant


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


class ProductVariantSerializer(serializers.ModelSerializer[ProductVariant]):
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
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ProductSerializer(serializers.ModelSerializer[Product]):
    category = CategorySummarySerializer(read_only=True)
    brand = BrandSummarySerializer(read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)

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
            "variants",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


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
    variants = ProductVariantWriteSerializer(many=True, required=False, allow_empty=False)
