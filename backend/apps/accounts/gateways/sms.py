import json
from contextlib import AbstractContextManager
from http.client import HTTPResponse
from typing import Protocol, cast
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import structlog
from django.conf import settings

logger = structlog.get_logger(__name__)


class SmsGatewayError(Exception):
    """Raised when an SMS cannot be accepted by the configured provider."""


class SmsGateway(Protocol):
    def send_message(self, phone_number: str, message: str) -> None: ...


class StubSmsGateway:
    def send_message(self, phone_number: str, message: str) -> None:
        logger.info(
            "stub_sms_accepted",
            phone_number=_mask_phone_number(phone_number),
            message_length=len(message),
        )


class HttpSmsGateway:
    def __init__(self, url: str, api_key: str, timeout_seconds: int) -> None:
        if not url or not api_key:
            raise SmsGatewayError("SMS provider is not configured.")

        self.url = url
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def send_message(self, phone_number: str, message: str) -> None:
        payload = json.dumps(
            {"message": message, "to": phone_number},
            ensure_ascii=False,
        ).encode("utf-8")
        request = Request(
            self.url,
            data=payload,
            headers={
                "Authorization": self.api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            response_context = cast(
                AbstractContextManager[HTTPResponse],
                urlopen(request, timeout=self.timeout_seconds),
            )
            with response_context as response:
                status_code = response.status
                response.read()
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            logger.warning(
                "sms_delivery_failed",
                phone_number=_mask_phone_number(phone_number),
                error_type=type(exc).__name__,
            )
            raise SmsGatewayError("SMS provider request failed.") from exc

        if not 200 <= status_code < 300:
            logger.warning(
                "sms_delivery_rejected",
                phone_number=_mask_phone_number(phone_number),
                status_code=status_code,
            )
            raise SmsGatewayError("SMS provider rejected the message.")

        logger.info(
            "sms_delivery_accepted",
            phone_number=_mask_phone_number(phone_number),
            status_code=status_code,
        )


def get_sms_gateway() -> SmsGateway:
    provider = settings.OTP_PROVIDER

    if provider == "stub":
        return StubSmsGateway()
    if provider == "sms_api":
        return HttpSmsGateway(
            url=settings.SMS_URL,
            api_key=settings.SMS_API_KEY,
            timeout_seconds=settings.SMS_TIMEOUT_SECONDS,
        )

    raise SmsGatewayError(f"Unsupported OTP provider: {provider}")


def _mask_phone_number(phone_number: str) -> str:
    if len(phone_number) <= 4:
        return "****"
    return f"{'*' * (len(phone_number) - 4)}{phone_number[-4:]}"
