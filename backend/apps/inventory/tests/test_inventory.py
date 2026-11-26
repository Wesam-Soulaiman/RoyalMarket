import json
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.catalog.models import ProductVariant
from apps.catalog.services import VariantInput, create_category, create_product
from apps.inventory.models import InventoryBalance, StockMovement
from apps.inventory.services import (
    commit_reserved_sale,
    record_direct_sale,
    release_stock,
    reserve_stock,
    set_opening_balance,
)
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _store(slug: str = "royal-market") -> OrganizationSetup:
    return create_organization_with_defaults(
        organization_name_ar=f"Store {slug}",
        organization_name_en=f"Store {slug}",
        organization_slug=slug,
        branch_name_ar="Main Branch",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="Main Warehouse",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


def _product_variant(store: OrganizationSetup, sequence: int = 1) -> ProductVariant:
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar=f"Category {sequence}",
        name_en=f"Category {sequence}",
        slug=f"category-{sequence}",
    )
    product = create_product(
        organization=store.organization,
        category=category,
        brand=None,
        name_ar=f"Product {sequence}",
        name_en=f"Product {sequence}",
        slug=f"product-{sequence}",
        variants=(
            VariantInput(
                name_ar="One piece",
                name_en="One piece",
                sku=f"SKU-{sequence}",
                barcode=f"10000000000{sequence}",
                unit=ProductVariant.Unit.PIECE,
                unit_value=Decimal("1.000"),
                sale_type=ProductVariant.SaleType.UNIT,
                sale_price=Decimal("2.00"),
                sale_currency=ProductVariant.Currency.USD,
                offer_price=None,
                purchase_cost_usd=Decimal("1.0000"),
                sort_order=0,
                is_default=True,
                is_active=True,
            ),
        ),
    )
    return product.variants.get()


def _employee(store: OrganizationSetup) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number="+963977550001",
        full_name="Inventory Manager",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="INV-001",
    )


def _json_request(
    client: Client,
    method: str,
    url: str,
    data: dict[str, object],
) -> Any:
    return getattr(client, method)(
        url,
        data=json.dumps(data),
        content_type="application/json",
    )


@pytest.mark.django_db
def test_product_variant_gets_balance_and_stock_flow_prevents_overselling() -> None:
    store = _store()
    variant = _product_variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)

    set_opening_balance(balance, quantity="10", reason="Initial count")
    balance.refresh_from_db()
    assert balance.on_hand == Decimal("10.000")
    assert balance.available == Decimal("10.000")

    balance, _reservation = reserve_stock(balance, quantity="6", reason="Order reservation")
    assert balance.on_hand == Decimal("10.000")
    assert balance.reserved == Decimal("6.000")
    assert balance.available == Decimal("4.000")

    with pytest.raises(ValidationError, match="enough available stock"):
        reserve_stock(balance, quantity="5", reason="Overselling attempt")

    balance, sale = commit_reserved_sale(balance, quantity="4", reason="Order delivered")
    assert sale.movement_type == StockMovement.Type.ONLINE_SALE
    assert balance.on_hand == Decimal("6.000")
    assert balance.reserved == Decimal("2.000")

    with pytest.raises(ValidationError, match="enough available stock"):
        record_direct_sale(balance, quantity="5", reason="POS sale")

    balance, _release = release_stock(balance, quantity="2", reason="Order cancelled")
    balance, _pos_sale = record_direct_sale(balance, quantity="5", reason="POS sale")
    assert balance.on_hand == Decimal("1.000")
    assert balance.reserved == Decimal("0.000")
    assert balance.available == Decimal("1.000")
    assert balance.movements.count() == 5


@pytest.mark.django_db
def test_inventory_api_filters_adjusts_settings_and_records_actor() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    variant = _product_variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Initial count")
    manager = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="Inventory manager",
        name_en="Inventory manager",
        permission_codes=("inventory.view", "inventory.adjust"),
    )
    assign_role(employee=manager, role=role)
    client = Client()
    client.force_login(manager.user)

    list_url = reverse(
        "inventory-api:balance-list",
        kwargs={"organization_id": store.organization.id},
    )
    assert client.get(list_url, {"search": variant.sku}).json()["count"] == 1
    assert client.get(list_url, {"stock_status": "out_of_stock"}).json()["count"] == 0

    adjust_url = reverse(
        "inventory-api:balance-adjust",
        kwargs={"organization_id": store.organization.id, "balance_id": balance.id},
    )
    adjust_response = _json_request(
        client,
        "post",
        adjust_url,
        {"new_on_hand": "7.500", "reason": "Damaged items removed"},
    )
    assert adjust_response.status_code == 200
    assert adjust_response.json()["on_hand"] == "7.500"

    expiry_date = timezone.localdate() + timedelta(days=12)
    settings_url = reverse(
        "inventory-api:balance-settings",
        kwargs={"organization_id": store.organization.id, "balance_id": balance.id},
    )
    settings_response = _json_request(
        client,
        "patch",
        settings_url,
        {"low_stock_threshold": "8.000", "nearest_expiry_date": expiry_date.isoformat()},
    )
    assert settings_response.status_code == 200
    assert settings_response.json()["is_low_stock"] is True
    assert settings_response.json()["days_until_expiry"] == 12

    summary_url = reverse(
        "inventory-api:summary",
        kwargs={"organization_id": store.organization.id},
    )
    summary = client.get(summary_url).json()
    assert summary["total"] == 1
    assert summary["low_stock"] == 1
    assert summary["expiring_soon"] == 1

    movement = StockMovement.objects.filter(
        balance=balance,
        movement_type=StockMovement.Type.ADMIN_ADJUSTMENT,
    ).get()
    assert movement.actor == manager
    assert AuditLog.objects.filter(
        actor=manager,
        action="inventory.balance.changed",
        resource_id=str(balance.id),
    ).exists()


@pytest.mark.django_db
def test_inventory_api_requires_inventory_permission() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    _product_variant(store)
    employee = _employee(store)
    client = Client()
    client.force_login(employee.user)
    url = reverse(
        "inventory-api:balance-list",
        kwargs={"organization_id": store.organization.id},
    )
    assert client.get(url).status_code == 403


@pytest.mark.django_db
def test_inventory_seeder_is_idempotent_and_preserves_existing_balances() -> None:
    store = _store()
    output = StringIO()
    call_command("seed_inventory", organization_slug=store.organization.slug, stdout=output)
    first_balances = list(
        InventoryBalance.objects.filter(organization=store.organization)
        .order_by("id")
        .values_list("id", "on_hand", "low_stock_threshold", "nearest_expiry_date")
    )
    first_movement_count = StockMovement.objects.filter(organization=store.organization).count()
    assert first_balances
    assert first_movement_count == len(first_balances)

    call_command("seed_inventory", organization_slug=store.organization.slug, stdout=StringIO())
    second_balances = list(
        InventoryBalance.objects.filter(organization=store.organization)
        .order_by("id")
        .values_list("id", "on_hand", "low_stock_threshold", "nearest_expiry_date")
    )
    assert second_balances == first_balances
    assert StockMovement.objects.filter(organization=store.organization).count() == (
        first_movement_count
    )
