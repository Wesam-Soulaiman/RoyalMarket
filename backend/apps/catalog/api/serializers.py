from typing import Any

from rest_framework import serializers

from apps.catalog.models import Brand, Category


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
