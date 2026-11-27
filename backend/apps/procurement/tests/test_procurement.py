import json
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from typing import Any
from uuid import uuid4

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
from apps.inventory.services import set_opening_balance
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults
from apps.procurement.models import PurchaseInvoice, Supplier
from apps.procurement.services import (
    PurchaseLineInput,
    cancel_purchase_invoice,
    create_purchase_invoice,
    create_supplier,
    receive_purchase_invoice,
)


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


def _variant(store: OrganizationSetup, sequence: int = 1) -> ProductVariant:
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
                sku=f"PROC-SKU-{sequence}",
                barcode=f"20000000000{sequence}",
                unit=ProductVariant.Unit.PIECE,
                unit_value=Decimal("1.000"),
                sale_type=ProductVariant.SaleType.UNIT,
                sale_price=Decimal("4.00"),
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
        phone_number="+963977660001",
        full_name="Procurement Manager",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code="PROC-001",
    )


def _supplier(store: OrganizationSetup) -> Supplier:
    return create_supplier(
        organization=store.organization,
        name_ar="Test Supplier",
        name_en="Test Supplier",
        phone_number="+963944000001",
    )


def _invoice(
    store: OrganizationSetup,
    supplier: Supplier,
    variant: ProductVariant,
    *,
    number: str = "SUP-001",
    quantity: str = "10.000",
    cost: str = "3.0000",
) -> PurchaseInvoice:
    return create_purchase_invoice(
        organization=store.organization,
        supplier=supplier,
        warehouse=store.warehouse,
        supplier_invoice_number=number,
        invoice_date=timezone.localdate(),
        lines=(
            PurchaseLineInput(
                variant_id=variant.id,
                quantity=Decimal(quantity),
                unit_cost_usd=Decimal(cost),
                nearest_expiry_date=timezone.localdate() + timedelta(days=60),
            ),
        ),
        discount_usd=Decimal("2.0000"),
        paid_usd=Decimal("5.0000"),
    )


def _json_request(client: Client, method: str, url: str, data: dict[str, object]) -> Any:
    return getattr(client, method)(url, data=json.dumps(data), content_type="application/json")


@pytest.mark.django_db
def test_draft_does_not_change_stock_and_receipt_is_idempotent() -> None:
    store = _store()
    variant = _variant(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    set_opening_balance(balance, quantity="10", reason="Opening stock")
    supplier = _supplier(store)
    invoice = _invoice(store, supplier, variant)
    balance.refresh_from_db()
    assert balance.on_hand == Decimal("10.000")
    assert invoice.status == PurchaseInvoice.Status.DRAFT
    assert invoice.subtotal_usd == Decimal("30.0000")
    assert invoice.total_usd == Decimal("28.0000")
    assert invoice.remaining_usd == Decimal("23.0000")

    receipt_key = uuid4()
    received = receive_purchase_invoice(
        invoice,
        idempotency_key=receipt_key,
        performed_by=None,
    )
    balance.refresh_from_db()
    variant.refresh_from_db()
    assert received.status == PurchaseInvoice.Status.RECEIVED
    assert balance.on_hand == Decimal("20.000")
    assert balance.nearest_expiry_date == timezone.localdate() + timedelta(days=60)
    assert variant.purchase_cost_usd == Decimal("2.0000")
    assert (
        StockMovement.objects.filter(
            reference_id=str(invoice.id),
            movement_type=StockMovement.Type.PURCHASE_RECEIPT,
        ).count()
        == 1
    )

    receive_purchase_invoice(invoice, idempotency_key=receipt_key, performed_by=None)
    balance.refresh_from_db()
    assert balance.on_hand == Decimal("20.000")
    assert StockMovement.objects.filter(reference_id=str(invoice.id)).count() == 1
    with pytest.raises(ValidationError, match="already been received"):
        receive_purchase_invoice(invoice, idempotency_key=uuid4(), performed_by=None)


@pytest.mark.django_db
def test_cancelled_draft_does_not_change_inventory() -> None:
    store = _store()
    variant = _variant(store)
    supplier = _supplier(store)
    invoice = _invoice(store, supplier, variant)
    employee = _employee(store)
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)

    cancelled = cancel_purchase_invoice(
        invoice,
        reason="Supplier invoice was entered twice",
        performed_by=employee,
    )
    balance.refresh_from_db()
    assert cancelled.status == PurchaseInvoice.Status.CANCELLED
    assert balance.on_hand == Decimal("0.000")
    assert not StockMovement.objects.filter(reference_id=str(invoice.id)).exists()


@pytest.mark.django_db
def test_procurement_api_crud_receive_and_permissions() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store = _store()
    variant = _variant(store)
    employee = _employee(store)
    role = create_role(
        organization=store.organization,
        name_ar="Procurement manager",
        name_en="Procurement manager",
        permission_codes=(
            "suppliers.view",
            "suppliers.manage",
            "purchases.view",
            "purchases.create",
            "purchases.update",
            "purchases.receive",
            "purchases.cancel",
        ),
    )
    assign_role(employee=employee, role=role)
    client = Client()
    client.force_login(employee.user)

    supplier_url = reverse(
        "procurement-api:supplier-list",
        kwargs={"organization_id": store.organization.id},
    )
    supplier_response = _json_request(
        client,
        "post",
        supplier_url,
        {"name_ar": "API Supplier", "name_en": "API Supplier"},
    )
    assert supplier_response.status_code == 201
    supplier_id = supplier_response.json()["id"]

    invoice_url = reverse(
        "procurement-api:invoice-list",
        kwargs={"organization_id": store.organization.id},
    )
    assert client.get(invoice_url, {"status": "unknown"}).status_code == 400
    assert client.get(invoice_url, {"supplier_id": "not-a-uuid"}).status_code == 400
    invoice_response = _json_request(
        client,
        "post",
        invoice_url,
        {
            "supplier_id": supplier_id,
            "warehouse_id": str(store.warehouse.id),
            "supplier_invoice_number": "API-001",
            "invoice_date": timezone.localdate().isoformat(),
            "discount_usd": "0.0000",
            "paid_usd": "0.0000",
            "lines": [
                {
                    "variant_id": str(variant.id),
                    "quantity": "5.000",
                    "unit_cost_usd": "2.5000",
                }
            ],
        },
    )
    assert invoice_response.status_code == 201
    invoice_id = invoice_response.json()["id"]
    receive_url = reverse(
        "procurement-api:invoice-receive",
        kwargs={"organization_id": store.organization.id, "invoice_id": invoice_id},
    )
    receipt_key = str(uuid4())
    received_response = _json_request(
        client,
        "post",
        receive_url,
        {"idempotency_key": receipt_key},
    )
    assert received_response.status_code == 200
    assert received_response.json()["status"] == "received"
    assert (
        _json_request(
            client,
            "post",
            receive_url,
            {"idempotency_key": receipt_key},
        ).status_code
        == 200
    )
    balance = InventoryBalance.objects.get(warehouse=store.warehouse, variant=variant)
    assert balance.on_hand == Decimal("5.000")
    assert AuditLog.objects.filter(
        actor=employee,
        action="procurement.purchase_invoice.received",
        resource_id=invoice_id,
    ).exists()


@pytest.mark.django_db
def test_procurement_seeder_is_idempotent() -> None:
    store = _store()
    call_command("seed_procurement", organization_slug=store.organization.slug, stdout=StringIO())
    first_counts = (
        Supplier.objects.filter(organization=store.organization).count(),
        PurchaseInvoice.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.PURCHASE_RECEIPT,
        ).count(),
    )
    call_command("seed_procurement", organization_slug=store.organization.slug, stdout=StringIO())
    second_counts = (
        Supplier.objects.filter(organization=store.organization).count(),
        PurchaseInvoice.objects.filter(organization=store.organization).count(),
        StockMovement.objects.filter(
            organization=store.organization,
            movement_type=StockMovement.Type.PURCHASE_RECEIPT,
        ).count(),
    )
    assert first_counts == second_counts
    assert first_counts == (2, 2, 1)
