from decimal import Decimal
from io import BytesIO, StringIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from openpyxl import load_workbook  # type: ignore[import-untyped]

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.catalog.models import Product, ProductVariant
from apps.catalog.services import VariantInput, create_brand, create_category, create_product
from apps.inventory.models import InventoryBalance, StockMovement
from apps.inventory.services import reserve_stock, set_opening_balance
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults

EXCEL_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _store() -> OrganizationSetup:
    return create_organization_with_defaults(
        organization_name_ar="Royal Market",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="Main Branch",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="Main Warehouse",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


def _employee(store: OrganizationSetup) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number="+963977880001",
        full_name="Excel Manager",
    )
    employee = create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="EXCEL-001",
    )
    role = create_role(
        organization=store.organization,
        name_ar="Excel manager",
        name_en="Excel manager",
        permission_codes=("products.import", "products.bulk_update"),
    )
    assign_role(employee=employee, role=role)
    return employee


def _catalog(store: OrganizationSetup) -> tuple[Product, ProductVariant, InventoryBalance]:
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar="Beverages",
        name_en="Beverages",
        slug="beverages",
    )
    brand = create_brand(
        organization=store.organization,
        name_ar="Noura",
        name_en="Noura",
        slug="noura",
    )
    product = create_product(
        organization=store.organization,
        category=category,
        brand=brand,
        name_ar="Existing product",
        name_en="Existing product",
        slug="existing-product",
        variants=(
            VariantInput(
                name_ar="One piece",
                name_en="One piece",
                sku="EXISTING-001",
                barcode="621000000001",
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
    variant = product.variants.get()
    balance = InventoryBalance.objects.get(variant=variant, warehouse=store.warehouse)
    set_opening_balance(balance, quantity="10", reason="Initial stock")
    balance.refresh_from_db()
    return product, variant, balance


def _excel_upload(content: bytes, filename: str) -> SimpleUploadedFile:
    return SimpleUploadedFile(filename, content, content_type=EXCEL_CONTENT_TYPE)


def _workbook_bytes(workbook: object) -> bytes:
    output = BytesIO()
    workbook.save(output)  # type: ignore[attr-defined]
    return output.getvalue()


def _set_sheet_row(sheet: object, row_number: int, values: dict[str, object]) -> None:
    headers = {
        str(cell.value): index
        for index, cell in enumerate(sheet[1], start=1)  # type: ignore[index]
    }
    for header, value in values.items():
        sheet.cell(row=row_number, column=headers[header], value=value)  # type: ignore[attr-defined]


@pytest.mark.django_db
def test_bulk_update_excel_previews_applies_audits_and_rejects_stale_file() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    employee = _employee(store)
    product, variant, balance = _catalog(store)
    client = Client()
    client.force_login(employee.user)
    url = reverse(
        "catalog-api:product-bulk-update",
        kwargs={"organization_id": store.organization.id},
    )

    download = client.get(url)
    assert download.status_code == 200
    workbook = load_workbook(BytesIO(download.content))
    sheet = workbook["Bulk update"]
    _set_sheet_row(
        sheet,
        2,
        {
            "sale_price": Decimal("4.50"),
            "sale_currency": "USD",
            "offer_price": Decimal("4.00"),
            "purchase_cost_usd": Decimal("1.2500"),
            "on_hand": Decimal("12.000"),
            "low_stock_threshold": Decimal("3.000"),
            "product_is_active": False,
        },
    )
    edited = _workbook_bytes(workbook)

    preview = client.post(url, {"file": _excel_upload(edited, "bulk.xlsx"), "apply": "false"})
    assert preview.status_code == 200
    assert preview.json()["summary"]["changed_rows"] == 1
    assert preview.json()["summary"]["error_rows"] == 0
    variant.refresh_from_db()
    balance.refresh_from_db()
    assert variant.sale_price == Decimal("2.00")
    assert balance.on_hand == Decimal("10.000")
    product.refresh_from_db()
    assert product.is_active is True

    applied = client.post(
        url,
        {
            "file": _excel_upload(edited, "bulk.xlsx"),
            "apply": "true",
            "reason": "November supplier price list and count",
        },
    )
    assert applied.status_code == 200
    assert applied.json()["summary"]["applied_rows"] == 1
    variant.refresh_from_db()
    balance.refresh_from_db()
    assert variant.sale_price == Decimal("4.50")
    assert variant.offer_price == Decimal("4.00")
    assert variant.purchase_cost_usd == Decimal("1.2500")
    assert balance.on_hand == Decimal("12.000")
    assert balance.low_stock_threshold == Decimal("3.000")
    assert not Product.objects.get(pk=product.pk).is_active
    movement = StockMovement.objects.get(
        balance=balance,
        movement_type=StockMovement.Type.ADMIN_ADJUSTMENT,
    )
    assert movement.actor == employee
    assert movement.reason == "November supplier price list and count"
    assert AuditLog.objects.filter(
        organization=store.organization,
        actor=employee,
        action="catalog.variant.bulk_updated",
        resource_id=str(variant.id),
    ).exists()

    stale_preview = client.post(
        url,
        {"file": _excel_upload(edited, "bulk.xlsx"), "apply": "false"},
    )
    assert stale_preview.status_code == 200
    assert stale_preview.json()["summary"]["error_rows"] == 1
    errors = stale_preview.json()["rows"][0]["errors"]
    assert any("changed after" in error for error in errors)


@pytest.mark.django_db
def test_product_import_excel_previews_then_creates_product_and_opening_stock() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    employee = _employee(store)
    _catalog(store)
    client = Client()
    client.force_login(employee.user)
    url = reverse(
        "catalog-api:product-excel-import",
        kwargs={"organization_id": store.organization.id},
    )

    download = client.get(url)
    assert download.status_code == 200
    workbook = load_workbook(BytesIO(download.content))
    sheet = workbook["New products"]
    _set_sheet_row(
        sheet,
        2,
        {
            "product_slug": "imported-product",
            "category_slug": "beverages",
            "brand_slug": "noura",
            "product_name_ar": "Imported product",
            "product_name_en": "Imported product",
            "product_description_ar": "Imported through Excel",
            "product_description_en": "Imported through Excel",
            "product_sort_order": 15,
            "product_is_active": False,
            "variant_name_ar": "One piece",
            "variant_name_en": "One piece",
            "sku": "IMPORTED-001",
            "barcode": "621000000099",
            "unit": "piece",
            "unit_value": Decimal("1.000"),
            "sale_type": "unit",
            "sale_price": Decimal("15000.00"),
            "sale_currency": "SYP",
            "offer_price": Decimal("14000.00"),
            "purchase_cost_usd": Decimal("1.5000"),
            "variant_sort_order": 0,
            "is_default": True,
            "is_active": True,
            "warehouse_code": "MAIN-WH",
            "opening_quantity": Decimal("7.000"),
            "low_stock_threshold": Decimal("2.000"),
            "nearest_expiry_date": "2027-12-31",
        },
    )
    completed = _workbook_bytes(workbook)

    preview = client.post(
        url,
        {"file": _excel_upload(completed, "new-products.xlsx"), "apply": "false"},
    )
    assert preview.status_code == 200
    assert preview.json()["summary"] == {
        "total_rows": 1,
        "ready_rows": 1,
        "error_rows": 0,
        "new_products": 1,
        "new_variants": 1,
        "applied_products": 0,
    }
    assert not Product.objects.filter(slug="imported-product").exists()

    applied = client.post(
        url,
        {"file": _excel_upload(completed, "new-products.xlsx"), "apply": "true"},
    )
    assert applied.status_code == 200
    assert applied.json()["summary"]["applied_products"] == 1
    product = Product.objects.get(organization=store.organization, slug="imported-product")
    assert not product.is_active
    imported_variant = product.variants.get()
    imported_balance = InventoryBalance.objects.get(
        variant=imported_variant,
        warehouse=store.warehouse,
    )
    assert imported_variant.sale_price == Decimal("15000.00")
    assert imported_variant.sale_currency == ProductVariant.Currency.SYP
    assert imported_balance.on_hand == Decimal("7.000")
    assert imported_balance.low_stock_threshold == Decimal("2.000")
    opening = imported_balance.movements.get(movement_type=StockMovement.Type.OPENING)
    assert opening.actor == employee
    assert AuditLog.objects.filter(
        organization=store.organization,
        actor=employee,
        action="catalog.products.excel_imported",
    ).exists()


@pytest.mark.django_db
def test_product_spreadsheet_endpoints_require_dedicated_permissions() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    user = User.objects.create_user(phone_number="+963977880002", full_name="No permissions")
    create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="NONE-001",
    )
    client = Client()
    client.force_login(user)
    kwargs = {"organization_id": store.organization.id}
    assert client.get(reverse("catalog-api:product-bulk-update", kwargs=kwargs)).status_code == 403
    assert client.get(reverse("catalog-api:product-excel-import", kwargs=kwargs)).status_code == 403


@pytest.mark.django_db
def test_bulk_update_rejects_every_change_when_one_stock_target_is_invalid() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    employee = _employee(store)
    _product, variant, balance = _catalog(store)
    reserve_stock(balance, quantity="6", reason="Active customer order")
    client = Client()
    client.force_login(employee.user)
    url = reverse(
        "catalog-api:product-bulk-update",
        kwargs={"organization_id": store.organization.id},
    )
    workbook = load_workbook(BytesIO(client.get(url).content))
    _set_sheet_row(
        workbook["Bulk update"],
        2,
        {"sale_price": Decimal("9.00"), "on_hand": Decimal("5.000")},
    )
    invalid_file = _workbook_bytes(workbook)

    preview = client.post(
        url,
        {"file": _excel_upload(invalid_file, "invalid.xlsx"), "apply": "false"},
    )
    assert preview.status_code == 200
    assert preview.json()["summary"]["error_rows"] == 1
    applied = client.post(
        url,
        {
            "file": _excel_upload(invalid_file, "invalid.xlsx"),
            "apply": "true",
            "reason": "Invalid mixed update",
        },
    )
    assert applied.status_code == 400
    variant.refresh_from_db()
    balance.refresh_from_db()
    assert variant.sale_price == Decimal("2.00")
    assert balance.on_hand == Decimal("10.000")
    assert balance.reserved == Decimal("6.000")
    assert not AuditLog.objects.filter(action="catalog.variant.bulk_updated").exists()
