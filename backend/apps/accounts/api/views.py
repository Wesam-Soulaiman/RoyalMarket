import hashlib
import uuid
from typing import Any, cast

from django.conf import settings
from django.contrib.auth import login, logout
from django.core.cache import cache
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
    LoginSerializer,
    OtpPasswordCompleteSerializer,
    OtpRequestResponseSerializer,
    OtpRequestSerializer,
    UserSessionSerializer,
)
from apps.accounts.models import User
from apps.accounts.services.otp import (
    OtpInvalidError,
    OtpPurpose,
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


class AccountActivationRequestView(APIView):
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
        phone_number = cast(str, serializer.validated_data["phone_number"])

        if User.objects.filter(
            phone_number=phone_number,
            is_phone_verified=True,
        ).exists():
            return _dummy_challenge_response()

        return _request_code(
            request=request,
            serializer=serializer,
            purpose=OtpPurpose.ACCOUNT_ACTIVATION,
        )


class AccountActivationCompleteView(APIView):
    authentication_classes = [CsrfEnforcedSessionAuthentication]
    permission_classes = [AllowAny]

    @extend_schema(
        request=OtpPasswordCompleteSerializer,
        responses={
            status.HTTP_200_OK: DetailSerializer,
            status.HTTP_400_BAD_REQUEST: DetailSerializer,
            status.HTTP_409_CONFLICT: DetailSerializer,
            status.HTTP_503_SERVICE_UNAVAILABLE: DetailSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = OtpPasswordCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            verification = OtpService().verify_code(
                challenge_id=serializer.validated_data["challenge_id"],
                code=cast(str, serializer.validated_data["code"]),
                purpose=OtpPurpose.ACCOUNT_ACTIVATION,
            )
        except OtpInvalidError:
            return _invalid_otp_response()
        except OtpServiceUnavailableError:
            return _otp_unavailable_response()

        new_password = cast(str, serializer.validated_data["new_password"])
        with transaction.atomic():
            user = (
                User.objects.select_for_update()
                .filter(phone_number=verification.phone_number)
                .first()
            )
            if user is not None and user.is_phone_verified:
                return Response(
                    {
                        "code": "account_already_activated",
                        "detail": "This phone number is already activated.",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            if user is None:
                user = User.objects.create_user(
                    phone_number=verification.phone_number,
                    password=new_password,
                    preferred_language=verification.language,
                    is_phone_verified=True,
                )
            else:
                user.set_password(new_password)
                user.preferred_language = verification.language
                user.is_phone_verified = True
                user.save(
                    update_fields=(
                        "password",
                        "preferred_language",
                        "is_phone_verified",
                    )
                )

        return Response(
            {
                "code": "account_activated",
                "detail": "The phone number was verified. You can now sign in.",
            }
        )


class PasswordResetRequestView(APIView):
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
        phone_number = cast(str, serializer.validated_data["phone_number"])

        if not User.objects.filter(
            phone_number=phone_number,
            is_phone_verified=True,
            is_active=True,
        ).exists():
            return _dummy_challenge_response()

        return _request_code(
            request=request,
            serializer=serializer,
            purpose=OtpPurpose.PASSWORD_RESET,
        )


class PasswordResetCompleteView(APIView):
    authentication_classes = [CsrfEnforcedSessionAuthentication]
    permission_classes = [AllowAny]

    @extend_schema(
        request=OtpPasswordCompleteSerializer,
        responses={
            status.HTTP_200_OK: DetailSerializer,
            status.HTTP_400_BAD_REQUEST: DetailSerializer,
            status.HTTP_503_SERVICE_UNAVAILABLE: DetailSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = OtpPasswordCompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            verification = OtpService().verify_code(
                challenge_id=serializer.validated_data["challenge_id"],
                code=cast(str, serializer.validated_data["code"]),
                purpose=OtpPurpose.PASSWORD_RESET,
            )
        except OtpInvalidError:
            return _invalid_otp_response()
        except OtpServiceUnavailableError:
            return _otp_unavailable_response()

        user = User.objects.filter(
            phone_number=verification.phone_number,
            is_phone_verified=True,
            is_active=True,
        ).first()
        if user is None:
            return _invalid_otp_response()

        user.set_password(cast(str, serializer.validated_data["new_password"]))
        user.save(update_fields=("password",))
        return Response(
            {
                "code": "password_reset",
                "detail": "The password was reset. You can now sign in.",
            }
        )


class LoginView(APIView):
    authentication_classes = [CsrfEnforcedSessionAuthentication]
    permission_classes = [AllowAny]

    @extend_schema(
        request=LoginSerializer,
        responses={
            status.HTTP_200_OK: UserSessionSerializer,
            status.HTTP_400_BAD_REQUEST: DetailSerializer,
            status.HTTP_403_FORBIDDEN: DetailSerializer,
            status.HTTP_429_TOO_MANY_REQUESTS: DetailSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone_number = cast(str, serializer.validated_data["phone_number"])
        password = cast(str, serializer.validated_data["password"])
        attempt_key = _login_attempt_key(phone_number, _client_ip(request))
        if _login_is_rate_limited(attempt_key):
            return Response(
                {
                    "code": "login_rate_limited",
                    "detail": "Too many failed sign-in attempts. Try again later.",
                    "retry_after": settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)},
            )

        user = User.objects.filter(phone_number=phone_number).first()

        if user is None or not user.check_password(password):
            _record_failed_login(attempt_key)
            return Response(
                {
                    "code": "invalid_credentials",
                    "detail": "The phone number or password is incorrect.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not user.is_active:
            return Response(
                {"code": "account_inactive", "detail": "This account is inactive."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not user.is_phone_verified:
            return Response(
                {
                    "code": "phone_not_verified",
                    "detail": "Verify this phone number before signing in.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        cache.delete(attempt_key)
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

    @extend_schema(request=None, responses={status.HTTP_200_OK: DetailSerializer})
    def post(self, request: Request) -> Response:
        logout(request._request)
        return Response({"code": "logged_out", "detail": "Session ended."})


def _request_code(
    request: Request,
    serializer: OtpRequestSerializer,
    purpose: OtpPurpose,
) -> Response:
    try:
        result = OtpService().request_code(
            phone_number=cast(str, serializer.validated_data["phone_number"]),
            language=cast(str, serializer.validated_data["language"]),
            client_ip=_client_ip(request),
            purpose=purpose,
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
        return _otp_unavailable_response()

    return Response(
        {
            "challenge_id": result.challenge_id,
            "expires_in": result.expires_in,
            "resend_after": result.resend_after,
        },
        status=status.HTTP_202_ACCEPTED,
    )


def _dummy_challenge_response() -> Response:
    return Response(
        {
            "challenge_id": uuid.uuid4(),
            "expires_in": settings.OTP_TTL_SECONDS,
            "resend_after": settings.OTP_RESEND_COOLDOWN_SECONDS,
        },
        status=status.HTTP_202_ACCEPTED,
    )


def _invalid_otp_response() -> Response:
    return Response(
        {
            "code": "otp_invalid_or_expired",
            "detail": "The verification code is invalid or expired.",
        },
        status=status.HTTP_400_BAD_REQUEST,
    )


def _otp_unavailable_response() -> Response:
    return Response(
        {
            "code": "otp_service_unavailable",
            "detail": "Verification messages are temporarily unavailable.",
        },
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def _client_ip(request: Request) -> str:
    return str(request.META.get("REMOTE_ADDR", "unknown"))


def _login_attempt_key(phone_number: str, client_ip: str) -> str:
    digest = hashlib.sha256(f"{phone_number}:{client_ip}".encode()).hexdigest()[:32]
    return f"auth:login-attempts:{digest}"


def _login_is_rate_limited(key: str) -> bool:
    attempts = cache.get(key, 0)
    return isinstance(attempts, int) and attempts >= settings.LOGIN_MAX_ATTEMPTS


def _record_failed_login(key: str) -> None:
    created = cache.add(key, 1, timeout=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
    if created is not False:
        return
    try:
        cache.incr(key)
    except (TypeError, ValueError):
        return
