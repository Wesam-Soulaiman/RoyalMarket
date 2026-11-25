import json
from types import TracebackType
from typing import Self, cast
from unittest.mock import Mock, patch
from urllib.error import URLError
from urllib.request import Request

import pytest

from apps.accounts.gateways.sms import HttpSmsGateway, SmsGatewayError


class FakeResponse:
    status = 202

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None

    def read(self) -> bytes:
        return b"{}"


@patch("apps.accounts.gateways.sms.urlopen", return_value=FakeResponse())
def test_http_sms_gateway_sends_confirmed_provider_contract(mocked_urlopen: Mock) -> None:
    gateway = HttpSmsGateway(
        url="https://sms.example.test/messages",
        api_key="test-api-key",
        timeout_seconds=10,
    )

    gateway.send_message("+963944123456", "Verification code: 123456")

    request = cast(Request, mocked_urlopen.call_args.args[0])
    assert request.full_url == "https://sms.example.test/messages"
    assert request.method == "POST"
    assert request.get_header("Authorization") == "test-api-key"
    assert request.get_header("Content-type") == "application/json"
    assert json.loads(cast(bytes, request.data)) == {
        "message": "Verification code: 123456",
        "to": "+963944123456",
    }
    assert mocked_urlopen.call_args.kwargs["timeout"] == 10


@patch("apps.accounts.gateways.sms.urlopen", side_effect=URLError("offline"))
def test_http_sms_gateway_hides_network_failure(mocked_urlopen: Mock) -> None:
    gateway = HttpSmsGateway(
        url="https://sms.example.test/messages",
        api_key="test-api-key",
        timeout_seconds=10,
    )

    with pytest.raises(SmsGatewayError, match="SMS provider request failed"):
        gateway.send_message("+963944123456", "Verification code: 123456")

    mocked_urlopen.assert_called_once()
