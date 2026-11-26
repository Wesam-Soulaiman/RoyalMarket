import json
from typing import Any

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
VALID_PASSWORD = "RoyalMarket#123"
NEW_PASSWORD = "RoyalMarket#456"


def _csrf_client() -> tuple[Client, str]:
    client = Client(enforce_csrf_checks=True)
    response = client.get(reverse("accounts-api:csrf"))
    return client, str(response.json()["csrf_token"])


def _post_json(
    client: Client,
    csrf_token: str,
    url_name: str,
    payload: dict[str, Any],
) -> Any:
    return client.post(
        reverse(f"accounts-api:{url_name}"),
        data=json.dumps(payload),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_activation_verifies_phone_and_password_login_creates_session() -> None:
    cache.clear()
    client, csrf_token = _csrf_client()

    request_response = _post_json(
        client,
        csrf_token,
        "activation-request",
        {"phone_number": "+963944100001", "language": "ar"},
    )
    assert request_response.status_code == 202

    complete_response = _post_json(
        client,
        csrf_token,
        "activation-complete",
        {
            "challenge_id": request_response.json()["challenge_id"],
            "code": "123456",
            "new_password": VALID_PASSWORD,
        },
    )
    assert complete_response.status_code == 200

    user = User.objects.get(phone_number="+963944100001")
    assert user.is_phone_verified
    assert user.check_password(VALID_PASSWORD)
    assert client.get(reverse("accounts-api:me")).status_code in {401, 403}

    login_response = _post_json(
        client,
        csrf_token,
        "login",
        {"phone_number": "+963944100001", "password": VALID_PASSWORD},
    )
    assert login_response.status_code == 200
    assert login_response.json()["phone_number"] == "+963944100001"
    assert client.get(reverse("accounts-api:me")).status_code == 200


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_unverified_phone_cannot_log_in() -> None:
    User.objects.create_user(
        phone_number="+963944100002",
        password=VALID_PASSWORD,
        is_phone_verified=False,
    )
    client, csrf_token = _csrf_client()

    response = _post_json(
        client,
        csrf_token,
        "login",
        {"phone_number": "+963944100002", "password": VALID_PASSWORD},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "phone_not_verified"


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_password_reset_changes_password_and_invalidates_old_session() -> None:
    cache.clear()
    user = User.objects.create_user(
        phone_number="+963944100003",
        password=VALID_PASSWORD,
        is_phone_verified=True,
    )
    authenticated_client, authenticated_csrf = _csrf_client()
    login_response = _post_json(
        authenticated_client,
        authenticated_csrf,
        "login",
        {"phone_number": user.phone_number, "password": VALID_PASSWORD},
    )
    assert login_response.status_code == 200

    reset_client, reset_csrf = _csrf_client()
    request_response = _post_json(
        reset_client,
        reset_csrf,
        "password-reset-request",
        {"phone_number": user.phone_number, "language": "en"},
    )
    complete_response = _post_json(
        reset_client,
        reset_csrf,
        "password-reset-complete",
        {
            "challenge_id": request_response.json()["challenge_id"],
            "code": "123456",
            "new_password": NEW_PASSWORD,
        },
    )

    assert complete_response.status_code == 200
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    assert authenticated_client.get(reverse("accounts-api:me")).status_code in {401, 403}

    old_password_response = _post_json(
        reset_client,
        reset_csrf,
        "login",
        {"phone_number": user.phone_number, "password": VALID_PASSWORD},
    )
    assert old_password_response.status_code == 400

    new_password_response = _post_json(
        reset_client,
        reset_csrf,
        "login",
        {"phone_number": user.phone_number, "password": NEW_PASSWORD},
    )
    assert new_password_response.status_code == 200


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_activation_code_cannot_reset_password() -> None:
    cache.clear()
    client, csrf_token = _csrf_client()
    request_response = _post_json(
        client,
        csrf_token,
        "activation-request",
        {"phone_number": "+963944100004", "language": "ar"},
    )

    response = _post_json(
        client,
        csrf_token,
        "password-reset-complete",
        {
            "challenge_id": request_response.json()["challenge_id"],
            "code": "123456",
            "new_password": VALID_PASSWORD,
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == "otp_invalid_or_expired"
    assert not User.objects.filter(phone_number="+963944100004").exists()


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_wrong_activation_code_does_not_create_user() -> None:
    cache.clear()
    client, csrf_token = _csrf_client()
    request_response = _post_json(
        client,
        csrf_token,
        "activation-request",
        {"phone_number": "+963944100005", "language": "ar"},
    )

    response = _post_json(
        client,
        csrf_token,
        "activation-complete",
        {
            "challenge_id": request_response.json()["challenge_id"],
            "code": "000000",
            "new_password": VALID_PASSWORD,
        },
    )

    assert response.status_code == 400
    assert not User.objects.filter(phone_number="+963944100005").exists()


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_activation_completes_a_precreated_employee_user() -> None:
    cache.clear()
    user = User.objects.create_user(
        phone_number="+963944100008",
        password=None,
        full_name="Existing Employee",
        is_phone_verified=False,
    )
    original_user_id = user.id
    client, csrf_token = _csrf_client()
    request_response = _post_json(
        client,
        csrf_token,
        "activation-request",
        {"phone_number": user.phone_number, "language": "ar"},
    )

    complete_response = _post_json(
        client,
        csrf_token,
        "activation-complete",
        {
            "challenge_id": request_response.json()["challenge_id"],
            "code": "123456",
            "new_password": VALID_PASSWORD,
        },
    )

    assert complete_response.status_code == 200
    user.refresh_from_db()
    assert user.id == original_user_id
    assert user.full_name == "Existing Employee"
    assert user.is_phone_verified
    assert user.check_password(VALID_PASSWORD)
    assert User.objects.filter(phone_number=user.phone_number).count() == 1


@override_settings(CACHES=TEST_CACHES, OTP_PROVIDER="stub", OTP_STUB_CODE="123456")
@pytest.mark.django_db
def test_activation_request_requires_csrf_token() -> None:
    cache.clear()
    client = Client(enforce_csrf_checks=True)

    response = client.post(
        reverse("accounts-api:activation-request"),
        data=json.dumps({"phone_number": "+963944100006", "language": "en"}),
        content_type="application/json",
    )

    assert response.status_code == 403


@override_settings(
    CACHES=TEST_CACHES,
    LOGIN_MAX_ATTEMPTS=2,
    LOGIN_RATE_LIMIT_WINDOW_SECONDS=900,
)
@pytest.mark.django_db
def test_login_is_rate_limited_after_repeated_failures() -> None:
    cache.clear()
    user = User.objects.create_user(
        phone_number="+963944100007",
        password=VALID_PASSWORD,
        is_phone_verified=True,
    )
    client, csrf_token = _csrf_client()
    payload = {"phone_number": user.phone_number, "password": "WrongPassword#1"}

    assert _post_json(client, csrf_token, "login", payload).status_code == 400
    assert _post_json(client, csrf_token, "login", payload).status_code == 400
    limited_response = _post_json(client, csrf_token, "login", payload)

    assert limited_response.status_code == 429
    assert limited_response.json()["code"] == "login_rate_limited"
