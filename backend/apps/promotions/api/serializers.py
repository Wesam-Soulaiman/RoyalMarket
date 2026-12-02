from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.promotions.models import (
    Coupon,
    CouponDiscountType,
    DiscountScope,
    DiscountType,
    Promotion,
)


class PromotionSerializer(serializers.ModelSerializer[Promotion]):
    target_ids = serializers.SerializerMethodField()
    usage_count = serializers.IntegerField(read_only=True, default=0)
    is_current = serializers.BooleanField(read_only=True)

    def get_target_ids(self, promotion: Promotion) -> list[str]:
        values: list[str] = []
        for target in promotion.targets.all():
            target_id = target.category_id or target.product_id or target.variant_id
            if target_id is not None:
                values.append(str(target_id))
        return values

    class Meta:
        model = Promotion
        fields = (
            "id",
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "discount_type",
            "scope",
            "value",
            "buy_quantity",
            "get_quantity",
            "minimum_order_syp",
            "maximum_discount_syp",
            "starts_at",
            "ends_at",
            "priority",
            "is_combinable_with_coupon",
            "is_active",
            "is_current",
            "target_ids",
            "usage_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class CouponSerializer(serializers.ModelSerializer[Coupon]):
    target_ids = serializers.SerializerMethodField()
    redemption_count = serializers.IntegerField(read_only=True, default=0)
    is_current = serializers.BooleanField(read_only=True)

    def get_target_ids(self, coupon: Coupon) -> list[str]:
        values: list[str] = []
        for target in coupon.targets.all():
            target_id = target.category_id or target.product_id or target.variant_id
            if target_id is not None:
                values.append(str(target_id))
        return values

    class Meta:
        model = Coupon
        fields = (
            "id",
            "code",
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "discount_type",
            "scope",
            "value",
            "minimum_order_syp",
            "maximum_discount_syp",
            "usage_limit_total",
            "usage_limit_per_customer",
            "starts_at",
            "ends_at",
            "is_combinable_with_promotions",
            "is_active",
            "is_current",
            "target_ids",
            "redemption_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PromotionWriteSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(max_length=180, trim_whitespace=True)
    name_en = serializers.CharField(max_length=180, trim_whitespace=True)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    discount_type = serializers.ChoiceField(choices=DiscountType.choices)
    scope = serializers.ChoiceField(choices=DiscountScope.choices)
    value = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0"))
    buy_quantity = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    get_quantity = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    minimum_order_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )
    maximum_discount_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        allow_null=True,
    )
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    priority = serializers.IntegerField(required=False, min_value=0, default=100)
    is_combinable_with_coupon = serializers.BooleanField(required=False, default=False)
    is_active = serializers.BooleanField(required=False, default=True)
    target_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )


class CouponWriteSerializer(serializers.Serializer[Any]):
    code = serializers.CharField(max_length=40, trim_whitespace=True)
    name_ar = serializers.CharField(max_length=180, trim_whitespace=True)
    name_en = serializers.CharField(max_length=180, trim_whitespace=True)
    description_ar = serializers.CharField(required=False, allow_blank=True)
    description_en = serializers.CharField(required=False, allow_blank=True)
    discount_type = serializers.ChoiceField(choices=CouponDiscountType.choices)
    scope = serializers.ChoiceField(choices=DiscountScope.choices)
    value = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    minimum_order_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )
    maximum_discount_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        allow_null=True,
    )
    usage_limit_total = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    usage_limit_per_customer = serializers.IntegerField(required=False, min_value=1, default=1)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    is_combinable_with_promotions = serializers.BooleanField(required=False, default=False)
    is_active = serializers.BooleanField(required=False, default=True)
    target_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )


class PromotionSummarySerializer(serializers.Serializer[Any]):
    active_promotions = serializers.IntegerField()
    active_coupons = serializers.IntegerField()
    promotion_uses = serializers.IntegerField()
    coupon_uses = serializers.IntegerField()
    total_discount_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
