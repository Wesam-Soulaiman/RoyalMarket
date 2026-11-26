from django.contrib import admin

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


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "name_en", "parent", "organization", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name_ar", "name_en", "slug")
    readonly_fields = (
        "id",
        "organization",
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

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "name_en", "organization", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name_ar", "name_en", "slug")
    readonly_fields = (
        "id",
        "organization",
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

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "name_en", "category", "brand", "organization", "is_active")
    list_filter = ("organization", "is_active", "category", "brand")
    search_fields = ("name_ar", "name_en", "slug", "variants__sku", "variants__barcode")
    readonly_fields = tuple(field.name for field in Product._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "name_ar",
        "product",
        "sku",
        "barcode",
        "sale_price",
        "sale_currency",
        "is_active",
    )
    list_filter = ("organization", "is_active", "unit", "sale_currency")
    search_fields = ("name_ar", "name_en", "sku", "barcode", "product__name_ar")
    readonly_fields = tuple(field.name for field in ProductVariant._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("product", "status", "is_primary", "sort_order", "organization")
    list_filter = ("organization", "status", "is_primary")
    search_fields = ("product__name_ar", "product__name_en", "alt_text_ar", "alt_text_en")
    readonly_fields = tuple(field.name for field in ProductImage._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(ProductOption)
class ProductOptionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "code", "product", "is_required", "is_active")
    list_filter = ("organization", "is_required", "is_active")
    search_fields = ("name_ar", "name_en", "code", "product__name_ar")
    readonly_fields = tuple(field.name for field in ProductOption._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(ProductOptionValue)
class ProductOptionValueAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "code", "option", "color_hex", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name_ar", "name_en", "code", "option__name_ar")
    readonly_fields = tuple(field.name for field in ProductOptionValue._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False


@admin.register(ProductVariantOptionValue)
class ProductVariantOptionValueAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("variant", "option", "value", "organization")
    list_filter = ("organization", "option")
    search_fields = ("variant__name_ar", "option__name_ar", "value__name_ar")
    readonly_fields = tuple(field.name for field in ProductVariantOptionValue._meta.fields)

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return False
