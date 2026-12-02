from decimal import Decimal
from typing import Any

from rest_framework import serializers


class StorefrontQuoteLineInputSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )


class StorefrontQuoteRequestSerializer(serializers.Serializer[Any]):
    coupon_code = serializers.CharField(
        max_length=40,
        allow_blank=True,
        trim_whitespace=True,
        required=False,
        default="",
    )
    lines = StorefrontQuoteLineInputSerializer(many=True, allow_empty=False)


class StorefrontQuoteLineSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=3)
    unit_price_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    gross_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_syp = serializers.DecimalField(max_digits=18, decimal_places=2)


class StorefrontQuoteApplicationSerializer(serializers.Serializer[Any]):
    source_type = serializers.CharField(source="source")
    source_id = serializers.UUIDField(allow_null=True)
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    code = serializers.CharField()
    discount_type = serializers.CharField()
    amount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)


class StorefrontCheckoutQuoteSerializer(serializers.Serializer[Any]):
    subtotal_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_products_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    delivery_fee_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    minimum_order_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        allow_null=True,
    )
    minimum_remaining_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    coupon_code = serializers.CharField()
    lines = StorefrontQuoteLineSerializer(many=True)
    applications = StorefrontQuoteApplicationSerializer(many=True)
