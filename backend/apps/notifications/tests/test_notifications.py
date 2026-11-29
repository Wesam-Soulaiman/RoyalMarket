import json
from io import StringIO
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.services.profiles import get_or_create_customer_profile
from apps.notifications.gateways import PushSendResult, PushTarget
from apps.notifications.models import PushDelivery, PushDevice, PushNotification
from apps.notifications.tasks import send_push_notification
from apps.organizations.services import create_organization_with_defaults


def _store() -> Any:
    return create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


def _user(phone_number: str) -> User:
    return User.objects.create_user(
        phone_number=phone_number,
        password="RoyalMarket#123",
        is_phone_verified=True,
    )


def _url() -> str:
    return reverse(
        "storefront-notifications-api:push-device",
        kwargs={"organization_slug": "royal-market"},
    )


@pytest.mark.django_db
def test_customer_registration_is_idempotent_reassignable_and_scoped() -> None:
    store = _store()
    first_user = _user("+963944500001")
    second_user = _user("+963944500002")
    first_customer, _created = get_or_create_customer_profile(
        user=first_user,
        organization=store.organization,
    )
    second_customer, _created = get_or_create_customer_profile(
        user=second_user,
        organization=store.organization,
    )
    payload = {"installation_id": "fid-web-browser-001", "language": "ar"}
    client = Client()
    client.force_login(first_user)

    created = client.post(_url(), data=json.dumps(payload), content_type="application/json")
    payload["language"] = "en"
    repeated = client.post(_url(), data=json.dumps(payload), content_type="application/json")

    assert created.status_code == 200
    assert repeated.status_code == 200
    assert PushDevice.objects.count() == 1
    device = PushDevice.objects.get()
    assert device.customer == first_customer
    assert device.language == PushDevice.Language.ENGLISH

    client.force_login(second_user)
    reassigned = client.post(_url(), data=json.dumps(payload), content_type="application/json")
    device.refresh_from_db()
    assert reassigned.status_code == 200
    assert device.customer == second_customer

    client.force_login(first_user)
    unrelated_delete = client.delete(
        _url(),
        data=json.dumps({"installation_id": payload["installation_id"]}),
        content_type="application/json",
    )
    device.refresh_from_db()
    assert unrelated_delete.status_code == 204
    assert device.is_active is True

    client.force_login(second_user)
    deleted = client.delete(
        _url(),
        data=json.dumps({"installation_id": payload["installation_id"]}),
        content_type="application/json",
    )
    device.refresh_from_db()
    assert deleted.status_code == 204
    assert device.is_active is False


@pytest.mark.django_db
def test_push_device_api_requires_authentication() -> None:
    _store()
    assert Client().get(_url()).status_code == 403


@pytest.mark.django_db
def test_notification_rejects_external_click_path() -> None:
    store = _store()
    user = _user("+963944500004")
    customer, _created = get_or_create_customer_profile(
        user=user,
        organization=store.organization,
    )
    notification = PushNotification(
        organization=store.organization,
        customer=customer,
        event_key="test:push:external-path",
        kind=PushNotification.Kind.MARKETING,
        title_ar="عرض",
        title_en="Offer",
        body_ar="تفاصيل",
        body_en="Details",
        path="https://attacker.example/phishing",
    )

    with pytest.raises(ValidationError, match="internal absolute path"):
        notification.full_clean()


class FakeGateway:
    def send(self, targets: list[PushTarget]) -> list[PushSendResult]:
        return [
            PushSendResult(
                installation_id=target.installation_id,
                success=index == 0,
                message_id="projects/demo/messages/success" if index == 0 else "",
                error_code="NOT_FOUND" if index == 1 else "",
                error_message="Installation is unregistered" if index == 1 else "",
                invalid_registration=index == 1,
            )
            for index, target in enumerate(targets)
        ]


@pytest.mark.django_db
def test_push_task_records_each_result_and_disables_invalid_registration(
    monkeypatch: pytest.MonkeyPatch,
    settings: Any,
) -> None:
    settings.FCM_ENABLED = True
    settings.STOREFRONT_PUBLIC_URL = "https://royal.example"
    store = _store()
    user = _user("+963944500003")
    customer, _created = get_or_create_customer_profile(
        user=user,
        organization=store.organization,
    )
    for index in range(2):
        PushDevice.objects.create(
            organization=store.organization,
            customer=customer,
            installation_id=f"fid-web-{index}",
            language=PushDevice.Language.ARABIC,
        )
    notification = PushNotification(
        organization=store.organization,
        customer=customer,
        event_key="test:push:delivery-results",
        kind=PushNotification.Kind.MARKETING,
        title_ar="عرض جديد",
        title_en="New offer",
        body_ar="تفاصيل العرض",
        body_en="Offer details",
        path="/products?offers=true",
    )
    notification.full_clean()
    notification.save()
    monkeypatch.setattr("apps.notifications.tasks.get_push_gateway", lambda: FakeGateway())

    send_push_notification.run(str(notification.id))

    notification.refresh_from_db()
    assert notification.status == PushNotification.Status.PARTIALLY_SENT
    assert notification.target_count == 2
    assert notification.success_count == 1
    assert notification.failure_count == 1
    assert PushDelivery.objects.filter(status=PushDelivery.Status.SENT).count() == 1
    assert PushDelivery.objects.filter(status=PushDelivery.Status.FAILED).count() == 1
    assert (
        PushDevice.objects.filter(is_active=False, last_error__icontains="unregistered").count()
        == 1
    )


@pytest.mark.django_db
def test_notification_seeder_is_idempotent() -> None:
    store = _store()

    call_command(
        "seed_notifications",
        organization_slug=store.organization.slug,
        stdout=StringIO(),
    )
    call_command(
        "seed_notifications",
        organization_slug=store.organization.slug,
        stdout=StringIO(),
    )

    assert (
        PushDevice.objects.filter(
            organization=store.organization,
            installation_id=f"seed-fid-{store.organization.slug}-web",
            is_active=False,
        ).count()
        == 1
    )
    assert (
        PushNotification.objects.filter(
            organization=store.organization,
            event_key=f"seed:notification:{store.organization.slug}",
            status=PushNotification.Status.DISABLED,
        ).count()
        == 1
    )
