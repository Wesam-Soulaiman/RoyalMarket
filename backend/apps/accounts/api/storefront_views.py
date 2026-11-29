from typing import Any, cast

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers import DetailSerializer
from apps.accounts.api.storefront_serializers import (
    StorefrontAccountSerializer,
    StorefrontAccountUpdateSerializer,
)
from apps.accounts.models import CustomerProfile, User
from apps.accounts.services.profiles import get_or_create_customer_profile
from apps.organizations.models import Organization


class StorefrontCustomerAccountView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={
            status.HTTP_200_OK: StorefrontAccountSerializer,
            status.HTTP_404_NOT_FOUND: DetailSerializer,
        }
    )
    def get(self, request: Request, organization_slug: str) -> Response:
        profile = self._active_profile(request, organization_slug)
        if profile is None:
            return Response(
                {
                    "code": "customer_account_not_found",
                    "detail": "This user does not have a customer account for the store.",
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(StorefrontAccountSerializer(self._account_data(profile)).data)

    @extend_schema(
        request=None,
        responses={
            status.HTTP_200_OK: StorefrontAccountSerializer,
            status.HTTP_201_CREATED: StorefrontAccountSerializer,
            status.HTTP_403_FORBIDDEN: DetailSerializer,
        },
    )
    def put(self, request: Request, organization_slug: str) -> Response:
        organization = self._organization(organization_slug)
        user = cast(User, request.user)
        profile, created = get_or_create_customer_profile(
            user=user,
            organization=organization,
        )
        if not profile.is_active:
            return self._inactive_response()
        return Response(
            StorefrontAccountSerializer(self._account_data(profile)).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(
        request=StorefrontAccountUpdateSerializer,
        responses={
            status.HTTP_200_OK: StorefrontAccountSerializer,
            status.HTTP_403_FORBIDDEN: DetailSerializer,
            status.HTTP_404_NOT_FOUND: DetailSerializer,
        },
    )
    def patch(self, request: Request, organization_slug: str) -> Response:
        serializer = StorefrontAccountUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = self._active_profile(request, organization_slug)
        if profile is None:
            return Response(
                {
                    "code": "customer_account_not_found",
                    "detail": "This user does not have a customer account for the store.",
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=profile.user_id)
            changed_fields: list[str] = []
            for field in (
                "full_name",
                "preferred_language",
                "marketing_notifications_enabled",
            ):
                if field not in serializer.validated_data:
                    continue
                value = serializer.validated_data[field]
                if getattr(user, field) == value:
                    continue
                setattr(user, field, value)
                changed_fields.append(field)
            if changed_fields:
                user.full_clean(exclude=("password",))
                user.save(update_fields=changed_fields)
            profile.user = user

        return Response(StorefrontAccountSerializer(self._account_data(profile)).data)

    def _active_profile(
        self,
        request: Request,
        organization_slug: str,
    ) -> CustomerProfile | None:
        organization = self._organization(organization_slug)
        profile = (
            CustomerProfile.objects.select_related("organization", "user")
            .filter(
                organization=organization,
                user=cast(User, request.user),
            )
            .first()
        )
        if profile is not None and not profile.is_active:
            return None
        return profile

    @staticmethod
    def _organization(organization_slug: str) -> Organization:
        return get_object_or_404(
            Organization,
            slug=organization_slug.strip().lower(),
            is_active=True,
        )

    @staticmethod
    def _account_data(profile: CustomerProfile) -> dict[str, Any]:
        user = profile.user
        organization = profile.organization
        return {
            "profile_id": profile.id,
            "phone_number": user.phone_number,
            "full_name": user.full_name,
            "preferred_language": user.preferred_language,
            "marketing_notifications_enabled": user.marketing_notifications_enabled,
            "organization_id": organization.id,
            "organization_slug": organization.slug,
            "organization_name_ar": organization.name_ar,
            "organization_name_en": organization.name_en,
        }

    @staticmethod
    def _inactive_response() -> Response:
        return Response(
            {
                "code": "customer_account_inactive",
                "detail": "This customer account is inactive.",
            },
            status=status.HTTP_403_FORBIDDEN,
        )
