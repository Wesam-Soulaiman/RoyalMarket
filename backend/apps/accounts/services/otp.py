import hashlib
import hmac
import json
import secrets
import time
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from django.conf import settings
from django.core.cache import cache

from apps.accounts.gateways.sms import SmsGateway, SmsGatewayError, get_sms_gateway


class OtpError(Exception):
    """Base class for safe OTP domain errors."""


class OtpInvalidError(OtpError):
    """The challenge is invalid, expired, or contains a wrong code."""


class OtpRateLimitError(OtpError):
    def __init__(self, retry_after: int) -> None:
        super().__init__("OTP rate limit exceeded.")
        self.retry_after = retry_after


class OtpServiceUnavailableError(OtpError):
    """Redis or the SMS gateway is temporarily unavailable."""


class OtpPurpose(StrEnum):
    ACCOUNT_ACTIVATION = "account_activation"
    PASSWORD_RESET = "password_reset"


@dataclass(frozen=True, slots=True)
class OtpRequestResult:
    challenge_id: uuid.UUID
    expires_in: int
    resend_after: int


@dataclass(frozen=True, slots=True)
class OtpVerificationResult:
    phone_number: str
    language: str
    purpose: OtpPurpose


class OtpService:
    def __init__(self, sms_gateway: SmsGateway | None = None) -> None:
        self.sms_gateway = sms_gateway

    def request_code(
        self,
        phone_number: str,
        language: str,
        client_ip: str,
        purpose: OtpPurpose,
    ) -> OtpRequestResult:
        phone_key = _opaque_key(phone_number)
        ip_key = _opaque_key(client_ip)

        self._consume_rate_limit(
            f"otp:rate:phone:{phone_key}",
            settings.OTP_PHONE_RATE_LIMIT,
        )
        self._consume_rate_limit(
            f"otp:rate:ip:{ip_key}",
            settings.OTP_IP_RATE_LIMIT,
        )

        cooldown_key = f"otp:cooldown:{phone_key}"
        cooldown_created = cache.add(
            cooldown_key,
            "1",
            timeout=settings.OTP_RESEND_COOLDOWN_SECONDS,
        )
        if cooldown_created is False:
            raise OtpRateLimitError(settings.OTP_RESEND_COOLDOWN_SECONDS)
        if cooldown_created is not True:
            raise OtpServiceUnavailableError("OTP cache is unavailable.")

        code = self._generate_code()
        challenge_id = uuid.uuid4()
        expires_at = int(time.time()) + settings.OTP_TTL_SECONDS
        challenge_key = _challenge_key(challenge_id)
        active_key = _active_challenge_key(phone_key, purpose)

        previous_challenge_id = cache.get(active_key)
        if isinstance(previous_challenge_id, str):
            cache.delete(_challenge_key(previous_challenge_id))

        payload = json.dumps(
            {
                "phone_number": phone_number,
                "phone_key": phone_key,
                "language": language,
                "purpose": purpose.value,
                "code_digest": _code_digest(challenge_id, phone_number, code, purpose),
                "attempts_remaining": settings.OTP_MAX_VERIFY_ATTEMPTS,
                "expires_at": expires_at,
            },
            separators=(",", ":"),
            sort_keys=True,
        )

        cache.set(challenge_key, payload, timeout=settings.OTP_TTL_SECONDS)
        cache.set(active_key, str(challenge_id), timeout=settings.OTP_TTL_SECONDS)

        if cache.get(challenge_key) != payload or cache.get(active_key) != str(challenge_id):
            self._delete_challenge(challenge_id, phone_key, purpose)
            cache.delete(cooldown_key)
            raise OtpServiceUnavailableError("OTP cache is unavailable.")

        try:
            sms_gateway = self.sms_gateway or get_sms_gateway()
            sms_gateway.send_message(
                phone_number,
                _otp_message(code, language, settings.OTP_TTL_SECONDS),
            )
        except SmsGatewayError as exc:
            self._delete_challenge(challenge_id, phone_key, purpose)
            cache.delete(cooldown_key)
            raise OtpServiceUnavailableError("SMS delivery is unavailable.") from exc

        return OtpRequestResult(
            challenge_id=challenge_id,
            expires_in=settings.OTP_TTL_SECONDS,
            resend_after=settings.OTP_RESEND_COOLDOWN_SECONDS,
        )

    def verify_code(
        self,
        challenge_id: uuid.UUID,
        code: str,
        purpose: OtpPurpose,
    ) -> OtpVerificationResult:
        lock_key = f"otp:lock:{challenge_id}"
        lock_created = cache.add(lock_key, "1", timeout=5)
        if lock_created is not True:
            raise OtpServiceUnavailableError("OTP verification is busy or unavailable.")

        try:
            return self._verify_locked(challenge_id, code, purpose)
        finally:
            cache.delete(lock_key)

    def _verify_locked(
        self,
        challenge_id: uuid.UUID,
        code: str,
        purpose: OtpPurpose,
    ) -> OtpVerificationResult:
        payload = cache.get(_challenge_key(challenge_id))
        if not isinstance(payload, str):
            raise OtpInvalidError("OTP challenge is invalid or expired.")

        try:
            data: dict[str, Any] = json.loads(payload)
            phone_number = str(data["phone_number"])
            phone_key = str(data["phone_key"])
            language = str(data["language"])
            stored_purpose = OtpPurpose(str(data["purpose"]))
            expected_digest = str(data["code_digest"])
            attempts_remaining = int(data["attempts_remaining"])
            expires_at = int(data["expires_at"])
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise OtpServiceUnavailableError("OTP challenge data is invalid.") from exc

        if stored_purpose != purpose:
            raise OtpInvalidError("OTP challenge cannot be used for this operation.")

        active_challenge_id = cache.get(_active_challenge_key(phone_key, purpose))
        if active_challenge_id != str(challenge_id) or expires_at <= int(time.time()):
            self._delete_challenge(challenge_id, phone_key, purpose)
            raise OtpInvalidError("OTP challenge is invalid or expired.")

        supplied_digest = _code_digest(challenge_id, phone_number, code, purpose)
        if not hmac.compare_digest(expected_digest, supplied_digest):
            attempts_remaining -= 1
            if attempts_remaining <= 0:
                self._delete_challenge(challenge_id, phone_key, purpose)
            else:
                data["attempts_remaining"] = attempts_remaining
                remaining_ttl = max(1, expires_at - int(time.time()))
                updated_payload = json.dumps(data, separators=(",", ":"), sort_keys=True)
                cache.set(
                    _challenge_key(challenge_id),
                    updated_payload,
                    timeout=remaining_ttl,
                )
                if cache.get(_challenge_key(challenge_id)) != updated_payload:
                    self._delete_challenge(challenge_id, phone_key, purpose)
                    raise OtpServiceUnavailableError("OTP cache is unavailable.")
            raise OtpInvalidError("OTP challenge is invalid or expired.")

        self._delete_challenge(challenge_id, phone_key, purpose)
        return OtpVerificationResult(
            phone_number=phone_number,
            language=language,
            purpose=purpose,
        )

    def _consume_rate_limit(self, key: str, limit: int) -> None:
        created = cache.add(key, 1, timeout=settings.OTP_RATE_LIMIT_WINDOW_SECONDS)
        if created is True:
            return
        if created is not False:
            raise OtpServiceUnavailableError("OTP cache is unavailable.")

        try:
            request_count = cache.incr(key)
        except (TypeError, ValueError) as exc:
            raise OtpServiceUnavailableError("OTP rate limiter is unavailable.") from exc

        if request_count > limit:
            raise OtpRateLimitError(settings.OTP_RATE_LIMIT_WINDOW_SECONDS)

    def _generate_code(self) -> str:
        if settings.OTP_PROVIDER == "stub":
            code = settings.OTP_STUB_CODE
            if not isinstance(code, str) or len(code) != 6 or not code.isdigit():
                raise OtpServiceUnavailableError("OTP_STUB_CODE must contain six digits.")
            return code

        return str(100000 + secrets.randbelow(900000))

    def _delete_challenge(
        self,
        challenge_id: uuid.UUID | str,
        phone_key: str,
        purpose: OtpPurpose,
    ) -> None:
        cache.delete(_challenge_key(challenge_id))
        active_key = _active_challenge_key(phone_key, purpose)
        if cache.get(active_key) == str(challenge_id):
            cache.delete(active_key)


def _code_digest(
    challenge_id: uuid.UUID,
    phone_number: str,
    code: str,
    purpose: OtpPurpose,
) -> str:
    message = f"{challenge_id}:{phone_number}:{purpose.value}:{code}".encode()
    secret = settings.OTP_HASH_SECRET.encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def _opaque_key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def _challenge_key(challenge_id: uuid.UUID | str) -> str:
    return f"otp:challenge:{challenge_id}"


def _active_challenge_key(phone_key: str, purpose: OtpPurpose) -> str:
    return f"otp:active:{purpose.value}:{phone_key}"


def _otp_message(code: str, language: str, ttl_seconds: int) -> str:
    minutes = max(1, ttl_seconds // 60)
    if language == "en":
        return f"Your RoyalMarket verification code is {code}. It expires in {minutes} minutes."
    return f"رمز التحقق الخاص بك في RoyalMarket هو {code}. صالح لمدة {minutes} دقائق."
