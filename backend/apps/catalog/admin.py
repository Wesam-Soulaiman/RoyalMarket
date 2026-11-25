from django.contrib import admin

from apps.catalog.models import Brand, Category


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
