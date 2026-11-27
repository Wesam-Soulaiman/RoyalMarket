from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.common.models import TenantModel

MONEY_STEP = Decimal("0.0001")


class Supplier(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="suppliers",
        db_index=False,
    )
    name_ar = models.CharField(max_length=180)
    name_en = models.CharField(max_length=180)
    contact_name = models.CharField(max_length=180, blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    whatsapp_number = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    address_ar = models.TextField(blank=True)
    address_en = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    opening_balance_usd = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "name_ar", "id"),
                name="proc_supplier_list_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "name_ar"),
                name="proc_supplier_org_name_ar_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "name_en"),
                name="proc_supplier_org_name_en_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="proc_supplier_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="proc_supplier_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=models.Q(opening_balance_usd__gte=0),
                name="proc_supplier_opening_balance_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return self.name_ar

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.contact_name = self.contact_name.strip()
        self.phone_number = self.phone_number.strip()
        self.whatsapp_number = self.whatsapp_number.strip()
        self.email = self.email.strip().lower()
        self.address_ar = self.address_ar.strip()
        self.address_en = self.address_en.strip()
        self.notes = self.notes.strip()


class PurchaseInvoice(TenantModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        RECEIVED = "received", "Received"
        CANCELLED = "cancelled", "Cancelled"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="purchase_invoices",
        db_index=False,
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchase_invoices",
        db_index=False,
    )
    warehouse = models.ForeignKey(
        "organizations.Warehouse",
        on_delete=models.PROTECT,
        related_name="purchase_invoices",
        db_index=False,
    )
    supplier_invoice_number = models.CharField(max_length=100, blank=True)
    invoice_date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    subtotal_usd = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    discount_usd = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    total_usd = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    paid_usd = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    remaining_usd = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="created_purchase_invoices",
        blank=True,
        null=True,
    )
    received_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="received_purchase_invoices",
        blank=True,
        null=True,
    )
    received_at = models.DateTimeField(blank=True, null=True)
    receipt_idempotency_key = models.UUIDField(blank=True, null=True)
    cancelled_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="cancelled_purchase_invoices",
        blank=True,
        null=True,
    )
    cancelled_at = models.DateTimeField(blank=True, null=True)
    cancellation_reason = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ("-invoice_date", "-created_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "status", "-invoice_date", "id"),
                name="proc_invoice_status_idx",
            ),
            models.Index(
                fields=("organization", "supplier", "status", "id"),
                name="proc_invoice_supplier_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "supplier", "supplier_invoice_number"),
                condition=~models.Q(supplier_invoice_number=""),
                name="proc_invoice_supplier_number_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "receipt_idempotency_key"),
                condition=models.Q(receipt_idempotency_key__isnull=False),
                name="proc_invoice_receipt_key_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(subtotal_usd__gte=0)
                & models.Q(discount_usd__gte=0)
                & models.Q(total_usd__gte=0)
                & models.Q(paid_usd__gte=0)
                & models.Q(remaining_usd__gte=0),
                name="proc_invoice_amounts_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(discount_usd__lte=models.F("subtotal_usd")),
                name="proc_invoice_discount_lte_subtotal",
            ),
            models.CheckConstraint(
                condition=models.Q(paid_usd__lte=models.F("total_usd")),
                name="proc_invoice_paid_lte_total",
            ),
            models.CheckConstraint(
                condition=models.Q(total_usd=models.F("subtotal_usd") - models.F("discount_usd")),
                name="proc_invoice_total_equation",
            ),
            models.CheckConstraint(
                condition=models.Q(remaining_usd=models.F("total_usd") - models.F("paid_usd")),
                name="proc_invoice_remaining_equation",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="draft",
                        received_at__isnull=True,
                        receipt_idempotency_key__isnull=True,
                        cancelled_at__isnull=True,
                    )
                    | models.Q(
                        status="received",
                        received_at__isnull=False,
                        receipt_idempotency_key__isnull=False,
                        cancelled_at__isnull=True,
                    )
                    | models.Q(
                        status="cancelled",
                        received_at__isnull=True,
                        receipt_idempotency_key__isnull=True,
                        cancelled_at__isnull=False,
                    )
                ),
                name="proc_invoice_status_timestamps_valid",
            ),
        ]

    def __str__(self) -> str:
        number = self.supplier_invoice_number or str(self.id)[:8]
        return f"{self.supplier.name_ar} — {number}"

    def clean(self) -> None:
        super().clean()
        self.supplier_invoice_number = self.supplier_invoice_number.strip()
        self.notes = self.notes.strip()
        self.cancellation_reason = self.cancellation_reason.strip()
        errors: dict[str, str] = {}
        if self.supplier_id and self.supplier.organization_id != self.organization_id:
            errors["supplier"] = "The supplier must belong to the same organization."
        if self.warehouse_id and self.warehouse.organization_id != self.organization_id:
            errors["warehouse"] = "The warehouse must belong to the same organization."
        for field_name in ("created_by", "received_by", "cancelled_by"):
            employee = getattr(self, field_name)
            if employee is not None and employee.organization_id != self.organization_id:
                errors[field_name] = "The employee must belong to the same organization."
        if self.discount_usd > self.subtotal_usd:
            errors["discount_usd"] = "The discount cannot exceed the subtotal."
        if self.paid_usd > self.total_usd:
            errors["paid_usd"] = "The paid amount cannot exceed the total."
        if errors:
            raise ValidationError(errors)


class PurchaseInvoiceLine(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="purchase_invoice_lines",
        db_index=False,
    )
    invoice = models.ForeignKey(
        PurchaseInvoice,
        on_delete=models.PROTECT,
        related_name="lines",
        db_index=False,
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="purchase_invoice_lines",
        db_index=False,
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=3)
    unit_cost_usd = models.DecimalField(max_digits=18, decimal_places=4)
    line_total_usd = models.DecimalField(max_digits=18, decimal_places=4)
    nearest_expiry_date = models.DateField(blank=True, null=True)
    notes = models.CharField(max_length=500, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    variant_name_ar = models.CharField(max_length=180)
    variant_name_en = models.CharField(max_length=180)
    sku = models.CharField(max_length=80, blank=True)
    barcode = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=16, choices=ProductVariant.Unit.choices)
    unit_value = models.DecimalField(max_digits=12, decimal_places=3)

    class Meta:
        ordering = ("invoice_id", "sort_order", "id")
        indexes = [
            models.Index(
                fields=("organization", "invoice", "sort_order", "id"),
                name="proc_line_invoice_idx",
            ),
            models.Index(
                fields=("organization", "variant", "id"),
                name="proc_line_variant_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("invoice", "variant"),
                name="proc_invoice_line_variant_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="proc_line_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_cost_usd__gte=0),
                name="proc_line_unit_cost_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(line_total_usd__gte=0),
                name="proc_line_total_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.invoice} — {self.variant_name_ar}"

    def clean(self) -> None:
        super().clean()
        self.notes = self.notes.strip()
        errors: dict[str, str] = {}
        if self.invoice_id and self.invoice.organization_id != self.organization_id:
            errors["invoice"] = "The invoice must belong to the same organization."
        if self.variant_id and self.variant.organization_id != self.organization_id:
            errors["variant"] = "The product variant must belong to the same organization."
        expected_total = (self.quantity * self.unit_cost_usd).quantize(
            MONEY_STEP,
            rounding=ROUND_HALF_UP,
        )
        if self.line_total_usd != expected_total:
            errors["line_total_usd"] = "The line total does not match quantity and unit cost."
        if errors:
            raise ValidationError(errors)
