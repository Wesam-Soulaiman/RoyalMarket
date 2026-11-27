from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.accounts.models import CustomerProfile
from apps.orders.models import (
    CustomerAddress,
    DeliveryZone,
    Order,
    OrderLine,
    OrderStatusEvent,
    SalesExchangeRate,
)


class DeliveryZoneSerializer(serializers.ModelSerializer[DeliveryZone]):
    class Meta:
        model = DeliveryZone
        fields = (
            "id",
            "name_ar",
            "name_en",
            "delivery_fee_syp",
            "minimum_order_syp",
            "free_delivery_threshold_syp",
            "sort_order",
            "is_active",
            "created_at",
            "updated_at",
        )


class DeliveryZoneWriteSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    delivery_fee_syp = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)
    minimum_order_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=0,
        allow_null=True,
        required=False,
    )
    free_delivery_threshold_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=0,
        allow_null=True,
        required=False,
    )
    sort_order = serializers.IntegerField(min_value=0, required=False, default=0)
    is_active = serializers.BooleanField(required=False, default=True)


class SalesExchangeRateSerializer(serializers.ModelSerializer[SalesExchangeRate]):
    created_by_code = serializers.CharField(
        source="created_by.employee_code",
        allow_null=True,
        read_only=True,
    )

    class Meta:
        model = SalesExchangeRate
        fields = (
            "id",
            "usd_to_syp",
            "effective_at",
            "is_active",
            "created_by_code",
            "created_at",
        )


class SalesExchangeRateWriteSerializer(serializers.Serializer[Any]):
    usd_to_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )


class CustomerAddressSerializer(serializers.ModelSerializer[CustomerAddress]):
    delivery_zone_id = serializers.UUIDField(read_only=True)
    delivery_zone_name_ar = serializers.CharField(source="delivery_zone.name_ar", read_only=True)
    delivery_zone_name_en = serializers.CharField(source="delivery_zone.name_en", read_only=True)

    class Meta:
        model = CustomerAddress
        fields = (
            "id",
            "delivery_zone_id",
            "delivery_zone_name_ar",
            "delivery_zone_name_en",
            "latitude",
            "longitude",
            "description",
            "floor_or_landmark",
            "is_active",
            "created_at",
            "updated_at",
        )


class CustomerAddressWriteSerializer(serializers.Serializer[Any]):
    delivery_zone_id = serializers.UUIDField()
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6)
    description = serializers.CharField(max_length=500)
    floor_or_landmark = serializers.CharField(
        max_length=250,
        allow_blank=True,
        required=False,
        default="",
    )


class CustomerSerializer(serializers.ModelSerializer[CustomerProfile]):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    phone_number = serializers.CharField(source="user.phone_number", read_only=True)
    preferred_language = serializers.CharField(source="user.preferred_language", read_only=True)
    marketing_notifications_enabled = serializers.BooleanField(
        source="user.marketing_notifications_enabled",
        read_only=True,
    )
    is_phone_verified = serializers.BooleanField(source="user.is_phone_verified", read_only=True)
    date_joined = serializers.DateTimeField(source="user.date_joined", read_only=True)
    last_login = serializers.DateTimeField(
        source="user.last_login",
        read_only=True,
        allow_null=True,
    )
    address = CustomerAddressSerializer(read_only=True, allow_null=True)
    order_count = serializers.IntegerField(read_only=True)
    total_spent_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        read_only=True,
    )
    last_order_at = serializers.DateTimeField(read_only=True, allow_null=True)

    class Meta:
        model = CustomerProfile
        fields = (
            "id",
            "full_name",
            "phone_number",
            "preferred_language",
            "marketing_notifications_enabled",
            "is_phone_verified",
            "is_active",
            "date_joined",
            "last_login",
            "address",
            "order_count",
            "total_spent_syp",
            "last_order_at",
            "created_at",
        )


class OrderLineSerializer(serializers.ModelSerializer[OrderLine]):
    variant_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = OrderLine
        fields = (
            "id",
            "variant_id",
            "requested_quantity",
            "reserved_quantity",
            "original_unit_price",
            "original_currency",
            "exchange_rate_usd_to_syp",
            "unit_price_syp",
            "line_total_syp",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "category_name_ar",
            "category_name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "sale_type",
            "sort_order",
        )


class OrderStatusEventSerializer(serializers.ModelSerializer[OrderStatusEvent]):
    actor_code = serializers.CharField(
        source="actor.employee_code",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = OrderStatusEvent
        fields = (
            "id",
            "from_status",
            "to_status",
            "reason",
            "actor_code",
            "created_at",
        )


class OrderSerializer(serializers.ModelSerializer[Order]):
    branch_id = serializers.UUIDField(read_only=True)
    warehouse_id = serializers.UUIDField(read_only=True)
    customer_id = serializers.UUIDField(read_only=True)
    delivery_zone_id = serializers.UUIDField(read_only=True)
    lines = OrderLineSerializer(many=True, read_only=True)
    status_events = OrderStatusEventSerializer(many=True, read_only=True)
    accepted_by_code = serializers.CharField(
        source="accepted_by.employee_code",
        read_only=True,
        allow_null=True,
    )
    rejected_by_code = serializers.CharField(
        source="rejected_by.employee_code",
        read_only=True,
        allow_null=True,
    )
    cancelled_by_code = serializers.CharField(
        source="cancelled_by.employee_code",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "status",
            "branch_id",
            "warehouse_id",
            "customer_id",
            "delivery_zone_id",
            "payment_method",
            "exchange_rate_usd_to_syp",
            "subtotal_syp",
            "discount_syp",
            "delivery_fee_syp",
            "total_syp",
            "notes",
            "customer_name",
            "customer_phone",
            "delivery_zone_name_ar",
            "delivery_zone_name_en",
            "address_latitude",
            "address_longitude",
            "address_description",
            "address_floor_or_landmark",
            "accepted_by_code",
            "accepted_at",
            "rejected_by_code",
            "rejected_at",
            "rejection_reason",
            "cancelled_by_code",
            "cancelled_at",
            "cancellation_reason",
            "lines",
            "status_events",
            "created_at",
            "updated_at",
        )


class OrderCreateLineSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )


class OrderCreateSerializer(serializers.Serializer[Any]):
    branch_id = serializers.UUIDField()
    warehouse_id = serializers.UUIDField()
    customer_id = serializers.UUIDField()
    idempotency_key = serializers.UUIDField()
    notes = serializers.CharField(allow_blank=True, required=False, default="")
    discount_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=0,
        required=False,
        default=Decimal("0"),
    )
    lines = OrderCreateLineSerializer(many=True, allow_empty=False)


class OrderReasonSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=500, trim_whitespace=True)


class OrderSummarySerializer(serializers.Serializer[Any]):
    new = serializers.IntegerField(min_value=0)
    accepted = serializers.IntegerField(min_value=0)
    active = serializers.IntegerField(min_value=0)
    terminal = serializers.IntegerField(min_value=0)
    today_orders = serializers.IntegerField(min_value=0)
    today_total_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    reserved_lines = serializers.IntegerField(min_value=0)
