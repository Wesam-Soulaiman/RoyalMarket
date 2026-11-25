from typing import Any, cast

from django.conf import settings
from django.contrib.auth import login, logout
from django.db import transaction
from django.middleware.csrf import get_token
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from drf_spectacular.openapi import AutoSchema
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers import (
    CsrfTokenSerializer,
    DetailSerializer,
    OtpRequestResponseSerializer,
    OtpRequestSerializer,
    OtpVerifySerializer,
    UserSessionSerializer,
)
from apps.accounts.models import User
from apps.accounts.services.otp import (
    OtpInvalidError,
    OtpRateLimitError,
    OtpService,
    OtpServiceUnavailableError,
)


class CsrfEnforcedSessionAuthentication(SessionAuthentication):
    def authenticate(self, request: Request) -> Any:
        self.enforce_csrf(request)
        return super().authenticate(request)


class CsrfSessionAuthenticationScheme(  # type: ignore[no-untyped-call]
    OpenApiAuthenticationExtension
):
    target_class = "apps.accounts.api.views.CsrfEnforcedSessionAuthentication"
    name = "csrfCookieAuth"

    def get_security_definition(self, _auto_schema: AutoSchema) -> dict[str, str]:
        return {
            "type": "apiKey",
            "in": "cookie",
            "name": settings.SESSION_COOKIE_NAME,
        }


class CsrfTokenView(APIView):
    authentication_classes: list[type[SessionAuthentication]] = []
    permission_classes = [AllowAny]

    @extend_schema(responses={status.HTTP_200_OK: CsrfTokenSerializer})
    def get(self, request: Request) -> Response:
        return Response({"csrf_token": get_token(request._request)})


class OtpRequestView(APIView):
    authentication_classes = [CsrfEnforcedSessionAuthentication]
    permission_classes = [AllowAny]

    @extend_schema(
        request=OtpRequestSerializer,
        responses={
            status.HTTP_202_ACCEPTED: OtpRequestResponseSerializer,
            status.HTTP_429_TOO_MANY_REQUESTS: DetailSerializer,
            status.HTTP_503_SERVICE_UNAVAILABLE: DetailSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = OtpRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = OtpService().request_code(
                phone_number=cast(str, serializer.validated_data["phone_number"]),
                language=cast(str, serializer.validated_data["language"]),
                client_ip=_client_ip(request),
            )
        except OtpRateLimitError as exc:
            return Response(
                {
                    "code": "otp_rate_limited",
                    "detail": "Please wait before requesting another verification code.",
                    "retry_after": exc.retry_after,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(exc.retry_after)},
            )
        except OtpServiceUnavailableError:
            return Response(
                {
                    "code": "otp_service_unavailable",
                    "detail": "Verification messages are temporarily unavailable.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "challenge_id": result.challenge_id,
                "expires_in": result.expires_in,
                "resend_after": result.resend_after,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class OtpVerifyView(APIView):
    authentication_classes = [CsrfEnforcedSessionAuthentication]
    permission_classes = [AllowAny]

    @extend_schema(
        request=OtpVerifySerializer,
        responses={
            status.HTTP_200_OK: UserSessionSerializer,
            status.HTTP_400_BAD_REQUEST: DetailSerializer,
            status.HTTP_503_SERVICE_UNAVAILABLE: DetailSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = OtpVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            verification = OtpService().verify_code(
                challenge_id=serializer.validated_data["challenge_id"],
                code=cast(str, serializer.validated_data["code"]),
            )
        except OtpInvalidError:
            return Response(
                {
                    "code": "otp_invalid_or_expired",
                    "detail": "The verification code is invalid or expired.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except OtpServiceUnavailableError:
            return Response(
                {
                    "code": "otp_service_unavailable",
                    "detail": "Verification is temporarily unavailable.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        with transaction.atomic():
            user, _created = User.objects.get_or_create(
                phone_number=verification.phone_number,
                defaults={
                    "is_phone_verified": True,
                    "preferred_language": verification.language,
                },
            )
            changed_fields: list[str] = []
            if not user.is_phone_verified:
                user.is_phone_verified = True
                changed_fields.append("is_phone_verified")
            if user.preferred_language != verification.language:
                user.preferred_language = verification.language
                changed_fields.append("preferred_language")
            if changed_fields:
                user.save(update_fields=changed_fields)

        login(request._request, user, backend="django.contrib.auth.backends.ModelBackend")
        return Response(UserSessionSerializer(user).data)


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={status.HTTP_200_OK: UserSessionSerializer})
    def get(self, request: Request) -> Response:
        user = cast(User, request.user)
        return Response(UserSessionSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None,
        responses={status.HTTP_200_OK: DetailSerializer},
    )
    def post(self, request: Request) -> Response:
        logout(request._request)
        return Response({"code": "logged_out", "detail": "Session ended."})


def _client_ip(request: Request) -> str:
    return str(request.META.get("REMOTE_ADDR", "unknown"))
