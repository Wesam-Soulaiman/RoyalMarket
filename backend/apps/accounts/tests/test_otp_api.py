import json

import pytest
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse

from apps.accounts.models import User

TEST_CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "otp-api-tests",
    }
}


def _csrf_client() -> tuple[Client, str]:
    client = Client(enforce_csrf_checks=True)
    response = client.get(reverse("accounts-api:csrf"))
    return client, str(response.json()["csrf_token"])


@override_settings(
    CACHES=TEST_CACHES,
    OTP_PROVIDER="stub",
    OTP_STUB_CODE="123456",
)
@pytest.mark.django_db
def test_otp_verification_creates_user_and_session() -> None:
    cache.clear()
    client, csrf_token = _csrf_client()

    request_response = client.post(
        reverse("accounts-api:otp-request"),
        data=json.dumps({"phone_number": "+963944100001", "language": "ar"}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert request_response.status_code == 202
    assert not User.objects.filter(phone_number="+963944100001").exists()

    verify_response = client.post(
        reverse("accounts-api:otp-verify"),
        data=json.dumps(
            {
                "challenge_id": request_response.json()["challenge_id"],
                "code": "123456",
            }
        ),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert verify_response.status_code == 200
    assert verify_response.json()["phone_number"] == "+963944100001"
    assert User.objects.get(phone_number="+963944100001").is_phone_verified

    me_response = client.get(reverse("accounts-api:me"))
    assert me_response.status_code == 200
    assert me_response.json()["phone_number"] == "+963944100001"


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_otp_request_requires_csrf_token() -> None:
    cache.clear()
    client = Client(enforce_csrf_checks=True)

    response = client.post(
        reverse("accounts-api:otp-request"),
        data=json.dumps({"phone_number": "+963944100002", "language": "en"}),
        content_type="application/json",
    )

    assert response.status_code == 403


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_wrong_otp_does_not_create_user() -> None:
    cache.clear()
    client, csrf_token = _csrf_client()
    request_response = client.post(
        reverse("accounts-api:otp-request"),
        data=json.dumps({"phone_number": "+963944100003", "language": "ar"}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    response = client.post(
        reverse("accounts-api:otp-verify"),
        data=json.dumps(
            {
                "challenge_id": request_response.json()["challenge_id"],
                "code": "000000",
            }
        ),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 400
    assert not User.objects.filter(phone_number="+963944100003").exists()
