from typing import Any

from rest_framework import serializers

from apps.accounts.models import User


class StorefrontAccountSerializer(serializers.Serializer[Any]):
    profile_id = serializers.UUIDField()
    phone_number = serializers.CharField()
    full_name = serializers.CharField(allow_blank=True)
    preferred_language = serializers.ChoiceField(choices=User.Language.choices)
    marketing_notifications_enabled = serializers.BooleanField()
    organization_id = serializers.UUIDField()
    organization_slug = serializers.CharField()
    organization_name_ar = serializers.CharField()
    organization_name_en = serializers.CharField()


class StorefrontAccountUpdateSerializer(serializers.Serializer[Any]):
    full_name = serializers.CharField(
        max_length=150,
        allow_blank=True,
        trim_whitespace=True,
        required=False,
    )
    preferred_language = serializers.ChoiceField(
        choices=User.Language.choices,
        required=False,
    )
    marketing_notifications_enabled = serializers.BooleanField(required=False)
