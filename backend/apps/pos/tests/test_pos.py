import json
from decimal import Decimal
from io import BytesIO, StringIO
from typing import Any
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from openpyxl import load_workbook  # type: ignore[import-untyped]

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.catalog.models import ProductVariant
from apps.catalog.services import VariantInput, create_category, create_product
from apps.inventory.models import InventoryBalance, StockMovement
from apps.inventory.services import set_opening_balance
from apps.orders.services import set_active_exchange_rate
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults
from apps.pos.models import POSCashMovement, POSRegister, POSReturnLine, POSSale, POSShift
from apps.pos.services import (
    POSLineInput,
    POSReturnLineInput,
    close_pos_shift,
    create_pos_return,
    create_pos_sale,
    open_pos_shift,
    record_manual_cash_movement,
)


def _store(slug: str = "pos-store") -> OrganizationSetup:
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


def _employee(store: OrganizationSetup) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number="+963955880001",
        full_name="Test Cashier",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="CASH-001",
    )


def _variant(store: OrganizationSetup) -> ProductVariant:
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar="مشروبات",
        name_en="Drinks",
        slug="pos-drinks",
    )
    product = create_product(
        organization=store.organization,
        category=category,
        brand=None,
        name_ar="مياه",
        name_en="Water",
        slug="pos-water",
        variants=(
            VariantInput(
                name_ar="1 لتر",
                name_en="1 litre",
                sku="POS-WATER-1L",
                barcode="6251000000001",
                unit=ProductVariant.Unit.PIECE,
                unit_value=Decimal("1.000"),
                sale_type=ProductVariant.SaleType.UNIT,
                sale_price=Decimal("10000.00"),
                sale_currency=ProductVariant.Currency.SYP,
                offer_price=None,
                purchase_cost_usd=Decimal("0.2500"),
                sort_order=0,
                is_default=True,
                is_active=True,
            ),
        ),
    )
    return product.variants.get()


def _register(store: OrganizationSetup) -> POSRegister:
    return POSRegister.objects.create(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        code="POS-01",
        name_ar="الكاشير الرئيسي",
        name_en="Main register",
    )


def _json_request(client: Client, method: str, url: str, data: dict[str, object]) -> Any:
    return getattr(client, method)(url, data=json.dumps(data), content_type="application/json")


@pytest.mark.django_db
def test_pos_sale_is_atomic_idempotent_and_closes_shift() -> None:
    store = _store()
    cashier = _employee(store)
    register = _register(store)
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Opening stock", performed_by=cashier)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")

    shift = open_pos_shift(register, cashier=cashier, opening_cash_syp="50000")
    key = uuid4()
    sale = create_pos_sale(
        organization=store.organization,
        shift=shift,
        cashier=cashier,
        lines=(POSLineInput(variant_id=variant.id, quantity=Decimal("2.000")),),
        amount_tendered_syp="25000",
        idempotency_key=key,
    )
    repeated = create_pos_sale(
        organization=store.organization,
        shift=shift,
        cashier=cashier,
        lines=(POSLineInput(variant_id=variant.id, quantity=Decimal("2.000")),),
        amount_tendered_syp="25000",
        idempotency_key=key,
    )
    balance.refresh_from_db()
    shift.refresh_from_db()

    assert repeated.id == sale.id
    assert POSSale.objects.count() == 1
    assert sale.sale_number == "POS-00000001"
    assert sale.total_syp == Decimal("20000.00")
    assert sale.change_syp == Decimal("5000.00")
    assert balance.on_hand == Decimal("8.000")
    assert balance.movements.filter(movement_type=StockMovement.Type.POS_SALE).count() == 1
    assert shift.cash_sales_syp == Decimal("20000.00")
    assert POSCashMovement.objects.filter(movement_type=POSCashMovement.Type.SALE).count() == 1

    record_manual_cash_movement(
        shift,
        movement_type=POSCashMovement.Type.CASH_OUT,
        amount_syp="5000",
        reason="Petty cash expense",
        performed_by=cashier,
    )
    shift.refresh_from_db()
    assert shift.expected_cash_syp == Decimal("65000.00")

    closed = close_pos_shift(
        shift,
        actual_cash_syp="64000",
        closing_note="Drawer is short",
        performed_by=cashier,
    )
    assert closed.status == POSShift.Status.CLOSED
    assert closed.difference_syp == Decimal("-1000.00")
    assert AuditLog.objects.filter(action="pos.sale.completed", resource_id=str(sale.id)).exists()


@pytest.mark.django_db
def test_pos_api_scans_quotes_and_completes_sale() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store("pos-api-store")
    cashier = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="كاشير",
        name_en="Cashier",
        permission_codes=("pos.open_shift", "pos.close_shift", "pos.sell", "pos.return"),
    )
    assign_role(employee=cashier, role=role)
    register = _register(store)
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Opening stock", performed_by=cashier)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    client = Client()
    client.force_login(cashier.user)

    open_url = reverse(
        "pos-api:shift-open",
        kwargs={"organization_id": store.organization.id},
    )
    open_response = _json_request(
        client,
        "post",
        open_url,
        {"register_id": str(register.id), "opening_cash_syp": "100000"},
    )
    assert open_response.status_code == 201
    shift_id = open_response.json()["id"]

    product_url = reverse(
        "pos-api:product-list",
        kwargs={"organization_id": store.organization.id},
    )
    product_response = client.get(
        product_url,
        {"register_id": str(register.id), "barcode": variant.barcode},
    )
    assert product_response.status_code == 200
    assert product_response.json()[0]["variant_id"] == str(variant.id)
    assert product_response.json()[0]["available_quantity"] == "10.000"

    quote_url = reverse(
        "pos-api:sale-quote",
        kwargs={"organization_id": store.organization.id},
    )
    lines = [{"variant_id": str(variant.id), "quantity": "3.000"}]
    quote_response = _json_request(
        client,
        "post",
        quote_url,
        {"shift_id": shift_id, "lines": lines},
    )
    assert quote_response.status_code == 200
    assert quote_response.json()["total_syp"] == "30000.00"

    sales_url = reverse(
        "pos-api:sale-list-create",
        kwargs={"organization_id": store.organization.id},
    )
    sale_response = _json_request(
        client,
        "post",
        sales_url,
        {
            "shift_id": shift_id,
            "idempotency_key": str(uuid4()),
            "amount_tendered_syp": "50000",
            "lines": lines,
        },
    )
    assert sale_response.status_code == 201
    assert sale_response.json()["change_syp"] == "20000.00"
    balance.refresh_from_db()
    assert balance.on_hand == Decimal("7.000")

    return_url = reverse(
        "pos-api:return-create",
        kwargs={
            "organization_id": store.organization.id,
            "sale_id": sale_response.json()["id"],
        },
    )
    return_response = _json_request(
        client,
        "post",
        return_url,
        {
            "shift_id": shift_id,
            "reason": "Customer changed their mind",
            "lines": [
                {
                    "sale_line_id": sale_response.json()["lines"][0]["id"],
                    "quantity": "1.000",
                    "condition": "saleable",
                }
            ],
        },
    )
    assert return_response.status_code == 201
    assert return_response.json()["total_refund_syp"] == "10000.00"
    balance.refresh_from_db()
    assert balance.on_hand == Decimal("8.000")


@pytest.mark.django_db
def test_pos_return_supports_partial_saleable_and_damaged_items() -> None:
    store = _store("pos-return-store")
    cashier = _employee(store)
    register = _register(store)
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Opening stock", performed_by=cashier)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    shift = open_pos_shift(register, cashier=cashier, opening_cash_syp="50000")
    sale = create_pos_sale(
        organization=store.organization,
        shift=shift,
        cashier=cashier,
        lines=(POSLineInput(variant_id=variant.id, quantity=Decimal("2.000")),),
        amount_tendered_syp="20000",
        idempotency_key=uuid4(),
    )
    sale_line = sale.lines.get()

    first_return = create_pos_return(
        sale,
        shift=shift,
        lines=(
            POSReturnLineInput(
                sale_line_id=sale_line.id,
                quantity=Decimal("1.000"),
                condition=POSReturnLine.Condition.SALEABLE,
            ),
        ),
        reason="Unopened item",
        performed_by=cashier,
    )
    balance.refresh_from_db()
    sale.refresh_from_db()
    sale_line.refresh_from_db()
    shift.refresh_from_db()
    assert first_return.total_refund_syp == Decimal("10000.00")
    assert balance.on_hand == Decimal("9.000")
    assert sale.status == POSSale.Status.PARTIALLY_REFUNDED
    assert sale_line.returned_quantity == Decimal("1.000")
    assert sale_line.refunded_syp == Decimal("10000.00")
    assert shift.cash_refunds_syp == Decimal("10000.00")

    second_return = create_pos_return(
        sale,
        shift=shift,
        lines=(
            POSReturnLineInput(
                sale_line_id=sale_line.id,
                quantity=Decimal("1.000"),
                condition=POSReturnLine.Condition.DAMAGED,
            ),
        ),
        reason="Damaged package",
        performed_by=cashier,
    )
    balance.refresh_from_db()
    sale.refresh_from_db()
    sale_line.refresh_from_db()
    shift.refresh_from_db()
    assert second_return.total_refund_syp == Decimal("10000.00")
    assert balance.on_hand == Decimal("9.000")
    assert sale.status == POSSale.Status.REFUNDED
    assert sale.refunded_syp == Decimal("20000.00")
    assert sale_line.returned_quantity == Decimal("2.000")
    assert shift.cash_refunds_syp == Decimal("20000.00")
    assert POSCashMovement.objects.filter(movement_type=POSCashMovement.Type.REFUND).count() == 2
    assert AuditLog.objects.filter(action="pos.return.created").count() == 2


@pytest.mark.django_db
def test_seed_pos_is_idempotent() -> None:
    store = _store("royal-market")
    call_command("seed_pos", organization_slug=store.organization.slug, stdout=StringIO())
    call_command("seed_pos", organization_slug=store.organization.slug, stdout=StringIO())

    assert POSRegister.objects.filter(organization=store.organization, code="POS-01").count() == 1


@pytest.mark.django_db
def test_pos_admin_manages_registers_and_reports_sales() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store("pos-admin-store")
    manager = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="مشرف الكاشير",
        name_en="POS supervisor",
        permission_codes=("pos.view", "pos.manage_registers", "reports.view_sales"),
    )
    assign_role(employee=manager, role=role)
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Opening stock", performed_by=manager)
    set_active_exchange_rate(organization=store.organization, usd_to_syp="15000")
    client = Client()
    client.force_login(manager.user)

    options_url = reverse(
        "pos-api:admin-register-options",
        kwargs={"organization_id": store.organization.id},
    )
    options_response = client.get(options_url)
    assert options_response.status_code == 200
    assert options_response.json()["branches"][0]["id"] == str(store.branch.id)

    registers_url = reverse(
        "pos-api:admin-register-list-create",
        kwargs={"organization_id": store.organization.id},
    )
    create_response = _json_request(
        client,
        "post",
        registers_url,
        {
            "code": " pos-02 ",
            "name_ar": "الكاشير الثاني",
            "name_en": "Second register",
            "branch_id": str(store.branch.id),
            "warehouse_id": str(store.warehouse.id),
            "is_active": True,
        },
    )
    assert create_response.status_code == 201
    assert create_response.json()["code"] == "POS-02"
    register = POSRegister.objects.get(id=create_response.json()["id"])

    shift = open_pos_shift(register, cashier=manager, opening_cash_syp="50000")
    sale = create_pos_sale(
        organization=store.organization,
        shift=shift,
        cashier=manager,
        lines=(POSLineInput(variant_id=variant.id, quantity=Decimal("2.000")),),
        amount_tendered_syp="25000",
        idempotency_key=uuid4(),
    )
    close_pos_shift(
        shift,
        actual_cash_syp="69000",
        closing_note="Counted by supervisor",
        performed_by=manager,
    )

    shifts_url = reverse(
        "pos-api:admin-shift-list",
        kwargs={"organization_id": store.organization.id},
    )
    shifts_response = client.get(shifts_url, {"status": "closed"})
    assert shifts_response.status_code == 200
    assert shifts_response.json()["results"][0]["id"] == str(shift.id)

    sales_url = reverse(
        "pos-api:admin-sale-list",
        kwargs={"organization_id": store.organization.id},
    )
    sales_response = client.get(sales_url, {"search": sale.sale_number})
    assert sales_response.status_code == 200
    assert sales_response.json()["results"][0]["id"] == str(sale.id)

    report_url = reverse(
        "pos-api:admin-report",
        kwargs={"organization_id": store.organization.id},
    )
    report_response = client.get(report_url, {"period": "today"})
    assert report_response.status_code == 200
    assert report_response.json()["totals"]["sale_count"] == 1
    assert report_response.json()["totals"]["gross_sales_syp"] == "20000.00"
    assert report_response.json()["totals"]["cash_difference_syp"] == "-1000.00"
    assert report_response.json()["by_register"][0]["sale_count"] == 1

    export_url = reverse(
        "pos-api:admin-report-export",
        kwargs={"organization_id": store.organization.id},
    )
    excel_response = client.get(
        export_url,
        {"period": "today", "file_format": "xlsx", "language": "en"},
    )
    assert excel_response.status_code == 200, excel_response.content
    assert excel_response["Content-Type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert excel_response["Cache-Control"] == "no-store"
    assert "pos-report" in excel_response["Content-Disposition"]
    workbook = load_workbook(BytesIO(excel_response.content), data_only=True)
    assert workbook.sheetnames == ["Summary", "Registers", "Sales", "Shifts"]
    assert workbook["Sales"]["A2"].value == sale.sale_number
    assert workbook["Sales"]["H2"].value == Decimal("20000.00")
    assert workbook["Shifts"]["A2"].value == "POS-02"

    pdf_response = client.get(
        export_url,
        {"period": "today", "file_format": "pdf", "language": "ar"},
    )
    assert pdf_response.status_code == 200
    assert pdf_response["Content-Type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF-")
    assert len(pdf_response.content) > 5_000
    assert AuditLog.objects.filter(
        action="pos.register.created",
        resource_id=str(register.id),
    ).exists()

    detail_url = reverse(
        "pos-api:admin-register-detail",
        kwargs={
            "organization_id": store.organization.id,
            "register_id": register.id,
        },
    )
    update_response = _json_request(
        client,
        "put",
        detail_url,
        {
            "code": "POS-02",
            "name_ar": "الكاشير الثاني",
            "name_en": "Second register",
            "branch_id": str(store.branch.id),
            "warehouse_id": str(store.warehouse.id),
            "is_active": False,
        },
    )
    assert update_response.status_code == 200
    assert update_response.json()["is_active"] is False
    assert AuditLog.objects.filter(
        action="pos.register.updated",
        resource_id=str(register.id),
    ).exists()
