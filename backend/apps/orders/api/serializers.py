from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.accounts.models import CustomerProfile
from apps.orders.models import (
    CustomerAddress,
    DeliveryZone,
    Invoice,
    InvoiceLine,
    Order,
    OrderLine,
    OrderReturn,
    OrderReturnLine,
    OrderStatusEvent,
    Refund,
    SalesExchangeRate,
)
from apps.promotions.models import OrderDiscount, OrderLineDiscount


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
    reviewed_by_code = serializers.CharField(
        source="reviewed_by.employee_code",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = OrderLine
        fields = (
            "id",
            "variant_id",
            "requested_quantity",
            "reserved_quantity",
            "fulfilled_quantity",
            "original_unit_price",
            "original_currency",
            "exchange_rate_usd_to_syp",
            "unit_price_syp",
            "line_total_syp",
            "final_line_total_syp",
            "adjustment_reason",
            "is_removed",
            "reviewed_by_code",
            "reviewed_at",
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


class InvoiceLineSerializer(serializers.ModelSerializer[InvoiceLine]):
    variant_id = serializers.UUIDField(read_only=True)
    returned_quantity = serializers.SerializerMethodField()
    remaining_returnable_quantity = serializers.SerializerMethodField()
    refunded_amount_syp = serializers.SerializerMethodField()

    def get_returned_quantity(self, line: InvoiceLine) -> Decimal:
        return sum(
            (return_line.quantity for return_line in line.return_lines.all()),
            Decimal("0.000"),
        )

    def get_remaining_returnable_quantity(self, line: InvoiceLine) -> Decimal:
        return line.quantity - self.get_returned_quantity(line)

    def get_refunded_amount_syp(self, line: InvoiceLine) -> Decimal:
        return sum(
            (return_line.refund_amount_syp for return_line in line.return_lines.all()),
            Decimal("0.00"),
        )

    class Meta:
        model = InvoiceLine
        fields = (
            "id",
            "variant_id",
            "quantity",
            "original_unit_price",
            "original_currency",
            "exchange_rate_usd_to_syp",
            "unit_price_syp",
            "discount_syp",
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
            "returned_quantity",
            "remaining_returnable_quantity",
            "refunded_amount_syp",
        )


class RefundSerializer(serializers.ModelSerializer[Refund]):
    processed_by_code = serializers.CharField(source="processed_by.employee_code", read_only=True)

    class Meta:
        model = Refund
        fields = (
            "id",
            "amount_syp",
            "method",
            "status",
            "notes",
            "processed_by_code",
            "processed_at",
        )


class OrderReturnLineSerializer(serializers.ModelSerializer[OrderReturnLine]):
    invoice_line_id = serializers.UUIDField(read_only=True)
    variant_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = OrderReturnLine
        fields = (
            "id",
            "invoice_line_id",
            "variant_id",
            "quantity",
            "condition",
            "unit_refund_syp",
            "refund_amount_syp",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "sort_order",
        )


class OrderReturnSerializer(serializers.ModelSerializer[OrderReturn]):
    processed_by_code = serializers.CharField(source="processed_by.employee_code", read_only=True)
    lines = OrderReturnLineSerializer(many=True, read_only=True)
    refund = RefundSerializer(read_only=True)

    class Meta:
        model = OrderReturn
        fields = (
            "id",
            "return_number",
            "reason",
            "notes",
            "refund_delivery_fee",
            "product_refund_syp",
            "delivery_refund_syp",
            "total_refund_syp",
            "processed_by_code",
            "processed_at",
            "lines",
            "refund",
        )


class InvoiceSerializer(serializers.ModelSerializer[Invoice]):
    issued_by_code = serializers.CharField(source="issued_by.employee_code", read_only=True)
    lines = InvoiceLineSerializer(many=True, read_only=True)
    refunded_total_syp = serializers.SerializerMethodField()
    refundable_total_syp = serializers.SerializerMethodField()

    def get_refunded_total_syp(self, invoice: Invoice) -> Decimal:
        return sum(
            (refund.amount_syp for refund in invoice.refunds.all()),
            Decimal("0.00"),
        )

    def get_refundable_total_syp(self, invoice: Invoice) -> Decimal:
        return max(invoice.total_syp - self.get_refunded_total_syp(invoice), Decimal("0.00"))

    class Meta:
        model = Invoice
        fields = (
            "id",
            "invoice_number",
            "status",
            "payment_method",
            "exchange_rate_usd_to_syp",
            "subtotal_syp",
            "discount_syp",
            "delivery_fee_syp",
            "total_syp",
            "customer_name",
            "customer_phone",
            "delivery_zone_name_ar",
            "delivery_zone_name_en",
            "address_latitude",
            "address_longitude",
            "address_description",
            "address_floor_or_landmark",
            "issued_by_code",
            "issued_at",
            "refunded_total_syp",
            "refundable_total_syp",
            "lines",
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


class OrderLineDiscountSerializer(serializers.ModelSerializer[OrderLineDiscount]):
    order_line_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = OrderLineDiscount
        fields = ("id", "order_line_id", "amount_syp", "final_amount_syp")


class OrderDiscountSerializer(serializers.ModelSerializer[OrderDiscount]):
    line_allocations = OrderLineDiscountSerializer(many=True, read_only=True)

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
            "line_allocations",
        )


class OrderSerializer(serializers.ModelSerializer[Order]):
    branch_id = serializers.UUIDField(read_only=True)
    warehouse_id = serializers.UUIDField(read_only=True)
    customer_id = serializers.UUIDField(read_only=True)
    delivery_zone_id = serializers.UUIDField(read_only=True)
    lines = OrderLineSerializer(many=True, read_only=True)
    status_events = OrderStatusEventSerializer(many=True, read_only=True)
    invoice = InvoiceSerializer(read_only=True, allow_null=True)
    returns = OrderReturnSerializer(many=True, read_only=True)
    discounts = OrderDiscountSerializer(many=True, read_only=True)
    prepared_subtotal_syp = serializers.SerializerMethodField()
    prepared_discount_syp = serializers.SerializerMethodField()
    prepared_delivery_fee_syp = serializers.SerializerMethodField()
    prepared_total_syp = serializers.SerializerMethodField()
    reviewed_line_count = serializers.SerializerMethodField()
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
    picking_by_code = serializers.CharField(
        source="picking_by.employee_code",
        read_only=True,
        allow_null=True,
    )
    ready_by_code = serializers.CharField(
        source="ready_by.employee_code",
        read_only=True,
        allow_null=True,
    )

    def _prepared_amounts(self, order: Order) -> tuple[Decimal, Decimal, Decimal, Decimal]:
        lines = list(order.lines.all())
        subtotal = sum(
            (
                line.final_line_total_syp
                if line.final_line_total_syp is not None
                else line.line_total_syp
                for line in lines
            ),
            Decimal("0.00"),
        )
        discount = min(order.discount_syp, subtotal)
        delivery = order.delivery_zone_fee_syp
        if (
            order.delivery_zone_free_threshold_syp is not None
            and subtotal >= order.delivery_zone_free_threshold_syp
        ):
            delivery = Decimal("0.00")
        return subtotal, discount, delivery, subtotal - discount + delivery

    def get_prepared_subtotal_syp(self, order: Order) -> Decimal:
        return self._prepared_amounts(order)[0]

    def get_prepared_discount_syp(self, order: Order) -> Decimal:
        return self._prepared_amounts(order)[1]

    def get_prepared_delivery_fee_syp(self, order: Order) -> Decimal:
        return self._prepared_amounts(order)[2]

    def get_prepared_total_syp(self, order: Order) -> Decimal:
        return self._prepared_amounts(order)[3]

    def get_reviewed_line_count(self, order: Order) -> int:
        return sum(line.fulfilled_quantity is not None for line in order.lines.all())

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
            "delivery_zone_fee_syp",
            "delivery_zone_free_threshold_syp",
            "final_subtotal_syp",
            "final_discount_syp",
            "final_delivery_fee_syp",
            "final_total_syp",
            "prepared_subtotal_syp",
            "prepared_discount_syp",
            "prepared_delivery_fee_syp",
            "prepared_total_syp",
            "reviewed_line_count",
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
            "picking_by_code",
            "picking_at",
            "ready_by_code",
            "ready_at",
            "rejected_by_code",
            "rejected_at",
            "rejection_reason",
            "cancelled_by_code",
            "cancelled_at",
            "cancellation_reason",
            "lines",
            "status_events",
            "invoice",
            "returns",
            "discounts",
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


class OrderLineReviewItemSerializer(serializers.Serializer[Any]):
    line_id = serializers.UUIDField()
    fulfilled_quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.000"),
    )
    reason = serializers.CharField(
        max_length=500,
        trim_whitespace=True,
        allow_blank=True,
        required=False,
        default="",
    )


class OrderLinesReviewSerializer(serializers.Serializer[Any]):
    lines = OrderLineReviewItemSerializer(many=True, allow_empty=False)


class OrderReadySerializer(serializers.Serializer[Any]):
    confirm = serializers.BooleanField()

    def validate_confirm(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError("Confirmation is required.")
        return value


class OrderReturnLineWriteSerializer(serializers.Serializer[Any]):
    invoice_line_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    condition = serializers.ChoiceField(choices=OrderReturnLine.Condition.values)


class OrderReturnCreateSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=500, trim_whitespace=True)
    notes = serializers.CharField(
        max_length=2000,
        trim_whitespace=True,
        allow_blank=True,
        required=False,
        default="",
    )
    refund_delivery_fee = serializers.BooleanField(required=False, default=False)
    lines = OrderReturnLineWriteSerializer(many=True, allow_empty=False)


class OrderSummarySerializer(serializers.Serializer[Any]):
    new = serializers.IntegerField(min_value=0)
    accepted = serializers.IntegerField(min_value=0)
    active = serializers.IntegerField(min_value=0)
    terminal = serializers.IntegerField(min_value=0)
    today_orders = serializers.IntegerField(min_value=0)
    today_total_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    reserved_lines = serializers.IntegerField(min_value=0)
