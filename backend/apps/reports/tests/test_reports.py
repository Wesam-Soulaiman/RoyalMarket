from datetime import timedelta
from decimal import Decimal
from io import StringIO
from uuid import uuid4

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile, get_or_create_customer_profile
from apps.catalog.models import ProductVariant
from apps.catalog.services import VariantInput, create_category, create_product
from apps.delivery.services import assign_order_delivery, complete_delivery, start_delivery
from apps.inventory.models import InventoryBalance
from apps.inventory.services import set_opening_balance
from apps.orders.models import Order, OrderReturnLine
from apps.orders.services import (
    OrderLineInput,
    OrderLineReviewInput,
    OrderReturnLineInput,
    accept_order,
    create_delivery_zone,
    create_order,
    create_order_return,
    mark_order_ready,
    review_order_lines,
    set_active_exchange_rate,
    start_order_picking,
    upsert_customer_address,
)
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults
from apps.procurement.models import PurchaseInvoice, Supplier


def _delivered_store() -> tuple[OrganizationSetup, EmployeeProfile, User]:
    store = create_organization_with_defaults(
        organization_name_ar="متجر التقارير",
        organization_name_en="Reports Store",
        organization_slug="reports-store",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    employee_user = User.objects.create_user(
        phone_number="+963944400001",
        full_name="Reports Manager",
    )
    employee = create_employee_profile(
        user=employee_user,
        organization=store.organization,
        branch=store.branch,
        employee_code="REPORT-001",
    )
    call_command("seed_permissions", stdout=StringIO())
    driver_role = create_role(
        organization=store.organization,
        name_ar="سائق التقارير",
        name_en="Reports driver",
        permission_codes=(
            "delivery.view_assigned",
            "delivery.update_status",
            "delivery.collect",
        ),
    )
    assign_role(employee=employee, role=driver_role)
    customer_user = User.objects.create_user(
        phone_number="+963944400002",
        full_name="Demo Customer",
    )
    customer, _created = get_or_create_customer_profile(
        user=customer_user,
        organization=store.organization,
    )
    zone = create_delivery_zone(
        organization=store.organization,
        name_ar="داخل البلدة",
        name_en="Town",
        delivery_fee_syp="0.00",
    )
    upsert_customer_address(
        customer=customer,
        delivery_zone=zone,
        latitude="34.802075",
        longitude="38.996815",
        description="Main street",
    )
    category = create_category(
        organization=store.organization,
        parent=None,
        name_ar="مشروبات",
        name_en="Drinks",
        slug="drinks",
    )
    product = create_product(
        organization=store.organization,
        category=category,
        brand=None,
        name_ar="عصير",
        name_en="Juice",
        slug="juice",
        variants=(
            VariantInput(
                name_ar="ليتر واحد",
                name_en="One liter",
                sku="REPORT-JUICE-1L",
                barcode="700000000001",
                unit=ProductVariant.Unit.LITER,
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
    balance = InventoryBalance.objects.get(
        organization=store.organization,
        warehouse=store.warehouse,
        variant=variant,
    )
    set_opening_balance(balance, quantity="10", reason="Report test stock")
    balance.refresh_from_db()
    balance.low_stock_threshold = Decimal("9.000")
    balance.nearest_expiry_date = timezone.localdate() + timedelta(days=10)
    balance.save(update_fields=("low_stock_threshold", "nearest_expiry_date", "updated_at"))
    set_active_exchange_rate(
        organization=store.organization,
        usd_to_syp="15000.0000",
        performed_by=employee,
    )
    order = create_order(
        organization=store.organization,
        branch=store.branch,
        warehouse=store.warehouse,
        customer=customer,
        lines=(OrderLineInput(variant_id=variant.id, quantity=Decimal("1.000")),),
        idempotency_key=uuid4(),
        performed_by=employee,
    )
    order = accept_order(order, performed_by=employee)
    order = start_order_picking(order, performed_by=employee)
    review_order_lines(
        order,
        lines=(
            OrderLineReviewInput(
                line_id=order.lines.get().id,
                fulfilled_quantity=Decimal("1.000"),
            ),
        ),
        performed_by=employee,
    )
    order, _invoice = mark_order_ready(order, performed_by=employee)
    assignment = assign_order_delivery(order, driver=employee, performed_by=employee)
    assignment = start_delivery(assignment, performed_by=employee)
    complete_delivery(
        assignment,
        collected_amount_syp=assignment.amount_due_syp,
        collection_note="",
        performed_by=employee,
    )

    supplier = Supplier.objects.create(
        organization=store.organization,
        name_ar="مورد التقارير",
        name_en="Reports Supplier",
        opening_balance_usd=Decimal("2.5000"),
    )
    PurchaseInvoice.objects.create(
        organization=store.organization,
        supplier=supplier,
        warehouse=store.warehouse,
        invoice_date=timezone.localdate(),
        status=PurchaseInvoice.Status.RECEIVED,
        subtotal_usd=Decimal("10.0000"),
        discount_usd=Decimal("0.0000"),
        total_usd=Decimal("10.0000"),
        paid_usd=Decimal("4.0000"),
        remaining_usd=Decimal("6.0000"),
        created_by=employee,
        received_by=employee,
        received_at=timezone.now(),
        receipt_idempotency_key=uuid4(),
    )
    return store, employee, employee_user


@pytest.mark.django_db
def test_dashboard_report_returns_tenant_metrics_and_hides_profit_without_permission() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store, employee, user = _delivered_store()
    role = create_role(
        organization=store.organization,
        name_ar="مشاهد المبيعات",
        name_en="Sales viewer",
        permission_codes=("reports.view_sales",),
    )
    assign_role(employee=employee, role=role)
    delivered_order = Order.objects.get(organization=store.organization)
    invoice_line = delivered_order.invoice.lines.get()
    create_order_return(
        delivered_order,
        lines=(
            OrderReturnLineInput(
                invoice_line_id=invoice_line.id,
                quantity=invoice_line.quantity,
                condition=OrderReturnLine.Condition.DAMAGED,
            ),
        ),
        reason="Damaged return for report",
        refund_delivery_fee=False,
        performed_by=employee,
    )
    cache.clear()
    client = Client()
    client.force_login(user)

    response = client.get(
        f"/api/v1/organizations/{store.organization.id}/reports/dashboard/",
        {"period": "today"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["sales"]["sales_syp"] == "30000.00"
    assert payload["sales"]["refunds_syp"] == "30000.00"
    assert payload["sales"]["net_sales_syp"] == "0.00"
    assert payload["sales"]["orders_created"] == 1
    assert payload["sales"]["delivered_orders"] == 1
    assert payload["sales"]["cash_collected_syp"] == "30000.00"
    assert payload["sales"]["estimated_profit_syp"] is None
    assert payload["sales"]["profit_visible"] is False
    assert payload["inventory"]["low_stock"] == 1
    assert payload["inventory"]["expiring_within_30_days"] == 1
    assert payload["procurement"]["purchases_usd"] == "10.0000"
    assert payload["procurement"]["supplier_outstanding_usd"] == "8.5000"
    assert payload["returns"]["return_count"] == 1
    assert payload["returns"]["damaged_quantity"] == "1.000"
    assert payload["marketing"] == {
        "total_discount_syp": "0.00",
        "promotion_discount_syp": "0.00",
        "coupon_discount_syp": "0.00",
        "promotion_uses": 0,
        "coupon_uses": 0,
    }
    assert payload["top_products"][0]["name_en"] == "Juice"
    assert payload["top_categories"][0]["name_en"] == "Drinks"


@pytest.mark.django_db
def test_dashboard_report_reveals_estimated_profit_only_with_profit_permission() -> None:
    call_command("seed_permissions", stdout=StringIO())
    store, employee, user = _delivered_store()
    role = create_role(
        organization=store.organization,
        name_ar="محلل الأرباح",
        name_en="Profit analyst",
        permission_codes=("reports.view_sales", "reports.view_profit"),
    )
    assign_role(employee=employee, role=role)
    cache.clear()
    client = Client()
    client.force_login(user)

    response = client.get(
        f"/api/v1/organizations/{store.organization.id}/reports/dashboard/",
        {"period": "today"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["sales"]["profit_visible"] is True
    assert payload["sales"]["estimated_profit_syp"] == "15000.00"
    assert payload["sales"]["profit_is_estimated"] is True


@pytest.mark.django_db
def test_dashboard_report_requires_permission_and_valid_custom_dates() -> None:
    store, _employee, user = _delivered_store()
    client = Client()
    client.force_login(user)
    url = f"/api/v1/organizations/{store.organization.id}/reports/dashboard/"

    assert client.get(url).status_code == 403

    call_command("seed_permissions", stdout=StringIO())
    role = create_role(
        organization=store.organization,
        name_ar="مشاهد التقارير",
        name_en="Report viewer",
        permission_codes=("reports.view_sales",),
    )
    assign_role(employee=_employee, role=role)
    invalid = client.get(
        url,
        {"period": "custom", "date_from": "2026-11-30"},
    )
    assert invalid.status_code == 400
