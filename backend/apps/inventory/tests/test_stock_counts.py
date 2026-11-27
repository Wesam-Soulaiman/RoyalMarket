import json
from decimal import Decimal
from io import StringIO
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.catalog.models import ProductVariant
from apps.catalog.services import VariantInput, create_category, create_product
from apps.inventory.models import (
    InventoryBalance,
    StockCountSession,
    StockMovement,
)
from apps.inventory.services import adjust_on_hand, set_opening_balance
from apps.inventory.stock_count_services import (
    StockCountLineInput,
    complete_stock_count_session,
    create_stock_count_session,
    update_stock_count_lines,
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


def _variant(store: OrganizationSetup, sequence: int) -> ProductVariant:
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar=f"Count Category {sequence}",
        name_en=f"Count Category {sequence}",
        slug=f"count-category-{sequence}",
    )
    product = create_product(
        organization=store.organization,
        category=category,
        brand=None,
        name_ar=f"Count Product {sequence}",
        name_en=f"Count Product {sequence}",
        slug=f"count-product-{sequence}",
        variants=(
            VariantInput(
                name_ar="One piece",
                name_en="One piece",
                sku=f"COUNT-SKU-{sequence}",
                barcode=f"30000000000{sequence}",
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
        phone_number="+963977770001",
        full_name="Stock Count Manager",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="COUNT-001",
    )


def _json_request(client: Client, method: str, url: str, data: dict[str, object]) -> Any:
    return getattr(client, method)(url, data=json.dumps(data), content_type="application/json")


@pytest.mark.django_db
def test_stock_count_draft_has_no_effect_and_completion_is_idempotent() -> None:
    store = _store()
    first_variant = _variant(store, 1)
    second_variant = _variant(store, 2)
    first_balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=first_variant)
    second_balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=second_variant)
    set_opening_balance(first_balance, quantity="10", reason="Opening")
    set_opening_balance(second_balance, quantity="5", reason="Opening")
    employee = _employee(store)

    session = create_stock_count_session(
        organization=store.organization,
        warehouse=store.warehouse,
        title="November shelf count",
        scope=StockCountSession.Scope.SELECTED,
        variant_ids=(first_variant.id, second_variant.id),
        performed_by=employee,
    )
    first_balance.refresh_from_db()
    assert first_balance.on_hand == Decimal("10.000")
    assert not StockMovement.objects.filter(
        reference_id=str(session.id),
        movement_type=StockMovement.Type.COUNT_ADJUSTMENT,
    ).exists()

    lines = list(session.lines.order_by("sort_order", "id"))
    with pytest.raises(ValidationError, match="reason is required"):
        update_stock_count_lines(
            session,
            lines=(
                StockCountLineInput(
                    line_id=lines[0].id,
                    counted_quantity=Decimal("8.000"),
                ),
            ),
            performed_by=employee,
        )
    update_stock_count_lines(
        session,
        lines=(
            StockCountLineInput(
                line_id=lines[0].id,
                counted_quantity=Decimal("8.000"),
                reason="Two damaged units",
            ),
            StockCountLineInput(
                line_id=lines[1].id,
                counted_quantity=lines[1].expected_on_hand,
            ),
        ),
        performed_by=employee,
    )
    completed = complete_stock_count_session(session, performed_by=employee)
    first_balance.refresh_from_db()
    second_balance.refresh_from_db()
    assert completed.status == StockCountSession.Status.COMPLETED
    assert first_balance.on_hand == Decimal("8.000")
    assert second_balance.on_hand == Decimal("5.000")
    assert (
        StockMovement.objects.filter(
            reference_id=str(session.id),
            movement_type=StockMovement.Type.COUNT_ADJUSTMENT,
        ).count()
        == 1
    )
    complete_stock_count_session(session, performed_by=employee)
    assert StockMovement.objects.filter(reference_id=str(session.id)).count() == 1
    assert AuditLog.objects.filter(
        actor=employee,
        action="inventory.stock_count.completed",
        resource_id=str(session.id),
    ).exists()


@pytest.mark.django_db
def test_stock_count_rejects_stale_snapshot() -> None:
    store = _store()
    variant = _variant(store, 1)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Opening")
    employee = _employee(store)
    session = create_stock_count_session(
        organization=store.organization,
        warehouse=store.warehouse,
        title="Stale count",
        scope=StockCountSession.Scope.SELECTED,
        variant_ids=(variant.id,),
        performed_by=employee,
    )
    line = session.lines.get()
    update_stock_count_lines(
        session,
        lines=(
            StockCountLineInput(
                line_id=line.id,
                counted_quantity=Decimal("9.000"),
                reason="One missing unit",
            ),
        ),
        performed_by=employee,
    )
    adjust_on_hand(
        balance,
        new_on_hand="11.000",
        reason="Purchase posted during count",
        performed_by=employee,
    )
    with pytest.raises(ValidationError, match="Inventory changed"):
        complete_stock_count_session(session, performed_by=employee)
    session.refresh_from_db()
    assert session.status == StockCountSession.Status.DRAFT
    assert not StockMovement.objects.filter(
        reference_id=str(session.id),
        movement_type=StockMovement.Type.COUNT_ADJUSTMENT,
    ).exists()


@pytest.mark.django_db
def test_stock_count_api_create_update_complete_and_cancel() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    variant = _variant(store, 1)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="6", reason="Opening")
    employee = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="Stock count manager",
        name_en="Stock count manager",
        permission_codes=("inventory.view", "inventory.count", "inventory.adjust"),
    )
    assign_role(employee=employee, role=role)
    client = Client()
    client.force_login(employee.user)
    list_url = reverse(
        "inventory-api:count-list",
        kwargs={"organization_id": store.organization.id},
    )
    created_response = _json_request(
        client,
        "post",
        list_url,
        {
            "warehouse_id": str(store.warehouse.id),
            "title": "API count",
            "scope": "selected",
            "variant_ids": [str(variant.id)],
        },
    )
    assert created_response.status_code == 201
    session_id = created_response.json()["id"]
    lines_url = reverse(
        "inventory-api:count-lines",
        kwargs={"organization_id": store.organization.id, "session_id": session_id},
    )
    line = client.get(lines_url).json()["results"][0]
    updated_response = _json_request(
        client,
        "patch",
        lines_url,
        {
            "lines": [
                {
                    "line_id": line["id"],
                    "counted_quantity": "7.000",
                    "reason": "Found one unit on another shelf",
                }
            ]
        },
    )
    assert updated_response.status_code == 200
    complete_url = reverse(
        "inventory-api:count-complete",
        kwargs={"organization_id": store.organization.id, "session_id": session_id},
    )
    completed_response = _json_request(client, "post", complete_url, {"confirm": True})
    assert completed_response.status_code == 200
    assert completed_response.json()["status"] == "completed"
    report_url = reverse(
        "inventory-api:count-report",
        kwargs={"organization_id": store.organization.id, "session_id": session_id},
    )
    report_response = client.get(report_url, {"lang": "ar"})
    assert report_response.status_code == 200
    assert report_response["Content-Type"].startswith("text/html")
    assert completed_response.json()["code"] in report_response.content.decode()
    balance.refresh_from_db()
    assert balance.on_hand == Decimal("7.000")

    second_response = _json_request(
        client,
        "post",
        list_url,
        {
            "warehouse_id": str(store.warehouse.id),
            "title": "Count to cancel",
            "scope": "all",
        },
    )
    second_id = second_response.json()["id"]
    cancel_url = reverse(
        "inventory-api:count-cancel",
        kwargs={"organization_id": store.organization.id, "session_id": second_id},
    )
    cancelled_response = _json_request(
        client,
        "post",
        cancel_url,
        {"reason": "Created for the wrong shelf"},
    )
    assert cancelled_response.status_code == 200
    assert cancelled_response.json()["status"] == "cancelled"


@pytest.mark.django_db
def test_stock_count_seeder_is_idempotent() -> None:
    store = _store()
    call_command("seed_stock_counts", organization_slug=store.organization.slug, stdout=StringIO())
    first_counts = (
        StockCountSession.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.COUNT_ADJUSTMENT,
            reference_type="inventory.stock_count_session",
        ).count(),
    )
    call_command("seed_stock_counts", organization_slug=store.organization.slug, stdout=StringIO())
    second_counts = (
        StockCountSession.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.COUNT_ADJUSTMENT,
            reference_type="inventory.stock_count_session",
        ).count(),
    )
    assert first_counts == second_counts == (2, 1)
