from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.orders.models import DeliveryZone, Invoice, Order, OrderLine, OrderStatusEvent
from apps.promotions.models import OrderDiscount


class StorefrontDeliveryZoneSerializer(serializers.ModelSerializer[DeliveryZone]):
    class Meta:
        model = DeliveryZone
        fields = (
            "id",
            "name_ar",
            "name_en",
            "delivery_fee_syp",
            "minimum_order_syp",
            "free_delivery_threshold_syp",
        )
        read_only_fields = fields


class StorefrontCheckoutLineSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )


class StorefrontCheckoutSerializer(serializers.Serializer[Any]):
    idempotency_key = serializers.UUIDField()
    notes = serializers.CharField(
        max_length=1000,
        allow_blank=True,
        trim_whitespace=True,
        required=False,
        default="",
    )
    coupon_code = serializers.CharField(
        max_length=40,
        allow_blank=True,
        trim_whitespace=True,
        required=False,
        default="",
    )
    lines = StorefrontCheckoutLineSerializer(many=True, allow_empty=False)


class StorefrontOrderLineSerializer(serializers.ModelSerializer[OrderLine]):
    class Meta:
        model = OrderLine
        fields = (
            "id",
            "variant_id",
            "requested_quantity",
            "fulfilled_quantity",
            "unit_price_syp",
            "line_total_syp",
            "final_line_total_syp",
            "adjustment_reason",
            "is_removed",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "unit",
            "unit_value",
            "sale_type",
            "sort_order",
        )
        read_only_fields = fields


class StorefrontOrderStatusEventSerializer(serializers.ModelSerializer[OrderStatusEvent]):
    class Meta:
        model = OrderStatusEvent
        fields = ("id", "from_status", "to_status", "reason", "created_at")
        read_only_fields = fields


class StorefrontInvoiceSummarySerializer(serializers.ModelSerializer[Invoice]):
    class Meta:
        model = Invoice
        fields = ("id", "invoice_number", "status", "total_syp", "issued_at")
        read_only_fields = fields


class StorefrontOrderDiscountSerializer(serializers.ModelSerializer[OrderDiscount]):
    class Meta:
        model = OrderDiscount
        fields = (
            "id",
            "source",
            "source_name_ar",
            "source_name_en",
            "code",
            "discount_type",
            "amount_syp",
            "final_amount_syp",
        )
        read_only_fields = fields


class StorefrontOrderSerializer(serializers.ModelSerializer[Order]):
    lines = StorefrontOrderLineSerializer(many=True, read_only=True)
    status_events = StorefrontOrderStatusEventSerializer(many=True, read_only=True)
    invoice = StorefrontInvoiceSummarySerializer(read_only=True, allow_null=True)
    discounts = StorefrontOrderDiscountSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "status",
            "payment_method",
            "subtotal_syp",
            "discount_syp",
            "delivery_fee_syp",
            "total_syp",
            "final_subtotal_syp",
            "final_discount_syp",
            "final_delivery_fee_syp",
            "final_total_syp",
            "notes",
            "customer_name",
            "customer_phone",
            "delivery_zone_name_ar",
            "delivery_zone_name_en",
            "address_latitude",
            "address_longitude",
            "address_description",
            "address_floor_or_landmark",
            "rejection_reason",
            "cancellation_reason",
            "lines",
            "status_events",
            "invoice",
            "discounts",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields
