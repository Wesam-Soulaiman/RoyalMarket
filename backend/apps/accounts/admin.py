from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.forms import UserChangeForm, UserCreationForm
from apps.accounts.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):  # type: ignore[type-arg]
    add_form = UserCreationForm
    form = UserChangeForm
    model = User

    list_display = (
        "phone_number",
        "full_name",
        "preferred_language",
        "is_phone_verified",
        "is_staff",
        "is_active",
    )
    list_filter = ("is_staff", "is_active", "is_phone_verified", "preferred_language")
    ordering = ("phone_number",)
    search_fields = ("phone_number", "full_name", "email")
    readonly_fields = ("last_login", "date_joined")

    fieldsets = (
        (None, {"fields": ("phone_number", "password")}),
        (
            "Personal information",
            {
                "fields": (
                    "full_name",
                    "email",
                    "preferred_language",
                    "is_phone_verified",
                    "marketing_notifications_enabled",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "phone_number",
                    "full_name",
                    "preferred_language",
                    "password1",
                    "password2",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )
