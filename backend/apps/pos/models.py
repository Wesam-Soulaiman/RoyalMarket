from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim, Upper
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.common.models import TenantModel


class POSRegister(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_registers",
        db_index=False,
    )
    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.PROTECT,
        related_name="pos_registers",
    )
    warehouse = models.ForeignKey(
        "organizations.Warehouse",
        on_delete=models.PROTECT,
        related_name="pos_registers",
    )
    code = models.CharField(max_length=50)
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "code", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "code", "id"),
                name="pos_register_active_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="pos_register_org_code_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(code="") & models.Q(code=Upper(Trim("code"))),
                name="pos_register_code_canon",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="pos_register_name_ar_canon",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="pos_register_name_en_canon",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.code = self.code.strip().upper()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        errors: dict[str, str] = {}
        if self.branch_id and self.branch.organization_id != self.organization_id:
            errors["branch"] = "The branch belongs to another organization."
        if self.warehouse_id:
            if self.warehouse.organization_id != self.organization_id:
                errors["warehouse"] = "The warehouse belongs to another organization."
            elif self.branch_id and self.warehouse.branch_id != self.branch_id:
                errors["warehouse"] = "The warehouse does not belong to the selected branch."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.code} — {self.name_ar}"


class POSShift(TenantModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_shifts",
        db_index=False,
    )
    register = models.ForeignKey(
        POSRegister,
        on_delete=models.PROTECT,
        related_name="shifts",
        db_index=False,
    )
    cashier = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="pos_shifts",
        db_index=False,
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    opening_cash_syp = models.DecimalField(max_digits=18, decimal_places=2)
    cash_sales_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    cash_refunds_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    cash_in_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    cash_out_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    actual_cash_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    difference_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    closing_note = models.CharField(max_length=500, blank=True)
    opened_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(blank=True, null=True)
    closed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="closed_pos_shifts",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("-opened_at", "-id")
        indexes = [
            models.Index(
                fields=("organization", "status", "-opened_at", "id"),
                name="pos_shift_status_idx",
            ),
            models.Index(
                fields=("organization", "cashier", "-opened_at", "id"),
                name="pos_shift_cashier_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("register",),
                condition=models.Q(status="open"),
                name="pos_register_one_open_shift",
            ),
            models.UniqueConstraint(
                fields=("cashier",),
                condition=models.Q(status="open"),
                name="pos_cashier_one_open_shift",
            ),
            models.CheckConstraint(
                condition=models.Q(opening_cash_syp__gte=0)
                & models.Q(cash_sales_syp__gte=0)
                & models.Q(cash_refunds_syp__gte=0)
                & models.Q(cash_in_syp__gte=0)
                & models.Q(cash_out_syp__gte=0),
                name="pos_shift_totals_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="open",
                        actual_cash_syp__isnull=True,
                        difference_syp__isnull=True,
                        closed_at__isnull=True,
                        closed_by__isnull=True,
                    )
                    | models.Q(
                        status="closed",
                        actual_cash_syp__gte=0,
                        difference_syp__isnull=False,
                        closed_at__isnull=False,
                        closed_by__isnull=False,
                    )
                ),
                name="pos_shift_close_state_valid",
            ),
        ]

    @property
    def expected_cash_syp(self) -> Decimal:
        return (
            self.opening_cash_syp
            + self.cash_sales_syp
            + self.cash_in_syp
            - self.cash_refunds_syp
            - self.cash_out_syp
        )

    def clean(self) -> None:
        super().clean()
        self.closing_note = self.closing_note.strip()
        errors: dict[str, str] = {}
        if self.register_id and self.register.organization_id != self.organization_id:
            errors["register"] = "The register belongs to another organization."
        if self.cashier_id and self.cashier.organization_id != self.organization_id:
            errors["cashier"] = "The cashier belongs to another organization."
        closed_by = self.closed_by
        if closed_by is not None and closed_by.organization_id != self.organization_id:
            errors["closed_by"] = "The closing employee belongs to another organization."
        if self.status == self.Status.OPEN and any(
            value is not None
            for value in (self.actual_cash_syp, self.difference_syp, self.closed_at, self.closed_by)
        ):
            errors["status"] = "An open shift cannot contain closing values."
        if self.status == self.Status.CLOSED and any(
            value is None
            for value in (self.actual_cash_syp, self.difference_syp, self.closed_at, self.closed_by)
        ):
            errors["status"] = "A closed shift requires all closing values."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.register.code} — {self.cashier.employee_code} — {self.status}"


class POSSaleSequence(TenantModel):
    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_sale_sequence",
    )
    next_number = models.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_number__gte=1),
                name="pos_sale_sequence_positive",
            )
        ]


class POSSale(TenantModel):
    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"
        REFUNDED = "refunded", "Refunded"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_sales",
        db_index=False,
    )
    shift = models.ForeignKey(
        POSShift,
        on_delete=models.PROTECT,
        related_name="sales",
        db_index=False,
    )
    register = models.ForeignKey(
        POSRegister,
        on_delete=models.PROTECT,
        related_name="sales",
        db_index=False,
    )
    warehouse = models.ForeignKey(
        "organizations.Warehouse",
        on_delete=models.PROTECT,
        related_name="pos_sales",
    )
    cashier = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="pos_sales",
        db_index=False,
    )
    sale_number = models.CharField(max_length=32)
    idempotency_key = models.UUIDField()
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.COMPLETED,
    )
    exchange_rate_usd_to_syp = models.DecimalField(max_digits=18, decimal_places=4)
    subtotal_syp = models.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_syp = models.DecimalField(max_digits=18, decimal_places=2)
    amount_tendered_syp = models.DecimalField(max_digits=18, decimal_places=2)
    change_syp = models.DecimalField(max_digits=18, decimal_places=2)
    refunded_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    discount_snapshot = models.JSONField(default=list, blank=True)
    completed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-completed_at", "-id")
        indexes = [
            models.Index(
                fields=("organization", "-completed_at", "id"),
                name="pos_sale_list_idx",
            ),
            models.Index(
                fields=("organization", "shift", "-completed_at", "id"),
                name="pos_sale_shift_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "sale_number"),
                name="pos_sale_org_number_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "idempotency_key"),
                name="pos_sale_org_idem_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(exchange_rate_usd_to_syp__gt=0)
                & models.Q(subtotal_syp__gt=0)
                & models.Q(discount_syp__gte=0)
                & models.Q(discount_syp__lte=models.F("subtotal_syp"))
                & models.Q(total_syp__gt=0)
                & models.Q(amount_tendered_syp__gte=models.F("total_syp"))
                & models.Q(change_syp__gte=0)
                & models.Q(refunded_syp__gte=0)
                & models.Q(refunded_syp__lte=models.F("total_syp")),
                name="pos_sale_amounts_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(total_syp=models.F("subtotal_syp") - models.F("discount_syp")),
                name="pos_sale_total_equation",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    change_syp=models.F("amount_tendered_syp") - models.F("total_syp")
                ),
                name="pos_sale_change_equation",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        for field_name in ("shift", "register", "warehouse", "cashier"):
            related = getattr(self, field_name)
            if related is not None and related.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if self.shift_id:
            if self.register_id and self.shift.register_id != self.register_id:
                errors["register"] = "The register does not match the sale shift."
            if self.cashier_id and self.shift.cashier_id != self.cashier_id:
                errors["cashier"] = "The cashier does not match the sale shift."
        if (
            self.register_id
            and self.warehouse_id
            and self.register.warehouse_id != self.warehouse_id
        ):
            errors["warehouse"] = "The warehouse does not match the register."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.sale_number


class POSSaleLine(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_sale_lines",
        db_index=False,
    )
    sale = models.ForeignKey(
        POSSale,
        on_delete=models.PROTECT,
        related_name="lines",
        db_index=False,
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        related_name="pos_sale_lines",
        db_index=False,
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=3)
    returned_quantity = models.DecimalField(max_digits=18, decimal_places=3, default=0)
    refunded_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    original_unit_price = models.DecimalField(max_digits=18, decimal_places=2)
    original_currency = models.CharField(max_length=3, choices=ProductVariant.Currency.choices)
    exchange_rate_usd_to_syp = models.DecimalField(max_digits=18, decimal_places=4)
    unit_price_syp = models.DecimalField(max_digits=18, decimal_places=2)
    gross_syp = models.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    line_total_syp = models.DecimalField(max_digits=18, decimal_places=2)
    product_name_ar = models.CharField(max_length=180)
    product_name_en = models.CharField(max_length=180)
    variant_name_ar = models.CharField(max_length=180)
    variant_name_en = models.CharField(max_length=180)
    sku = models.CharField(max_length=80, blank=True)
    barcode = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=16, choices=ProductVariant.Unit.choices)
    unit_value = models.DecimalField(max_digits=12, decimal_places=3)
    sale_type = models.CharField(max_length=16, choices=ProductVariant.SaleType.choices)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("sale_id", "sort_order", "id")
        indexes = [
            models.Index(
                fields=("organization", "sale", "sort_order", "id"),
                name="pos_sale_line_sale_idx",
            ),
            models.Index(
                fields=("organization", "variant", "id"),
                name="pos_sale_line_variant_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("sale", "variant"),
                name="pos_sale_line_variant_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0)
                & models.Q(returned_quantity__gte=0)
                & models.Q(returned_quantity__lte=models.F("quantity"))
                & models.Q(refunded_syp__gte=0)
                & models.Q(refunded_syp__lte=models.F("line_total_syp"))
                & models.Q(original_unit_price__gt=0)
                & models.Q(exchange_rate_usd_to_syp__gt=0)
                & models.Q(unit_price_syp__gt=0)
                & models.Q(gross_syp__gt=0)
                & models.Q(discount_syp__gte=0)
                & models.Q(discount_syp__lte=models.F("gross_syp"))
                & models.Q(line_total_syp__gte=0),
                name="pos_sale_line_values_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(line_total_syp=models.F("gross_syp") - models.F("discount_syp")),
                name="pos_sale_line_total_eq",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        if self.sale_id and self.sale.organization_id != self.organization_id:
            errors["sale"] = "The sale belongs to another organization."
        if self.variant_id and self.variant.organization_id != self.organization_id:
            errors["variant"] = "The product variant belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.sale.sale_number} — {self.product_name_ar}"


class POSReturnSequence(TenantModel):
    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_return_sequence",
    )
    next_number = models.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_number__gte=1),
                name="pos_return_sequence_positive",
            )
        ]


class POSReturn(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_returns",
        db_index=False,
    )
    sale = models.ForeignKey(
        POSSale,
        on_delete=models.PROTECT,
        related_name="returns",
        db_index=False,
    )
    shift = models.ForeignKey(
        POSShift,
        on_delete=models.PROTECT,
        related_name="returns",
        db_index=False,
    )
    return_number = models.CharField(max_length=32)
    reason = models.CharField(max_length=500)
    total_refund_syp = models.DecimalField(max_digits=18, decimal_places=2)
    processed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="processed_pos_returns",
    )
    processed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-processed_at", "-id")
        indexes = [
            models.Index(
                fields=("organization", "-processed_at", "id"),
                name="pos_return_list_idx",
            ),
            models.Index(
                fields=("organization", "sale", "-processed_at", "id"),
                name="pos_return_sale_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "return_number"),
                name="pos_return_org_number_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(total_refund_syp__gte=0),
                name="pos_return_refund_nonnegative",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason="") & models.Q(reason=Trim("reason")),
                name="pos_return_reason_canon",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.reason = self.reason.strip()
        errors: dict[str, str] = {}
        for field_name in ("sale", "shift", "processed_by"):
            related = getattr(self, field_name)
            if related is not None and related.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.return_number


class POSReturnLine(TenantModel):
    class Condition(models.TextChoices):
        SALEABLE = "saleable", "Saleable"
        DAMAGED = "damaged", "Damaged"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_return_lines",
        db_index=False,
    )
    pos_return = models.ForeignKey(
        POSReturn,
        on_delete=models.PROTECT,
        related_name="lines",
        db_index=False,
    )
    sale_line = models.ForeignKey(
        POSSaleLine,
        on_delete=models.PROTECT,
        related_name="return_lines",
        db_index=False,
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        related_name="pos_return_lines",
        db_index=False,
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=3)
    condition = models.CharField(max_length=16, choices=Condition.choices)
    unit_refund_syp = models.DecimalField(max_digits=18, decimal_places=2)
    refund_amount_syp = models.DecimalField(max_digits=18, decimal_places=2)
    product_name_ar = models.CharField(max_length=180)
    product_name_en = models.CharField(max_length=180)
    variant_name_ar = models.CharField(max_length=180)
    variant_name_en = models.CharField(max_length=180)
    sku = models.CharField(max_length=80, blank=True)
    barcode = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=16, choices=ProductVariant.Unit.choices)
    unit_value = models.DecimalField(max_digits=12, decimal_places=3)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("pos_return_id", "sort_order", "id")
        indexes = [
            models.Index(
                fields=("organization", "pos_return", "sort_order", "id"),
                name="pos_ret_line_return_idx",
            ),
            models.Index(
                fields=("organization", "sale_line", "id"),
                name="pos_ret_line_sale_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("pos_return", "sale_line"),
                name="pos_ret_line_sale_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0)
                & models.Q(unit_refund_syp__gte=0)
                & models.Q(refund_amount_syp__gte=0),
                name="pos_ret_line_values_valid",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        for field_name in ("pos_return", "sale_line", "variant"):
            related = getattr(self, field_name)
            if related is not None and related.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if (
            self.pos_return_id
            and self.sale_line_id
            and self.sale_line.sale_id != self.pos_return.sale_id
        ):
            errors["sale_line"] = "The line does not belong to the returned sale."
        if self.sale_line_id and self.variant_id and self.sale_line.variant_id != self.variant_id:
            errors["variant"] = "The variant does not match the sale line."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.pos_return.return_number} — {self.product_name_ar}"


class POSCashMovement(TenantModel):
    class Type(models.TextChoices):
        SALE = "sale", "Cash sale"
        REFUND = "refund", "Cash refund"
        CASH_IN = "cash_in", "Cash in"
        CASH_OUT = "cash_out", "Cash out"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="pos_cash_movements",
        db_index=False,
    )
    shift = models.ForeignKey(
        POSShift,
        on_delete=models.PROTECT,
        related_name="cash_movements",
        db_index=False,
    )
    movement_type = models.CharField(max_length=16, choices=Type.choices)
    amount_syp = models.DecimalField(max_digits=18, decimal_places=2)
    reason = models.CharField(max_length=500)
    sale = models.ForeignKey(
        POSSale,
        on_delete=models.PROTECT,
        related_name="cash_movements",
        blank=True,
        null=True,
    )
    pos_return = models.OneToOneField(
        POSReturn,
        on_delete=models.PROTECT,
        related_name="cash_movement",
        blank=True,
        null=True,
    )
    performed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="pos_cash_movements",
    )

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=("organization", "shift", "-created_at", "id"),
                name="pos_cash_shift_idx",
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_syp__gt=0),
                name="pos_cash_amount_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason="") & models.Q(reason=Trim("reason")),
                name="pos_cash_reason_canon",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        movement_type="sale",
                        sale__isnull=False,
                        pos_return__isnull=True,
                    )
                    | models.Q(
                        movement_type="refund",
                        sale__isnull=False,
                        pos_return__isnull=False,
                    )
                    | models.Q(
                        movement_type__in=("cash_in", "cash_out"),
                        sale__isnull=True,
                        pos_return__isnull=True,
                    )
                ),
                name="pos_cash_sale_link_valid",
            ),
            models.UniqueConstraint(
                fields=("sale", "movement_type"),
                condition=models.Q(movement_type="sale"),
                name="pos_cash_sale_type_uniq",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.reason = self.reason.strip()
        errors: dict[str, str] = {}
        if self.shift_id and self.shift.organization_id != self.organization_id:
            errors["shift"] = "The shift belongs to another organization."
        sale = self.sale
        if sale is not None:
            if sale.organization_id != self.organization_id:
                errors["sale"] = "The sale belongs to another organization."
            elif (
                self.shift_id
                and sale.shift_id != self.shift_id
                and self.movement_type == self.Type.SALE
            ):
                errors["sale"] = "The sale does not belong to this shift."
        pos_return = self.pos_return
        if pos_return is not None:
            if pos_return.organization_id != self.organization_id:
                errors["pos_return"] = "The return belongs to another organization."
            elif sale is not None and pos_return.sale_id != sale.id:
                errors["pos_return"] = "The return does not belong to this sale."
            elif self.shift_id and pos_return.shift_id != self.shift_id:
                errors["pos_return"] = "The return does not belong to this shift."
        if self.performed_by_id and self.performed_by.organization_id != self.organization_id:
            errors["performed_by"] = "The employee belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.shift_id} — {self.movement_type} — {self.amount_syp}"
