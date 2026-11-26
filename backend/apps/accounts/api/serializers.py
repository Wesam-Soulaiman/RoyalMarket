from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.access_control.services import get_effective_permission_codes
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


class OtpPasswordCompleteSerializer(serializers.Serializer[Any]):
    challenge_id = serializers.UUIDField()
    code = serializers.RegexField(regex=r"^\d{6}$")
    new_password = serializers.CharField(
        min_length=8,
        max_length=128,
        trim_whitespace=False,
        write_only=True,
    )

    def validate_new_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class LoginSerializer(serializers.Serializer[Any]):
    phone_number = serializers.CharField(max_length=32)
    password = serializers.CharField(
        max_length=128,
        trim_whitespace=False,
        write_only=True,
    )

    def validate_phone_number(self, value: str) -> str:
        normalized = normalize_phone_number(value)
        phone_number_validator(normalized)
        return normalized


class UserSessionSerializer(serializers.ModelSerializer[User]):
    employee_memberships = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "phone_number",
            "full_name",
            "preferred_language",
            "is_phone_verified",
            "employee_memberships",
        )
        read_only_fields = fields

    def get_employee_memberships(self, user: User) -> list[dict[str, Any]]:
        memberships: list[dict[str, Any]] = []
        employees = user.employee_profiles.filter(
            is_active=True,
            organization__is_active=True,
        ).select_related("organization", "branch")
        for employee in employees:
            organization = employee.organization
            memberships.append(
                {
                    "employee_id": employee.id,
                    "employee_code": employee.employee_code,
                    "organization": {
                        "id": organization.id,
                        "slug": organization.slug,
                        "name_ar": organization.name_ar,
                        "name_en": organization.name_en,
                    },
                    "branch_id": employee.branch_id,
                    "permission_codes": sorted(get_effective_permission_codes(employee)),
                }
            )
        return memberships


class CsrfTokenSerializer(serializers.Serializer[Any]):
    csrf_token = serializers.CharField()


class DetailSerializer(serializers.Serializer[Any]):
    code = serializers.CharField()
    detail = serializers.CharField()
    retry_after = serializers.IntegerField(required=False)
