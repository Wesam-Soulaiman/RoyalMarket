from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.common.models import TenantModel


class InventoryBalance(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="inventory_balances",
        db_index=False,
    )
    warehouse = models.ForeignKey(
        "organizations.Warehouse",
        on_delete=models.PROTECT,
        related_name="inventory_balances",
        db_index=False,
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="inventory_balances",
        db_index=False,
    )
    on_hand = models.DecimalField(max_digits=18, decimal_places=3, default=0)
    reserved = models.DecimalField(max_digits=18, decimal_places=3, default=0)
    low_stock_threshold = models.DecimalField(max_digits=18, decimal_places=3, default=0)
    nearest_expiry_date = models.DateField(blank=True, null=True)

    class Meta:
        ordering = ("organization_id", "warehouse_id", "variant_id", "id")
        indexes = [
            models.Index(
                fields=("organization", "warehouse", "nearest_expiry_date", "id"),
                name="inventory_expiry_list_idx",
            ),
            models.Index(
                fields=("organization", "warehouse", "updated_at", "id"),
                name="inv_balance_updated_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "warehouse", "variant"),
                name="inventory_balance_org_wh_variant_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(on_hand__gte=0),
                name="inventory_balance_on_hand_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(reserved__gte=0),
                name="inventory_balance_reserved_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(low_stock_threshold__gte=0),
                name="inventory_balance_threshold_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(reserved__lte=models.F("on_hand")),
                name="inventory_balance_reserved_lte_on_hand",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.warehouse.code} — {self.variant}"

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        if (
            self.organization_id
            and self.warehouse_id
            and self.warehouse.organization_id != self.organization_id
        ):
            errors["warehouse"] = "The warehouse must belong to the same organization."
        if (
            self.organization_id
            and self.variant_id
            and self.variant.organization_id != self.organization_id
        ):
            errors["variant"] = "The product variant must belong to the same organization."
        if self.reserved > self.on_hand:
            errors["reserved"] = "Reserved stock cannot exceed on-hand stock."
        if errors:
            raise ValidationError(errors)

    @property
    def available(self) -> Decimal:
        return self.on_hand - self.reserved

    @property
    def is_out_of_stock(self) -> bool:
        return self.available <= 0

    @property
    def is_low_stock(self) -> bool:
        return 0 < self.available <= self.low_stock_threshold

    @property
    def days_until_expiry(self) -> int | None:
        if self.nearest_expiry_date is None:
            return None
        return (self.nearest_expiry_date - timezone.localdate()).days


class StockMovement(TenantModel):
    class Type(models.TextChoices):
        OPENING = "opening", "Opening balance"
        PURCHASE_RECEIPT = "purchase_receipt", "Purchase receipt"
        RESERVATION = "reservation", "Reservation"
        RESERVATION_RELEASE = "reservation_release", "Reservation release"
        ONLINE_SALE = "online_sale", "Online sale"
        POS_SALE = "pos_sale", "POS sale"
        RETURN_GOOD = "return_good", "Return to saleable stock"
        RETURN_DAMAGED = "return_damaged", "Damaged return"
        EXPIRY = "expiry", "Expiry"
        LOSS = "loss", "Breakage or loss"
        COUNT_ADJUSTMENT = "count_adjustment", "Stock count adjustment"
        ADMIN_ADJUSTMENT = "admin_adjustment", "Manual admin adjustment"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="stock_movements",
        db_index=False,
    )
    balance = models.ForeignKey(
        InventoryBalance,
        on_delete=models.PROTECT,
        related_name="movements",
        db_index=False,
    )
    warehouse = models.ForeignKey(
        "organizations.Warehouse",
        on_delete=models.PROTECT,
        related_name="stock_movements",
        db_index=False,
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="stock_movements",
        db_index=False,
    )
    movement_type = models.CharField(max_length=32, choices=Type.choices)
    on_hand_before = models.DecimalField(max_digits=18, decimal_places=3)
    on_hand_delta = models.DecimalField(max_digits=18, decimal_places=3)
    on_hand_after = models.DecimalField(max_digits=18, decimal_places=3)
    reserved_before = models.DecimalField(max_digits=18, decimal_places=3)
    reserved_delta = models.DecimalField(max_digits=18, decimal_places=3)
    reserved_after = models.DecimalField(max_digits=18, decimal_places=3)
    unit = models.CharField(max_length=16, choices=ProductVariant.Unit.choices)
    unit_value = models.DecimalField(max_digits=12, decimal_places=3)
    reason = models.CharField(max_length=500)
    reference_type = models.CharField(max_length=80, blank=True)
    reference_id = models.CharField(max_length=100, blank=True)
    actor = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="stock_movements",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(
                fields=("organization", "warehouse", "created_at", "id"),
                name="inventory_move_wh_time_idx",
            ),
            models.Index(
                fields=("organization", "variant", "created_at", "id"),
                name="inv_move_variant_time_idx",
            ),
            models.Index(
                fields=("organization", "reference_type", "reference_id"),
                name="inventory_move_reference_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(on_hand_after__gte=0),
                name="inventory_move_on_hand_after_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(reserved_after__gte=0),
                name="inventory_move_reserved_after_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(reserved_after__lte=models.F("on_hand_after")),
                name="inventory_move_reserved_lte_on_hand",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    on_hand_after=models.F("on_hand_before") + models.F("on_hand_delta")
                ),
                name="inventory_move_on_hand_equation",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    reserved_after=models.F("reserved_before") + models.F("reserved_delta")
                ),
                name="inventory_move_reserved_equation",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason="") & models.Q(reason=Trim("reason")),
                name="inventory_move_reason_canonical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_movement_type_display()} — {self.variant}"

    def clean(self) -> None:
        super().clean()
        self.reason = self.reason.strip()
        self.reference_type = self.reference_type.strip().lower()
        self.reference_id = self.reference_id.strip()
        errors: dict[str, str] = {}
        if self.balance_id:
            if self.balance.organization_id != self.organization_id:
                errors["balance"] = "The balance must belong to the same organization."
            if self.balance.warehouse_id != self.warehouse_id:
                errors["warehouse"] = "The movement warehouse must match its balance."
            if self.balance.variant_id != self.variant_id:
                errors["variant"] = "The movement variant must match its balance."
        if self.actor is not None and self.actor.organization_id != self.organization_id:
            errors["actor"] = "The employee must belong to the same organization."
        if self.on_hand_after != self.on_hand_before + self.on_hand_delta:
            errors["on_hand_after"] = "The on-hand movement equation is invalid."
        if self.reserved_after != self.reserved_before + self.reserved_delta:
            errors["reserved_after"] = "The reserved movement equation is invalid."
        if self.reserved_after > self.on_hand_after:
            errors["reserved_after"] = "Reserved stock cannot exceed on-hand stock."
        if errors:
            raise ValidationError(errors)
