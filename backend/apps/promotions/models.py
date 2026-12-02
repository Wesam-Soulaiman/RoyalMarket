import re
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim, Upper
from django.utils import timezone

from apps.common.models import TenantModel


def marketing_banner_original_path(instance: "MarketingBanner", filename: str) -> str:
    extension = Path(filename).suffix.lower()
    return (
        f"organizations/{instance.organization_id}/marketing/banners/"
        f"{instance.id}/original{extension}"
    )


class DiscountScope(models.TextChoices):
    ORDER = "order", "Entire order"
    CATEGORY = "category", "Categories"
    PRODUCT = "product", "Products"
    VARIANT = "variant", "Product variants"


class DiscountType(models.TextChoices):
    PERCENTAGE = "percentage", "Percentage"
    FIXED_AMOUNT = "fixed_amount", "Fixed amount"
    BUY_X_GET_Y = "buy_x_get_y", "Buy X get Y"


class CouponDiscountType(models.TextChoices):
    PERCENTAGE = "percentage", "Percentage"
    FIXED_AMOUNT = "fixed_amount", "Fixed amount"


class Promotion(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="promotions",
        db_index=False,
    )
    name_ar = models.CharField(max_length=180)
    name_en = models.CharField(max_length=180)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    discount_type = models.CharField(max_length=20, choices=DiscountType.choices)
    scope = models.CharField(max_length=16, choices=DiscountScope.choices)
    value = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    buy_quantity = models.PositiveIntegerField(blank=True, null=True)
    get_quantity = models.PositiveIntegerField(blank=True, null=True)
    minimum_order_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    maximum_discount_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    priority = models.PositiveIntegerField(default=100)
    is_combinable_with_coupon = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="created_promotions",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("-is_active", "priority", "-starts_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "starts_at", "ends_at", "priority", "id"),
                name="promo_active_window_idx",
            ),
            models.Index(
                fields=("organization", "scope", "discount_type", "is_active", "id"),
                name="promo_scope_type_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="promo_name_ar_canon",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="promo_name_en_canon",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="promo_window_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(minimum_order_syp__isnull=True) | models.Q(minimum_order_syp__gte=0)
                )
                & (
                    models.Q(maximum_discount_syp__isnull=True)
                    | models.Q(maximum_discount_syp__gt=0)
                ),
                name="promo_limits_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        discount_type=DiscountType.PERCENTAGE,
                        value__gt=0,
                        value__lte=100,
                        buy_quantity__isnull=True,
                        get_quantity__isnull=True,
                    )
                    | models.Q(
                        discount_type=DiscountType.FIXED_AMOUNT,
                        value__gt=0,
                        buy_quantity__isnull=True,
                        get_quantity__isnull=True,
                    )
                    | models.Q(
                        discount_type=DiscountType.BUY_X_GET_Y,
                        value=0,
                        buy_quantity__gt=0,
                        get_quantity__gt=0,
                    )
                ),
                name="promo_rule_values_valid",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.description_ar = self.description_ar.strip()
        self.description_en = self.description_en.strip()
        errors: dict[str, str] = {}
        created_by = self.created_by
        if created_by is not None and created_by.organization_id != self.organization_id:
            errors["created_by"] = "The employee belongs to another organization."
        if self.ends_at <= self.starts_at:
            errors["ends_at"] = "The end must be later than the start."
        if self.discount_type == DiscountType.PERCENTAGE and not Decimal("0") < self.value <= 100:
            errors["value"] = "Percentage discounts must be between 0 and 100."
        if self.discount_type == DiscountType.FIXED_AMOUNT and self.value <= 0:
            errors["value"] = "The fixed discount must be greater than zero."
        if self.discount_type == DiscountType.BUY_X_GET_Y and (
            not self.buy_quantity or not self.get_quantity
        ):
            errors["buy_quantity"] = "Buy and free quantities are required."
        if errors:
            raise ValidationError(errors)

    @property
    def is_current(self) -> bool:
        now = timezone.now()
        return self.is_active and self.starts_at <= now < self.ends_at

    def __str__(self) -> str:
        return self.name_ar


class PromotionTarget(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="promotion_targets",
        db_index=False,
    )
    promotion = models.ForeignKey(
        Promotion,
        on_delete=models.CASCADE,
        related_name="targets",
        db_index=False,
    )
    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.PROTECT,
        related_name="promotion_targets",
        blank=True,
        null=True,
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="promotion_targets",
        blank=True,
        null=True,
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="promotion_targets",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("promotion_id", "id")
        indexes = [
            models.Index(fields=("organization", "promotion", "id"), name="promo_target_list_idx"),
            models.Index(fields=("organization", "category", "id"), name="promo_target_cat_idx"),
            models.Index(fields=("organization", "product", "id"), name="promo_target_prod_idx"),
            models.Index(fields=("organization", "variant", "id"), name="promo_target_var_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(category__isnull=False, product__isnull=True, variant__isnull=True)
                    | models.Q(category__isnull=True, product__isnull=False, variant__isnull=True)
                    | models.Q(category__isnull=True, product__isnull=True, variant__isnull=False)
                ),
                name="promo_target_exactly_one",
            ),
            models.UniqueConstraint(
                fields=("promotion", "category"),
                condition=models.Q(category__isnull=False),
                name="promo_target_category_uniq",
            ),
            models.UniqueConstraint(
                fields=("promotion", "product"),
                condition=models.Q(product__isnull=False),
                name="promo_target_product_uniq",
            ),
            models.UniqueConstraint(
                fields=("promotion", "variant"),
                condition=models.Q(variant__isnull=False),
                name="promo_target_variant_uniq",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        if self.promotion_id and self.promotion.organization_id != self.organization_id:
            errors["promotion"] = "The promotion belongs to another organization."
        selected = [
            ("category", self.category),
            ("product", self.product),
            ("variant", self.variant),
        ]
        non_empty = [(name, value) for name, value in selected if value is not None]
        if len(non_empty) != 1:
            errors["category"] = "Exactly one target is required."
        else:
            name, value = non_empty[0]
            if value.organization_id != self.organization_id:
                errors[name] = "The target belongs to another organization."
            if self.promotion_id and self.promotion.scope != name:
                errors[name] = "The target type does not match the promotion scope."
        if errors:
            raise ValidationError(errors)


class Coupon(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="coupons",
        db_index=False,
    )
    code = models.CharField(max_length=40)
    name_ar = models.CharField(max_length=180)
    name_en = models.CharField(max_length=180)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    discount_type = models.CharField(
        max_length=20,
        choices=CouponDiscountType.choices,
    )
    scope = models.CharField(max_length=16, choices=DiscountScope.choices)
    value = models.DecimalField(max_digits=18, decimal_places=2)
    minimum_order_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    maximum_discount_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    usage_limit_total = models.PositiveIntegerField(blank=True, null=True)
    usage_limit_per_customer = models.PositiveIntegerField(default=1)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_combinable_with_promotions = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="created_coupons",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("-is_active", "-starts_at", "code", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "starts_at", "ends_at", "id"),
                name="promo_coupon_window_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="promo_coupon_org_code_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(code="") & models.Q(code=Upper(Trim("code"))),
                name="promo_coupon_code_canon",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="promo_coupon_name_ar_canon",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="promo_coupon_name_en_canon",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="promo_coupon_window_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(minimum_order_syp__isnull=True) | models.Q(minimum_order_syp__gte=0)
                )
                & (
                    models.Q(maximum_discount_syp__isnull=True)
                    | models.Q(maximum_discount_syp__gt=0)
                )
                & (models.Q(usage_limit_total__isnull=True) | models.Q(usage_limit_total__gt=0))
                & models.Q(usage_limit_per_customer__gt=0),
                name="promo_coupon_limits_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        discount_type=DiscountType.PERCENTAGE,
                        value__gt=0,
                        value__lte=100,
                    )
                    | models.Q(discount_type=DiscountType.FIXED_AMOUNT, value__gt=0)
                ),
                name="promo_coupon_value_valid",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.code = self.code.strip().upper()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.description_ar = self.description_ar.strip()
        self.description_en = self.description_en.strip()
        errors: dict[str, str] = {}
        created_by = self.created_by
        if created_by is not None and created_by.organization_id != self.organization_id:
            errors["created_by"] = "The employee belongs to another organization."
        if self.ends_at <= self.starts_at:
            errors["ends_at"] = "The end must be later than the start."
        if self.discount_type == DiscountType.PERCENTAGE and not Decimal("0") < self.value <= 100:
            errors["value"] = "Percentage discounts must be between 0 and 100."
        if self.discount_type == DiscountType.FIXED_AMOUNT and self.value <= 0:
            errors["value"] = "The fixed discount must be greater than zero."
        if errors:
            raise ValidationError(errors)

    @property
    def is_current(self) -> bool:
        now = timezone.now()
        return self.is_active and self.starts_at <= now < self.ends_at

    def __str__(self) -> str:
        return self.code


class CouponTarget(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="coupon_targets",
        db_index=False,
    )
    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.CASCADE,
        related_name="targets",
        db_index=False,
    )
    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.PROTECT,
        related_name="coupon_targets",
        blank=True,
        null=True,
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="coupon_targets",
        blank=True,
        null=True,
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="coupon_targets",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("coupon_id", "id")
        indexes = [
            models.Index(fields=("organization", "coupon", "id"), name="promo_coupon_target_idx"),
            models.Index(fields=("organization", "category", "id"), name="promo_coupon_cat_idx"),
            models.Index(fields=("organization", "product", "id"), name="promo_coupon_prod_idx"),
            models.Index(fields=("organization", "variant", "id"), name="promo_coupon_var_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(category__isnull=False, product__isnull=True, variant__isnull=True)
                    | models.Q(category__isnull=True, product__isnull=False, variant__isnull=True)
                    | models.Q(category__isnull=True, product__isnull=True, variant__isnull=False)
                ),
                name="promo_coupon_target_one",
            ),
            models.UniqueConstraint(
                fields=("coupon", "category"),
                condition=models.Q(category__isnull=False),
                name="promo_coupon_target_cat_uniq",
            ),
            models.UniqueConstraint(
                fields=("coupon", "product"),
                condition=models.Q(product__isnull=False),
                name="promo_coupon_target_prod_uniq",
            ),
            models.UniqueConstraint(
                fields=("coupon", "variant"),
                condition=models.Q(variant__isnull=False),
                name="promo_coupon_target_var_uniq",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        if self.coupon_id and self.coupon.organization_id != self.organization_id:
            errors["coupon"] = "The coupon belongs to another organization."
        selected = [
            ("category", self.category),
            ("product", self.product),
            ("variant", self.variant),
        ]
        non_empty = [(name, value) for name, value in selected if value is not None]
        if len(non_empty) != 1:
            errors["category"] = "Exactly one target is required."
        else:
            name, value = non_empty[0]
            if value.organization_id != self.organization_id:
                errors[name] = "The target belongs to another organization."
            if self.coupon_id and self.coupon.scope != name:
                errors[name] = "The target type does not match the coupon scope."
        if errors:
            raise ValidationError(errors)


class OrderDiscount(TenantModel):
    class Source(models.TextChoices):
        PROMOTION = "promotion", "Promotion"
        COUPON = "coupon", "Coupon"
        MANUAL = "manual", "Manual"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_discounts",
        db_index=False,
    )
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="discounts",
        db_index=False,
    )
    source = models.CharField(max_length=16, choices=Source.choices)
    promotion = models.ForeignKey(
        Promotion,
        on_delete=models.PROTECT,
        related_name="order_discounts",
        blank=True,
        null=True,
    )
    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.PROTECT,
        related_name="order_discounts",
        blank=True,
        null=True,
    )
    source_name_ar = models.CharField(max_length=180)
    source_name_en = models.CharField(max_length=180)
    code = models.CharField(max_length=40, blank=True)
    discount_type = models.CharField(max_length=20, choices=DiscountType.choices)
    amount_syp = models.DecimalField(max_digits=18, decimal_places=2)
    final_amount_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    rule_snapshot = models.JSONField(default=dict)

    class Meta:
        ordering = ("order_id", "created_at", "id")
        indexes = [
            models.Index(fields=("organization", "order", "id"), name="promo_order_discount_idx"),
            models.Index(
                fields=("organization", "source", "-created_at", "id"),
                name="promo_discount_source_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_syp__gt=0)
                & (models.Q(final_amount_syp__isnull=True) | models.Q(final_amount_syp__gte=0)),
                name="promo_order_discount_amounts",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        source="promotion",
                        promotion__isnull=False,
                        coupon__isnull=True,
                        code="",
                    )
                    | models.Q(
                        source="coupon",
                        promotion__isnull=True,
                        coupon__isnull=False,
                    )
                    | models.Q(
                        source="manual",
                        promotion__isnull=True,
                        coupon__isnull=True,
                    )
                ),
                name="promo_order_discount_source",
            ),
            models.UniqueConstraint(
                fields=("order", "promotion"),
                condition=models.Q(promotion__isnull=False),
                name="promo_order_promotion_uniq",
            ),
            models.UniqueConstraint(
                fields=("order", "coupon"),
                condition=models.Q(coupon__isnull=False),
                name="promo_order_coupon_uniq",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.source_name_ar = self.source_name_ar.strip()
        self.source_name_en = self.source_name_en.strip()
        self.code = self.code.strip().upper()
        errors: dict[str, str] = {}
        for field_name in ("order", "promotion", "coupon"):
            related = getattr(self, field_name)
            if related is not None and related.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if errors:
            raise ValidationError(errors)


class OrderLineDiscount(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="order_line_discounts",
        db_index=False,
    )
    order_discount = models.ForeignKey(
        OrderDiscount,
        on_delete=models.PROTECT,
        related_name="line_allocations",
        db_index=False,
    )
    order_line = models.ForeignKey(
        "orders.OrderLine",
        on_delete=models.PROTECT,
        related_name="discount_allocations",
        db_index=False,
    )
    amount_syp = models.DecimalField(max_digits=18, decimal_places=2)
    final_amount_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("order_discount_id", "order_line_id", "id")
        indexes = [
            models.Index(
                fields=("organization", "order_line", "id"),
                name="promo_line_discount_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("order_discount", "order_line"),
                name="promo_discount_line_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(amount_syp__gt=0)
                & (models.Q(final_amount_syp__isnull=True) | models.Q(final_amount_syp__gte=0)),
                name="promo_line_discount_amounts",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        if self.order_discount_id:
            if self.order_discount.organization_id != self.organization_id:
                errors["order_discount"] = "The discount belongs to another organization."
            elif self.order_line_id and self.order_discount.order_id != self.order_line.order_id:
                errors["order_line"] = "The line does not belong to the discounted order."
        if self.order_line_id and self.order_line.organization_id != self.organization_id:
            errors["order_line"] = "The line belongs to another organization."
        if errors:
            raise ValidationError(errors)


class CouponRedemption(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="coupon_redemptions",
        db_index=False,
    )
    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.PROTECT,
        related_name="redemptions",
        db_index=False,
    )
    customer = models.ForeignKey(
        "accounts.CustomerProfile",
        on_delete=models.PROTECT,
        related_name="coupon_redemptions",
        db_index=False,
    )
    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="coupon_redemption",
    )
    order_discount = models.OneToOneField(
        OrderDiscount,
        on_delete=models.PROTECT,
        related_name="coupon_redemption",
    )
    code = models.CharField(max_length=40)
    discount_syp = models.DecimalField(max_digits=18, decimal_places=2)
    redeemed_at = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("-redeemed_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "coupon", "is_active", "-redeemed_at", "id"),
                name="promo_redemption_coupon_idx",
            ),
            models.Index(
                fields=(
                    "organization",
                    "coupon",
                    "customer",
                    "is_active",
                    "-redeemed_at",
                    "id",
                ),
                name="promo_redemption_customer_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(code="")
                & models.Q(code=Upper(Trim("code")))
                & models.Q(discount_syp__gt=0),
                name="promo_redemption_values",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.code = self.code.strip().upper()
        errors: dict[str, str] = {}
        for field_name in ("coupon", "customer", "order", "order_discount"):
            related = getattr(self, field_name)
            if related is not None and related.organization_id != self.organization_id:
                errors[field_name] = "The related record belongs to another organization."
        if self.order_discount_id and self.order_id:
            if self.order_discount.order_id != self.order_id:
                errors["order_discount"] = "The discount does not belong to the order."
            if self.order_discount.coupon_id != self.coupon_id:
                errors["order_discount"] = "The discount does not belong to the coupon."
        if errors:
            raise ValidationError(errors)


class MarketingBanner(TenantModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    class TargetType(models.TextChoices):
        NONE = "none", "No link"
        PRODUCTS = "products", "All products"
        OFFERS = "offers", "Offers"
        CATEGORY = "category", "Category"
        PRODUCT = "product", "Product"
        EXTERNAL = "external", "External URL"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="marketing_banners",
        db_index=False,
    )
    title_ar = models.CharField(max_length=180)
    title_en = models.CharField(max_length=180)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    button_label_ar = models.CharField(max_length=80, blank=True)
    button_label_en = models.CharField(max_length=80, blank=True)
    alt_text_ar = models.CharField(max_length=180, blank=True)
    alt_text_en = models.CharField(max_length=180, blank=True)
    original = models.ImageField(upload_to=marketing_banner_original_path, max_length=500)
    desktop = models.FileField(blank=True, max_length=500)
    mobile = models.FileField(blank=True, max_length=500)
    mime_type = models.CharField(max_length=50)
    file_size = models.PositiveBigIntegerField()
    original_width = models.PositiveIntegerField()
    original_height = models.PositiveIntegerField()
    desktop_width = models.PositiveIntegerField(default=0)
    desktop_height = models.PositiveIntegerField(default=0)
    mobile_width = models.PositiveIntegerField(default=0)
    mobile_height = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    processing_error = models.TextField(blank=True)
    target_type = models.CharField(
        max_length=16,
        choices=TargetType.choices,
        default=TargetType.NONE,
    )
    target_category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.PROTECT,
        related_name="marketing_banners",
        blank=True,
        null=True,
    )
    target_product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="marketing_banners",
        blank=True,
        null=True,
    )
    external_url = models.URLField(max_length=500, blank=True)
    background_color = models.CharField(max_length=7, default="#E7F7F4")
    text_color = models.CharField(max_length=7, default="#1E3535")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    sort_order = models.PositiveIntegerField(default=100)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="created_marketing_banners",
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ("sort_order", "-starts_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "status", "starts_at", "ends_at"),
                name="promo_banner_active_idx",
            ),
            models.Index(
                fields=("organization", "sort_order", "id"),
                name="promo_banner_order_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="promo_banner_window_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(original_width__gt=0)
                & models.Q(original_height__gt=0)
                & models.Q(file_size__gt=0),
                name="promo_banner_image_values",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        target_type__in=("none", "products", "offers"),
                        target_category__isnull=True,
                        target_product__isnull=True,
                        external_url="",
                    )
                    | models.Q(
                        target_type="category",
                        target_category__isnull=False,
                        target_product__isnull=True,
                        external_url="",
                    )
                    | models.Q(
                        target_type="product",
                        target_category__isnull=True,
                        target_product__isnull=False,
                        external_url="",
                    )
                    | models.Q(
                        target_type="external",
                        target_category__isnull=True,
                        target_product__isnull=True,
                    )
                    & ~models.Q(external_url="")
                ),
                name="promo_banner_target_valid",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        for field_name in (
            "title_ar",
            "title_en",
            "description_ar",
            "description_en",
            "button_label_ar",
            "button_label_en",
            "alt_text_ar",
            "alt_text_en",
        ):
            setattr(self, field_name, getattr(self, field_name).strip())
        self.mime_type = self.mime_type.strip().lower()
        self.external_url = self.external_url.strip()
        self.background_color = self.background_color.strip().upper()
        self.text_color = self.text_color.strip().upper()
        errors: dict[str, str] = {}
        if self.ends_at <= self.starts_at:
            errors["ends_at"] = "The end must be later than the start."
        for field_name in ("background_color", "text_color"):
            if not re.fullmatch(r"#[0-9A-F]{6}", getattr(self, field_name)):
                errors[field_name] = "Use a six-digit hexadecimal color."
        created_by = self.created_by
        target_category = self.target_category
        target_product = self.target_product
        if created_by is not None and created_by.organization_id != self.organization_id:
            errors["created_by"] = "The employee belongs to another organization."
        if target_category is not None and target_category.organization_id != self.organization_id:
            errors["target_category"] = "The category belongs to another organization."
        if target_product is not None and target_product.organization_id != self.organization_id:
            errors["target_product"] = "The product belongs to another organization."
        target_error = "The selected destination does not match the banner target type."
        if self.target_type in {
            self.TargetType.NONE,
            self.TargetType.PRODUCTS,
            self.TargetType.OFFERS,
        }:
            if self.target_category_id or self.target_product_id or self.external_url:
                errors["target_type"] = target_error
        elif self.target_type == self.TargetType.CATEGORY:
            if not self.target_category_id or self.target_product_id or self.external_url:
                errors["target_type"] = target_error
        elif self.target_type == self.TargetType.PRODUCT:
            if self.target_category_id or not self.target_product_id or self.external_url:
                errors["target_type"] = target_error
        elif self.target_type == self.TargetType.EXTERNAL and (
            self.target_category_id or self.target_product_id or not self.external_url
        ):
            errors["target_type"] = target_error
        if errors:
            raise ValidationError(errors)

    @property
    def is_current(self) -> bool:
        now = timezone.now()
        return self.is_active and self.starts_at <= now < self.ends_at

    def __str__(self) -> str:
        return self.title_ar
