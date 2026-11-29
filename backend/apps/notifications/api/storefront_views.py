from typing import cast

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access_control.api.base import raise_api_validation_error
from apps.accounts.models import CustomerProfile, User
from apps.notifications.api.storefront_serializers import (
    PushDeviceRegistrationSerializer,
    PushDeviceSerializer,
    PushDeviceSummarySerializer,
    PushDeviceUnregisterSerializer,
)
from apps.notifications.models import PushDevice
from apps.notifications.services import deactivate_push_device, register_push_device
from apps.organizations.models import Organization


def _organization(organization_slug: str) -> Organization:
    return get_object_or_404(
        Organization,
        slug=organization_slug.strip().lower(),
        is_active=True,
    )


def _customer(request: Request, organization: Organization) -> CustomerProfile:
    return get_object_or_404(
        CustomerProfile.objects.select_related("user", "organization"),
        organization=organization,
        user=cast(User, request.user),
        is_active=True,
        user__is_active=True,
    )


class StorefrontPushDeviceView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={status.HTTP_200_OK: PushDeviceSummarySerializer})
    def get(self, request: Request, organization_slug: str) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        registrations = PushDevice.objects.filter(
            organization=organization,
            customer=customer,
            is_active=True,
        ).order_by("-last_seen_at", "id")
        return Response(
            {
                "active_count": registrations.count(),
                "registrations": PushDeviceSerializer(registrations, many=True).data,
            }
        )

    @extend_schema(
        request=PushDeviceRegistrationSerializer,
        responses={status.HTTP_200_OK: PushDeviceSerializer},
    )
    def post(self, request: Request, organization_slug: str) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        serializer = PushDeviceRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            device = register_push_device(
                customer=customer,
                installation_id=cast(str, data["installation_id"]),
                language=cast(str, data["language"]),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(PushDeviceSerializer(device).data)

    @extend_schema(
        request=PushDeviceUnregisterSerializer,
        responses={status.HTTP_204_NO_CONTENT: None},
    )
    def delete(self, request: Request, organization_slug: str) -> Response:
        organization = _organization(organization_slug)
        customer = _customer(request, organization)
        serializer = PushDeviceUnregisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deactivate_push_device(
            customer=customer,
            installation_id=cast(str, serializer.validated_data["installation_id"]),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
