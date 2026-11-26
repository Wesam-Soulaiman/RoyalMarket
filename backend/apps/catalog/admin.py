from django.contrib import admin

from apps.catalog.models import Brand, Category, Product, ProductVariant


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
