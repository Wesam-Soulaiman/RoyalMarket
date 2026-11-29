import json
from typing import Any

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import CustomerProfile, EmployeeProfile, User
from apps.organizations.services import create_organization_with_defaults


def _store(slug: str) -> Any:
    return create_organization_with_defaults(
        organization_name_ar=f"متجر {slug}",
        organization_name_en=f"Store {slug}",
        organization_slug=slug,
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


def _account_url(slug: str) -> str:
    return reverse(
        "storefront-accounts-api:account",
        kwargs={"organization_slug": slug},
    )


@pytest.mark.django_db
def test_authenticated_user_can_idempotently_create_store_customer_account() -> None:
    store = _store("royal-market")
    another_store = _store("another-market")
    user = User.objects.create_user(
        phone_number="+963944200001",
        password="RoyalMarket#123",
        is_phone_verified=True,
    )
    client = Client()
    client.force_login(user)

    created_response = client.put(_account_url(store.organization.slug))
    existing_response = client.put(_account_url(store.organization.slug))

    assert created_response.status_code == 201
    assert existing_response.status_code == 200
    assert created_response.json()["phone_number"] == user.phone_number
    assert created_response.json()["organization_slug"] == "royal-market"
    assert CustomerProfile.objects.filter(user=user, organization=store.organization).count() == 1
    assert not CustomerProfile.objects.filter(
        user=user,
        organization=another_store.organization,
    ).exists()
    assert not EmployeeProfile.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_storefront_account_requires_authentication() -> None:
    store = _store("royal-market")

    response = Client().put(_account_url(store.organization.slug))

    assert response.status_code in {401, 403}
    assert not CustomerProfile.objects.exists()


@pytest.mark.django_db
def test_customer_can_update_personal_account_details() -> None:
    store = _store("royal-market")
    user = User.objects.create_user(
        phone_number="+963944200002",
        password="RoyalMarket#123",
        is_phone_verified=True,
    )
    CustomerProfile.objects.create(user=user, organization=store.organization)
    client = Client()
    client.force_login(user)

    response = client.patch(
        _account_url(store.organization.slug),
        data=json.dumps(
            {
                "full_name": "وسام سليمان",
                "preferred_language": "ar",
                "marketing_notifications_enabled": True,
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.full_name == "وسام سليمان"
    assert user.marketing_notifications_enabled
    assert response.json()["full_name"] == "وسام سليمان"
