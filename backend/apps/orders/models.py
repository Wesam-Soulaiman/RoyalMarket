from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.common.models import TenantModel


class DeliveryZone(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="delivery_zones",
        db_index=False,
    )
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    delivery_fee_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    minimum_order_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    free_delivery_threshold_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "sort_order", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "sort_order", "id"),
                name="orders_zone_list_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "name_ar"),
                name="orders_zone_org_name_ar_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "name_en"),
                name="orders_zone_org_name_en_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="orders_zone_name_ar_canon",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="orders_zone_name_en_canon",
            ),
            models.CheckConstraint(
                condition=models.Q(delivery_fee_syp__gte=0),
                name="orders_zone_fee_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(minimum_order_syp__isnull=True)
                | models.Q(minimum_order_syp__gte=0),
                name="orders_zone_min_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(free_delivery_threshold_syp__isnull=True)
                | models.Q(free_delivery_threshold_syp__gte=0),
                name="orders_zone_free_nonnegative",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        if (
            self.minimum_order_syp is not None
            and self.free_delivery_threshold_syp is not None
            and self.free_delivery_threshold_syp < self.minimum_order_syp
        ):
            raise ValidationError(
                {
                    "free_delivery_threshold_syp": (
                        "The free delivery threshold cannot be lower than the minimum order."
                    )
                }
            )

    def __str__(self) -> str:
        return self.name_ar


class CustomerAddress(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="customer_addresses",
        db_index=False,
    )
    customer = models.OneToOneField(
        "accounts.CustomerProfile",
        on_delete=models.PROTECT,
        related_name="address",
    )
    delivery_zone = models.ForeignKey(
        DeliveryZone,
        on_delete=models.PROTECT,
        related_name="customer_addresses",
        db_index=False,
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    description = models.CharField(max_length=500)
    floor_or_landmark = models.CharField(max_length=250, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "customer_id", "id")
        indexes = [
            models.Index(
                fields=("organization", "delivery_zone", "is_active", "id"),
                name="orders_address_zone_idx",
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(latitude__gte=Decimal("-90"))
                & models.Q(latitude__lte=Decimal("90")),
                name="orders_address_latitude_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(longitude__gte=Decimal("-180"))
                & models.Q(longitude__lte=Decimal("180")),
                name="orders_address_longitude_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(description="") & models.Q(description=Trim("description")),
                name="orders_address_desc_canon",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.description = self.description.strip()
        self.floor_or_landmark = self.floor_or_landmark.strip()
        errors: dict[str, str] = {}
        if self.customer_id and self.customer.organization_id != self.organization_id:
            errors["customer"] = "The customer belongs to another organization."
        if self.delivery_zone_id and self.delivery_zone.organization_id != self.organization_id:
            errors["delivery_zone"] = "The delivery zone belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.customer.user} — {self.delivery_zone.name_ar}"


class SalesExchangeRate(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="sales_exchange_rates",
        db_index=False,
    )
    usd_to_syp = models.DecimalField(max_digits=18, decimal_places=4)
    effective_at = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="created_sales_exchange_rates",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("organization_id", "-effective_at", "-created_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "-effective_at", "id"),
                name="orders_rate_history_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization",),
                condition=models.Q(is_active=True),
                name="orders_one_active_sales_rate",
            ),
            models.CheckConstraint(
                condition=models.Q(usd_to_syp__gt=0),
                name="orders_sales_rate_positive",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        created_by = self.created_by
        if created_by is not None and created_by.organization_id != self.organization_id:
            raise ValidationError({"created_by": "The employee belongs to another organization."})

    def __str__(self) -> str:
        return f"1 USD = {self.usd_to_syp} SYP"


class OrderSequence(TenantModel):
    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_sequence",
    )
    next_number = models.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_number__gte=1),
                name="orders_sequence_positive",
            )
        ]


class Order(TenantModel):
    class Status(models.TextChoices):
        NEW = "new", "New"
        ACCEPTED = "accepted", "Accepted"
        PICKING = "picking", "Picking"
        READY = "ready", "Ready"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        DELIVERED = "delivered", "Delivered"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"
        DELIVERY_FAILED = "delivery_failed", "Delivery failed"
        PARTIALLY_RETURNED = "partially_returned", "Partially returned"
        RETURNED = "returned", "Returned"

    class PaymentMethod(models.TextChoices):
        CASH_ON_DELIVERY = "cash_on_delivery", "Cash on delivery"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="orders",
        db_index=False,
    )
    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.PROTECT,
        related_name="orders",
        db_index=False,
    )
    warehouse = models.ForeignKey(
        "organizations.Warehouse",
        on_delete=models.PROTECT,
        related_name="orders",
        db_index=False,
    )
    customer = models.ForeignKey(
        "accounts.CustomerProfile",
        on_delete=models.PROTECT,
        related_name="orders",
        db_index=False,
    )
    address = models.ForeignKey(
        CustomerAddress,
        on_delete=models.PROTECT,
        related_name="orders",
        db_index=False,
    )
    delivery_zone = models.ForeignKey(
        DeliveryZone,
        on_delete=models.PROTECT,
        related_name="orders",
        db_index=False,
    )
    order_number = models.CharField(max_length=32)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.NEW)
    idempotency_key = models.UUIDField()
    payment_method = models.CharField(
        max_length=24,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH_ON_DELIVERY,
    )
    exchange_rate_usd_to_syp = models.DecimalField(max_digits=18, decimal_places=4)
    subtotal_syp = models.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    delivery_fee_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_syp = models.DecimalField(max_digits=18, decimal_places=2)
    delivery_zone_fee_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    delivery_zone_free_threshold_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    final_subtotal_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    final_discount_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    final_delivery_fee_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    final_total_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    notes = models.TextField(blank=True)
    customer_name = models.CharField(max_length=150)
    customer_phone = models.CharField(max_length=16)
    delivery_zone_name_ar = models.CharField(max_length=150)
    delivery_zone_name_en = models.CharField(max_length=150)
    address_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    address_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    address_description = models.CharField(max_length=500)
    address_floor_or_landmark = models.CharField(max_length=250, blank=True)
    accepted_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="accepted_orders",
        blank=True,
        null=True,
    )
    accepted_at = models.DateTimeField(blank=True, null=True)
    picking_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="picked_orders",
        blank=True,
        null=True,
    )
    picking_at = models.DateTimeField(blank=True, null=True)
    ready_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="readied_orders",
        blank=True,
        null=True,
    )
    ready_at = models.DateTimeField(blank=True, null=True)
    rejected_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="rejected_orders",
        blank=True,
        null=True,
    )
    rejected_at = models.DateTimeField(blank=True, null=True)
    rejection_reason = models.CharField(max_length=500, blank=True)
    cancelled_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="cancelled_orders",
        blank=True,
        null=True,
    )
    cancelled_at = models.DateTimeField(blank=True, null=True)
    cancellation_reason = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ("-created_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "status", "-created_at", "id"),
                name="orders_status_list_idx",
            ),
            models.Index(
                fields=("organization", "customer", "-created_at", "id"),
                name="orders_customer_list_idx",
            ),
            models.Index(
                fields=("organization", "warehouse", "status", "id"),
                name="orders_warehouse_status_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "order_number"),
                name="orders_org_number_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "idempotency_key"),
                name="orders_org_idempotency_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(exchange_rate_usd_to_syp__gt=0),
                name="orders_exchange_rate_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(subtotal_syp__gte=0)
                & models.Q(discount_syp__gte=0)
                & models.Q(delivery_fee_syp__gte=0)
                & models.Q(total_syp__gte=0),
                name="orders_amounts_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(discount_syp__lte=models.F("subtotal_syp")),
                name="orders_discount_lte_subtotal",
            ),
            models.CheckConstraint(
                condition=models.Q(delivery_zone_fee_syp__gte=0)
                & (
                    models.Q(delivery_zone_free_threshold_syp__isnull=True)
                    | models.Q(delivery_zone_free_threshold_syp__gte=0)
                ),
                name="orders_zone_amounts_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    total_syp=(
                        models.F("subtotal_syp")
                        - models.F("discount_syp")
                        + models.F("delivery_fee_syp")
                    )
                ),
                name="orders_total_equation",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(accepted_by__isnull=True, accepted_at__isnull=True)
                    | models.Q(accepted_by__isnull=False, accepted_at__isnull=False)
                ),
                name="orders_accepted_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(picking_by__isnull=True, picking_at__isnull=True)
                    | models.Q(picking_by__isnull=False, picking_at__isnull=False)
                ),
                name="orders_picking_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(ready_by__isnull=True, ready_at__isnull=True)
                    | models.Q(ready_by__isnull=False, ready_at__isnull=False)
                ),
                name="orders_ready_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(rejected_by__isnull=True, rejected_at__isnull=True)
                    | models.Q(rejected_by__isnull=False, rejected_at__isnull=False)
                ),
                name="orders_rejected_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(cancelled_by__isnull=True, cancelled_at__isnull=True)
                    | models.Q(cancelled_by__isnull=False, cancelled_at__isnull=False)
                ),
                name="orders_cancelled_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="rejected")
                | (
                    ~models.Q(rejection_reason="")
                    & models.Q(rejected_at__isnull=False)
                    & models.Q(rejected_by__isnull=False)
                ),
                name="orders_rejected_reason_required",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="cancelled")
                | (
                    ~models.Q(cancellation_reason="")
                    & models.Q(cancelled_at__isnull=False)
                    & models.Q(cancelled_by__isnull=False)
                ),
                name="orders_cancel_reason_required",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        final_subtotal_syp__isnull=True,
                        final_discount_syp__isnull=True,
                        final_delivery_fee_syp__isnull=True,
                        final_total_syp__isnull=True,
                    )
                    | models.Q(
                        final_subtotal_syp__isnull=False,
                        final_discount_syp__isnull=False,
                        final_delivery_fee_syp__isnull=False,
                        final_total_syp__isnull=False,
                    )
                ),
                name="orders_final_amounts_all_or_none",
            ),
            models.CheckConstraint(
                condition=models.Q(final_subtotal_syp__isnull=True)
                | (
                    models.Q(final_subtotal_syp__gte=0)
                    & models.Q(final_discount_syp__gte=0)
                    & models.Q(final_delivery_fee_syp__gte=0)
                    & models.Q(final_total_syp__gte=0)
                    & models.Q(final_discount_syp__lte=models.F("final_subtotal_syp"))
                    & models.Q(
                        final_total_syp=(
                            models.F("final_subtotal_syp")
                            - models.F("final_discount_syp")
                            + models.F("final_delivery_fee_syp")
                        )
                    )
                ),
                name="orders_final_amounts_valid",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.notes = self.notes.strip()
        self.customer_name = self.customer_name.strip()
        self.delivery_zone_name_ar = self.delivery_zone_name_ar.strip()
        self.delivery_zone_name_en = self.delivery_zone_name_en.strip()
        self.address_description = self.address_description.strip()
        self.address_floor_or_landmark = self.address_floor_or_landmark.strip()
        self.rejection_reason = self.rejection_reason.strip()
        self.cancellation_reason = self.cancellation_reason.strip()
        errors: dict[str, str] = {}
        for field_name in ("branch", "warehouse", "customer", "address", "delivery_zone"):
            relation = getattr(self, field_name)
            if relation.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if self.warehouse_id and self.branch_id and self.warehouse.branch_id != self.branch_id:
            errors["warehouse"] = "The warehouse must belong to the selected branch."
        for field_name in (
            "accepted_by",
            "picking_by",
            "ready_by",
            "rejected_by",
            "cancelled_by",
        ):
            employee = getattr(self, field_name)
            if employee is not None and employee.organization_id != self.organization_id:
                errors[field_name] = "The employee belongs to another organization."
        if self.address_id and self.customer_id and self.address.customer_id != self.customer_id:
            errors["address"] = "The address must belong to the selected customer."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.order_number


class OrderLine(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_lines",
        db_index=False,
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="lines",
        db_index=False,
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        related_name="order_lines",
        db_index=False,
    )
    requested_quantity = models.DecimalField(max_digits=18, decimal_places=3)
    reserved_quantity = models.DecimalField(max_digits=18, decimal_places=3)
    fulfilled_quantity = models.DecimalField(
        max_digits=18,
        decimal_places=3,
        blank=True,
        null=True,
    )
    original_unit_price = models.DecimalField(max_digits=18, decimal_places=2)
    original_currency = models.CharField(max_length=3, choices=ProductVariant.Currency.choices)
    exchange_rate_usd_to_syp = models.DecimalField(max_digits=18, decimal_places=4)
    unit_price_syp = models.DecimalField(max_digits=18, decimal_places=2)
    line_total_syp = models.DecimalField(max_digits=18, decimal_places=2)
    final_line_total_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    adjustment_reason = models.CharField(max_length=500, blank=True)
    is_removed = models.BooleanField(default=False)
    reviewed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="reviewed_order_lines",
        blank=True,
        null=True,
    )
    reviewed_at = models.DateTimeField(blank=True, null=True)
    product_name_ar = models.CharField(max_length=180)
    product_name_en = models.CharField(max_length=180)
    variant_name_ar = models.CharField(max_length=180)
    variant_name_en = models.CharField(max_length=180)
    category_name_ar = models.CharField(max_length=150)
    category_name_en = models.CharField(max_length=150)
    sku = models.CharField(max_length=80, blank=True)
    barcode = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=16, choices=ProductVariant.Unit.choices)
    unit_value = models.DecimalField(max_digits=12, decimal_places=3)
    sale_type = models.CharField(max_length=16, choices=ProductVariant.SaleType.choices)
    category_sort_order = models.PositiveIntegerField(default=0)
    product_sort_order = models.PositiveIntegerField(default=0)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = (
            "order_id",
            "category_sort_order",
            "product_sort_order",
            "sort_order",
            "id",
        )
        indexes = [
            models.Index(
                fields=("organization", "order", "sort_order", "id"),
                name="orders_line_order_idx",
            ),
            models.Index(
                fields=("organization", "variant", "id"),
                name="orders_line_variant_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("order", "variant"),
                name="orders_line_order_variant_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(requested_quantity__gt=0),
                name="orders_line_requested_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(reserved_quantity__gte=0),
                name="orders_line_reserved_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(original_unit_price__gt=0)
                & models.Q(exchange_rate_usd_to_syp__gt=0)
                & models.Q(unit_price_syp__gt=0)
                & models.Q(line_total_syp__gt=0),
                name="orders_line_prices_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        fulfilled_quantity__isnull=True,
                        final_line_total_syp__isnull=True,
                        reviewed_by__isnull=True,
                        reviewed_at__isnull=True,
                        is_removed=False,
                    )
                    | models.Q(
                        fulfilled_quantity__gt=0,
                        final_line_total_syp__gt=0,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                        is_removed=False,
                    )
                    | models.Q(
                        fulfilled_quantity=0,
                        final_line_total_syp=0,
                        reviewed_by__isnull=False,
                        reviewed_at__isnull=False,
                        is_removed=True,
                    )
                ),
                name="orders_line_review_state_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(fulfilled_quantity__isnull=True)
                | models.Q(fulfilled_quantity=models.F("requested_quantity"))
                | ~models.Q(adjustment_reason=""),
                name="orders_line_change_reason_required",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.adjustment_reason = self.adjustment_reason.strip()
        errors: dict[str, str] = {}
        if self.order_id and self.order.organization_id != self.organization_id:
            errors["order"] = "The order belongs to another organization."
        if self.variant_id and self.variant.organization_id != self.organization_id:
            errors["variant"] = "The product variant belongs to another organization."
        reviewer = self.reviewed_by
        if reviewer is not None and reviewer.organization_id != self.organization_id:
            errors["reviewed_by"] = "The employee belongs to another organization."
        if (
            self.fulfilled_quantity is not None
            and self.fulfilled_quantity != self.requested_quantity
            and not self.adjustment_reason
        ):
            errors["adjustment_reason"] = "A reason is required when quantity changes."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.order.order_number} — {self.product_name_ar}"


class InvoiceSequence(TenantModel):
    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="invoice_sequence",
    )
    next_number = models.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_number__gte=1),
                name="orders_invoice_sequence_positive",
            )
        ]


class Invoice(TenantModel):
    class Status(models.TextChoices):
        ISSUED = "issued", "Issued"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"
        REFUNDED = "refunded", "Refunded"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="invoices",
        db_index=False,
    )
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="invoice")
    invoice_number = models.CharField(max_length=32)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.ISSUED)
    payment_method = models.CharField(max_length=24, choices=Order.PaymentMethod.choices)
    exchange_rate_usd_to_syp = models.DecimalField(max_digits=18, decimal_places=4)
    subtotal_syp = models.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    delivery_fee_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_syp = models.DecimalField(max_digits=18, decimal_places=2)
    customer_name = models.CharField(max_length=150)
    customer_phone = models.CharField(max_length=16)
    delivery_zone_name_ar = models.CharField(max_length=150)
    delivery_zone_name_en = models.CharField(max_length=150)
    address_latitude = models.DecimalField(max_digits=9, decimal_places=6)
    address_longitude = models.DecimalField(max_digits=9, decimal_places=6)
    address_description = models.CharField(max_length=500)
    address_floor_or_landmark = models.CharField(max_length=250, blank=True)
    issued_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="issued_invoices",
    )
    issued_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-issued_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "-issued_at", "id"),
                name="orders_invoice_list_idx",
            ),
            models.Index(
                fields=("organization", "status", "-issued_at", "id"),
                name="orders_invoice_status_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "invoice_number"),
                name="orders_invoice_org_number_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(exchange_rate_usd_to_syp__gt=0),
                name="orders_invoice_rate_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(subtotal_syp__gte=0)
                & models.Q(discount_syp__gte=0)
                & models.Q(delivery_fee_syp__gte=0)
                & models.Q(total_syp__gte=0)
                & models.Q(discount_syp__lte=models.F("subtotal_syp")),
                name="orders_invoice_amounts_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    total_syp=(
                        models.F("subtotal_syp")
                        - models.F("discount_syp")
                        + models.F("delivery_fee_syp")
                    )
                ),
                name="orders_invoice_total_equation",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        if self.order_id and self.order.organization_id != self.organization_id:
            errors["order"] = "The order belongs to another organization."
        if self.issued_by_id and self.issued_by.organization_id != self.organization_id:
            errors["issued_by"] = "The employee belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.invoice_number


class InvoiceLine(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="invoice_lines",
        db_index=False,
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="lines",
        db_index=False,
    )
    order_line = models.OneToOneField(
        OrderLine,
        on_delete=models.PROTECT,
        related_name="invoice_line",
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        related_name="invoice_lines",
        db_index=False,
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=3)
    original_unit_price = models.DecimalField(max_digits=18, decimal_places=2)
    original_currency = models.CharField(max_length=3, choices=ProductVariant.Currency.choices)
    exchange_rate_usd_to_syp = models.DecimalField(max_digits=18, decimal_places=4)
    unit_price_syp = models.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    line_total_syp = models.DecimalField(max_digits=18, decimal_places=2)
    product_name_ar = models.CharField(max_length=180)
    product_name_en = models.CharField(max_length=180)
    variant_name_ar = models.CharField(max_length=180)
    variant_name_en = models.CharField(max_length=180)
    category_name_ar = models.CharField(max_length=180)
    category_name_en = models.CharField(max_length=180)
    sku = models.CharField(max_length=80, blank=True)
    barcode = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=16, choices=ProductVariant.Unit.choices)
    unit_value = models.DecimalField(max_digits=18, decimal_places=3)
    sale_type = models.CharField(max_length=16, choices=ProductVariant.SaleType.choices)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("invoice_id", "sort_order", "id")
        indexes = [
            models.Index(
                fields=("invoice", "sort_order", "id"),
                name="orders_invoice_line_idx",
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0)
                & models.Q(original_unit_price__gt=0)
                & models.Q(exchange_rate_usd_to_syp__gt=0)
                & models.Q(unit_price_syp__gt=0)
                & models.Q(discount_syp__gte=0)
                & models.Q(line_total_syp__gt=0),
                name="orders_invoice_line_values_valid",
            )
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        for field_name in ("invoice", "order_line", "variant"):
            related = getattr(self, field_name)
            if related is not None and related.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if (
            self.invoice_id
            and self.order_line_id
            and self.order_line.order_id != self.invoice.order_id
        ):
            errors["order_line"] = "The line does not belong to the invoiced order."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.invoice.invoice_number} — {self.product_name_ar}"


class OrderReturnSequence(TenantModel):
    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_return_sequence",
    )
    next_number = models.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_number__gte=1),
                name="orders_return_seq_positive",
            )
        ]


class OrderReturn(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_returns",
        db_index=False,
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="returns",
        db_index=False,
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="returns",
        db_index=False,
    )
    return_number = models.CharField(max_length=32)
    reason = models.CharField(max_length=500)
    notes = models.TextField(blank=True)
    refund_delivery_fee = models.BooleanField(default=False)
    product_refund_syp = models.DecimalField(max_digits=18, decimal_places=2)
    delivery_refund_syp = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    total_refund_syp = models.DecimalField(max_digits=18, decimal_places=2)
    processed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="processed_order_returns",
    )
    processed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-processed_at", "-id")
        indexes = [
            models.Index(
                fields=("organization", "-processed_at", "id"),
                name="orders_return_list_idx",
            ),
            models.Index(
                fields=("organization", "order", "-processed_at", "id"),
                name="orders_return_order_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "return_number"),
                name="orders_return_org_number_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(product_refund_syp__gte=0)
                & models.Q(delivery_refund_syp__gte=0)
                & models.Q(total_refund_syp__gte=0),
                name="orders_return_amounts_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    total_refund_syp=(
                        models.F("product_refund_syp") + models.F("delivery_refund_syp")
                    )
                ),
                name="orders_return_total_equation",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason="") & models.Q(reason=Trim("reason")),
                name="orders_return_reason_canon",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.reason = self.reason.strip()
        self.notes = self.notes.strip()
        errors: dict[str, str] = {}
        if self.order_id and self.order.organization_id != self.organization_id:
            errors["order"] = "The order belongs to another organization."
        if self.invoice_id:
            if self.invoice.organization_id != self.organization_id:
                errors["invoice"] = "The invoice belongs to another organization."
            elif self.order_id and self.invoice.order_id != self.order_id:
                errors["invoice"] = "The invoice does not belong to the selected order."
        if self.processed_by_id and self.processed_by.organization_id != self.organization_id:
            errors["processed_by"] = "The employee belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.return_number


class OrderReturnLine(TenantModel):
    class Condition(models.TextChoices):
        SALEABLE = "saleable", "Saleable"
        DAMAGED = "damaged", "Damaged"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_return_lines",
        db_index=False,
    )
    order_return = models.ForeignKey(
        OrderReturn,
        on_delete=models.PROTECT,
        related_name="lines",
        db_index=False,
    )
    invoice_line = models.ForeignKey(
        InvoiceLine,
        on_delete=models.PROTECT,
        related_name="return_lines",
        db_index=False,
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        related_name="order_return_lines",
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
    unit_value = models.DecimalField(max_digits=18, decimal_places=3)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("order_return_id", "sort_order", "id")
        indexes = [
            models.Index(
                fields=("organization", "order_return", "sort_order", "id"),
                name="orders_ret_line_return_idx",
            ),
            models.Index(
                fields=("organization", "invoice_line", "id"),
                name="orders_ret_line_invoice_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("order_return", "invoice_line"),
                name="orders_ret_line_invoice_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0)
                & models.Q(unit_refund_syp__gte=0)
                & models.Q(refund_amount_syp__gte=0),
                name="orders_ret_line_values_valid",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        for field_name in ("order_return", "invoice_line", "variant"):
            related = getattr(self, field_name)
            if related is not None and related.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if (
            self.order_return_id
            and self.invoice_line_id
            and self.invoice_line.invoice_id != self.order_return.invoice_id
        ):
            errors["invoice_line"] = "The line does not belong to the returned invoice."
        if (
            self.invoice_line_id
            and self.variant_id
            and self.invoice_line.variant_id != self.variant_id
        ):
            errors["variant"] = "The variant does not match the invoice line."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.order_return.return_number} — {self.product_name_ar}"


class Refund(TenantModel):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"

    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="refunds",
        db_index=False,
    )
    order_return = models.OneToOneField(
        OrderReturn,
        on_delete=models.PROTECT,
        related_name="refund",
    )
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="refunds",
        db_index=False,
    )
    amount_syp = models.DecimalField(max_digits=18, decimal_places=2)
    method = models.CharField(max_length=16, choices=Method.choices, default=Method.CASH)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.COMPLETED)
    notes = models.CharField(max_length=500, blank=True)
    processed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="processed_refunds",
    )
    processed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-processed_at", "-id")
        indexes = [
            models.Index(
                fields=("organization", "invoice", "-processed_at", "id"),
                name="orders_refund_invoice_idx",
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_syp__gte=0),
                name="orders_refund_amount_valid",
            )
        ]

    def clean(self) -> None:
        super().clean()
        self.notes = self.notes.strip()
        errors: dict[str, str] = {}
        if self.order_return_id:
            if self.order_return.organization_id != self.organization_id:
                errors["order_return"] = "The return belongs to another organization."
            elif self.invoice_id and self.order_return.invoice_id != self.invoice_id:
                errors["invoice"] = "The refund invoice does not match the return invoice."
        if self.invoice_id and self.invoice.organization_id != self.organization_id:
            errors["invoice"] = "The invoice belongs to another organization."
        if self.processed_by_id and self.processed_by.organization_id != self.organization_id:
            errors["processed_by"] = "The employee belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.order_return.return_number} — {self.amount_syp} SYP"


class OrderStatusEvent(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_status_events",
        db_index=False,
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="status_events",
        db_index=False,
    )
    from_status = models.CharField(max_length=24, choices=Order.Status.choices, blank=True)
    to_status = models.CharField(max_length=24, choices=Order.Status.choices)
    reason = models.CharField(max_length=500, blank=True)
    actor = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="order_status_events",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("order_id", "created_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "order", "created_at", "id"),
                name="orders_event_order_idx",
            )
        ]

    def clean(self) -> None:
        super().clean()
        self.reason = self.reason.strip()
        errors: dict[str, str] = {}
        if self.order_id and self.order.organization_id != self.organization_id:
            errors["order"] = "The order belongs to another organization."
        actor = self.actor
        if actor is not None and actor.organization_id != self.organization_id:
            errors["actor"] = "The employee belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.order.order_number}: {self.from_status or '—'} → {self.to_status}"
