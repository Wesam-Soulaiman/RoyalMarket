from typing import Any

from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.validators import normalize_phone_number, phone_number_validator


class OtpRequestSerializer(serializers.Serializer[Any]):
    phone_number = serializers.CharField(max_length=32)
    language = serializers.ChoiceField(choices=User.Language.choices, default=User.Language.ARABIC)

    def validate_phone_number(self, value: str) -> str:
        normalized = normalize_phone_number(value)
        phone_number_validator(normalized)
        return normalized


class OtpRequestResponseSerializer(serializers.Serializer[Any]):
    challenge_id = serializers.UUIDField()
    expires_in = serializers.IntegerField()
    resend_after = serializers.IntegerField()


class OtpVerifySerializer(serializers.Serializer[Any]):
    challenge_id = serializers.UUIDField()
    code = serializers.RegexField(regex=r"^\d{6}$")


class UserSessionSerializer(serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = (
            "id",
            "phone_number",
            "full_name",
            "preferred_language",
            "is_phone_verified",
        )
        read_only_fields = fields


class CsrfTokenSerializer(serializers.Serializer[Any]):
    csrf_token = serializers.CharField()


class DetailSerializer(serializers.Serializer[Any]):
    code = serializers.CharField()
    detail = serializers.CharField()
    retry_after = serializers.IntegerField(required=False)
