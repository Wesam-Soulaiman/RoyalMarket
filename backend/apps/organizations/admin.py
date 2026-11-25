from django.contrib import admin

from apps.organizations.models import Branch, Organization, Warehouse


class BranchInline(admin.TabularInline):  # type: ignore[type-arg]
    model = Branch
    extra = 0
    fields = ("code", "name_ar", "name_en", "is_default", "is_active")


class WarehouseInline(admin.TabularInline):  # type: ignore[type-arg]
    model = Warehouse
    extra = 0
    fields = ("code", "name_ar", "name_en", "is_default", "is_active")


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ar", "name_en", "slug", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name_ar", "name_en", "slug")
    ordering = ("name_ar", "id")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = (BranchInline,)


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("code", "name_ar", "organization", "is_default", "is_active")
    list_filter = ("organization", "is_default", "is_active")
    search_fields = ("code", "name_ar", "name_en", "organization__name_ar")
    ordering = ("organization__name_ar", "name_ar", "id")
    autocomplete_fields = ("organization",)
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = (WarehouseInline,)


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("code", "name_ar", "branch", "organization", "is_default", "is_active")
    list_filter = ("organization", "branch", "is_default", "is_active")
    search_fields = (
        "code",
        "name_ar",
        "name_en",
        "branch__name_ar",
        "organization__name_ar",
    )
    ordering = ("organization__name_ar", "branch__name_ar", "name_ar", "id")
    autocomplete_fields = ("organization", "branch")
    readonly_fields = ("id", "created_at", "updated_at")
