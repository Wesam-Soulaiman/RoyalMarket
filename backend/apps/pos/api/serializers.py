from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.pos.models import (
    POSCashMovement,
    POSRegister,
    POSReturn,
    POSReturnLine,
    POSSale,
    POSSaleLine,
    POSShift,
)


class POSRegisterSerializer(serializers.ModelSerializer[POSRegister]):
    branch_name_ar = serializers.CharField(source="branch.name_ar", read_only=True)
    branch_name_en = serializers.CharField(source="branch.name_en", read_only=True)
    warehouse_name_ar = serializers.CharField(source="warehouse.name_ar", read_only=True)
    warehouse_name_en = serializers.CharField(source="warehouse.name_en", read_only=True)

    class Meta:
        model = POSRegister
        fields = (
            "id",
            "code",
            "name_ar",
            "name_en",
            "branch",
            "branch_name_ar",
            "branch_name_en",
            "warehouse",
            "warehouse_name_ar",
            "warehouse_name_en",
            "is_active",
        )
        read_only_fields = fields


class POSRegisterWriteSerializer(serializers.Serializer[Any]):
    code = serializers.CharField(max_length=50, trim_whitespace=True)
    name_ar = serializers.CharField(max_length=150, trim_whitespace=True)
    name_en = serializers.CharField(max_length=150, trim_whitespace=True)
    branch_id = serializers.UUIDField()
    warehouse_id = serializers.UUIDField()
    is_active = serializers.BooleanField(default=True)


class POSRegisterOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    branch_id = serializers.UUIDField(required=False)


class POSRegisterOptionsSerializer(serializers.Serializer[Any]):
    branches = POSRegisterOptionSerializer(many=True)
    warehouses = POSRegisterOptionSerializer(many=True)


class POSShiftSerializer(serializers.ModelSerializer[POSShift]):
    register_code = serializers.CharField(source="register.code", read_only=True)
    register_name_ar = serializers.CharField(source="register.name_ar", read_only=True)
    register_name_en = serializers.CharField(source="register.name_en", read_only=True)
    cashier_code = serializers.CharField(source="cashier.employee_code", read_only=True)
    cashier_name = serializers.CharField(source="cashier.user.full_name", read_only=True)
    expected_cash_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = POSShift
        fields = (
            "id",
            "register",
            "register_code",
            "register_name_ar",
            "register_name_en",
            "cashier",
            "cashier_code",
            "cashier_name",
            "status",
            "opening_cash_syp",
            "cash_sales_syp",
            "cash_refunds_syp",
            "cash_in_syp",
            "cash_out_syp",
            "expected_cash_syp",
            "actual_cash_syp",
            "difference_syp",
            "closing_note",
            "opened_at",
            "closed_at",
        )
        read_only_fields = fields


class POSAdminListQuerySerializer(serializers.Serializer[Any]):
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100)
    search = serializers.CharField(required=False, allow_blank=True, max_length=150)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        date_from = attrs.get("date_from")
        date_to = attrs.get("date_to")
        if date_from is not None and date_to is not None:
            if date_from > date_to:
                raise serializers.ValidationError(
                    {"date_to": "date_to must be on or after date_from."}
                )
            if (date_to - date_from).days > 366:
                raise serializers.ValidationError(
                    {"date_to": "The reporting period cannot exceed 367 days."}
                )
        return attrs


class POSShiftListQuerySerializer(POSAdminListQuerySerializer):
    status = serializers.ChoiceField(
        choices=(POSShift.Status.OPEN, POSShift.Status.CLOSED),
        required=False,
    )
    register_id = serializers.UUIDField(required=False)


class POSSaleListQuerySerializer(POSAdminListQuerySerializer):
    status = serializers.ChoiceField(choices=POSSale.Status.choices, required=False)
    register_id = serializers.UUIDField(required=False)


class POSReportQuerySerializer(serializers.Serializer[Any]):
    period = serializers.ChoiceField(
        choices=("today", "week", "month", "custom"),
        default="month",
    )
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        period = attrs["period"]
        date_from = attrs.get("date_from")
        date_to = attrs.get("date_to")
        if period == "custom" and (date_from is None or date_to is None):
            raise serializers.ValidationError(
                {"date_from": "Both date_from and date_to are required for a custom period."}
            )
        if date_from is not None and date_to is not None:
            if date_from > date_to:
                raise serializers.ValidationError(
                    {"date_to": "date_to must be on or after date_from."}
                )
            if (date_to - date_from).days > 366:
                raise serializers.ValidationError(
                    {"date_to": "The reporting period cannot exceed 367 days."}
                )
        return attrs


class POSReportExportQuerySerializer(POSReportQuerySerializer):
    file_format = serializers.ChoiceField(choices=("xlsx", "pdf"))
    language = serializers.ChoiceField(choices=("ar", "en"), default="ar")


class POSReportPeriodSerializer(serializers.Serializer[Any]):
    preset = serializers.CharField()
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    timezone = serializers.CharField()


class POSReportTotalsSerializer(serializers.Serializer[Any]):
    register_count = serializers.IntegerField()
    active_register_count = serializers.IntegerField()
    open_shift_count = serializers.IntegerField()
    closed_shift_count = serializers.IntegerField()
    sale_count = serializers.IntegerField()
    gross_sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    discounts_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    refunds_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    net_sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    average_sale_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    cash_difference_syp = serializers.DecimalField(max_digits=24, decimal_places=2)


class POSRegisterReportSerializer(serializers.Serializer[Any]):
    register_id = serializers.UUIDField()
    code = serializers.CharField()
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    sale_count = serializers.IntegerField()
    gross_sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    refunds_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    net_sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)


class POSReportSerializer(serializers.Serializer[Any]):
    period = POSReportPeriodSerializer()
    totals = POSReportTotalsSerializer()
    by_register = POSRegisterReportSerializer(many=True)
    generated_at = serializers.DateTimeField()


class POSShiftOpenSerializer(serializers.Serializer[Any]):
    register_id = serializers.UUIDField()
    opening_cash_syp = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)


class POSShiftCloseSerializer(serializers.Serializer[Any]):
    actual_cash_syp = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)
    closing_note = serializers.CharField(required=False, allow_blank=True, max_length=500)


class POSCashMovementWriteSerializer(serializers.Serializer[Any]):
    movement_type = serializers.ChoiceField(
        choices=(POSCashMovement.Type.CASH_IN, POSCashMovement.Type.CASH_OUT)
    )
    amount_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    reason = serializers.CharField(max_length=500, trim_whitespace=True)


class POSCashMovementSerializer(serializers.ModelSerializer[POSCashMovement]):
    performed_by_code = serializers.CharField(
        source="performed_by.employee_code",
        read_only=True,
    )

    class Meta:
        model = POSCashMovement
        fields = (
            "id",
            "shift",
            "movement_type",
            "amount_syp",
            "reason",
            "sale",
            "pos_return",
            "performed_by_code",
            "created_at",
        )
        read_only_fields = fields


class POSSaleLineInputSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )


class POSSaleQuoteWriteSerializer(serializers.Serializer[Any]):
    shift_id = serializers.UUIDField()
    lines = POSSaleLineInputSerializer(many=True, allow_empty=False)


class POSSaleCreateSerializer(POSSaleQuoteWriteSerializer):
    idempotency_key = serializers.UUIDField()
    amount_tendered_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )


class POSSaleLineSerializer(serializers.ModelSerializer[POSSaleLine]):
    remaining_returnable_quantity = serializers.SerializerMethodField()

    def get_remaining_returnable_quantity(self, line: POSSaleLine) -> Decimal:
        return line.quantity - line.returned_quantity

    class Meta:
        model = POSSaleLine
        fields = (
            "id",
            "variant",
            "quantity",
            "returned_quantity",
            "remaining_returnable_quantity",
            "refunded_syp",
            "original_unit_price",
            "original_currency",
            "exchange_rate_usd_to_syp",
            "unit_price_syp",
            "gross_syp",
            "discount_syp",
            "line_total_syp",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "sale_type",
            "sort_order",
        )
        read_only_fields = fields


class POSReturnLineSerializer(serializers.ModelSerializer[POSReturnLine]):
    class Meta:
        model = POSReturnLine
        fields = (
            "id",
            "sale_line",
            "variant",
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
        read_only_fields = fields


class POSReturnSerializer(serializers.ModelSerializer[POSReturn]):
    lines = POSReturnLineSerializer(many=True, read_only=True)
    processed_by_code = serializers.CharField(
        source="processed_by.employee_code",
        read_only=True,
    )
    processed_by_name = serializers.CharField(
        source="processed_by.user.full_name",
        read_only=True,
    )

    class Meta:
        model = POSReturn
        fields = (
            "id",
            "return_number",
            "sale",
            "shift",
            "reason",
            "total_refund_syp",
            "processed_by",
            "processed_by_code",
            "processed_by_name",
            "processed_at",
            "lines",
        )
        read_only_fields = fields


class POSSaleSerializer(serializers.ModelSerializer[POSSale]):
    lines = POSSaleLineSerializer(many=True, read_only=True)
    returns = POSReturnSerializer(many=True, read_only=True)
    register_code = serializers.CharField(source="register.code", read_only=True)
    cashier_code = serializers.CharField(source="cashier.employee_code", read_only=True)
    cashier_name = serializers.CharField(source="cashier.user.full_name", read_only=True)

    class Meta:
        model = POSSale
        fields = (
            "id",
            "sale_number",
            "shift",
            "register",
            "register_code",
            "warehouse",
            "cashier",
            "cashier_code",
            "cashier_name",
            "status",
            "exchange_rate_usd_to_syp",
            "subtotal_syp",
            "discount_syp",
            "total_syp",
            "amount_tendered_syp",
            "change_syp",
            "refunded_syp",
            "discount_snapshot",
            "completed_at",
            "lines",
            "returns",
        )
        read_only_fields = fields


class POSProductSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    product_name_ar = serializers.CharField()
    product_name_en = serializers.CharField()
    variant_name_ar = serializers.CharField()
    variant_name_en = serializers.CharField()
    sku = serializers.CharField()
    barcode = serializers.CharField()
    unit = serializers.CharField()
    unit_value = serializers.DecimalField(max_digits=12, decimal_places=3)
    sale_type = serializers.CharField()
    unit_price_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    available_quantity = serializers.DecimalField(max_digits=18, decimal_places=3)


class POSQuoteLineSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=18, decimal_places=3)
    unit_price_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    gross_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    net_syp = serializers.DecimalField(max_digits=18, decimal_places=2)


class POSQuoteSerializer(serializers.Serializer[Any]):
    subtotal_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    discount_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    total_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
    lines = POSQuoteLineSerializer(many=True)


class POSReturnLineWriteSerializer(serializers.Serializer[Any]):
    sale_line_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    condition = serializers.ChoiceField(choices=POSReturnLine.Condition.choices)


class POSReturnCreateSerializer(serializers.Serializer[Any]):
    shift_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=500, trim_whitespace=True)
    lines = POSReturnLineWriteSerializer(many=True, allow_empty=False)
