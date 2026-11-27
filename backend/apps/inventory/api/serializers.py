from typing import Any

from rest_framework import serializers

from apps.inventory.models import (
    InventoryBalance,
    StockCountLine,
    StockCountSession,
    StockMovement,
)


class InventoryBalanceSerializer(serializers.ModelSerializer[InventoryBalance]):
    warehouse_name_ar = serializers.CharField(source="warehouse.name_ar", read_only=True)
    warehouse_name_en = serializers.CharField(source="warehouse.name_en", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    product_id = serializers.UUIDField(source="variant.product_id", read_only=True)
    product_name_ar = serializers.CharField(source="variant.product.name_ar", read_only=True)
    product_name_en = serializers.CharField(source="variant.product.name_en", read_only=True)
    category_id = serializers.UUIDField(source="variant.product.category_id", read_only=True)
    category_name_ar = serializers.CharField(
        source="variant.product.category.name_ar", read_only=True
    )
    category_name_en = serializers.CharField(
        source="variant.product.category.name_en", read_only=True
    )
    variant_name_ar = serializers.CharField(source="variant.name_ar", read_only=True)
    variant_name_en = serializers.CharField(source="variant.name_en", read_only=True)
    sku = serializers.CharField(source="variant.sku", read_only=True)
    barcode = serializers.CharField(source="variant.barcode", read_only=True)
    unit = serializers.CharField(source="variant.unit", read_only=True)
    unit_value = serializers.DecimalField(
        source="variant.unit_value",
        max_digits=12,
        decimal_places=3,
        read_only=True,
    )
    available = serializers.DecimalField(max_digits=18, decimal_places=3, read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)
    is_out_of_stock = serializers.BooleanField(read_only=True)
    days_until_expiry = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = InventoryBalance
        fields = (
            "id",
            "warehouse",
            "warehouse_name_ar",
            "warehouse_name_en",
            "warehouse_code",
            "variant",
            "product_id",
            "product_name_ar",
            "product_name_en",
            "category_id",
            "category_name_ar",
            "category_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "on_hand",
            "reserved",
            "available",
            "low_stock_threshold",
            "nearest_expiry_date",
            "days_until_expiry",
            "is_low_stock",
            "is_out_of_stock",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class InventoryAdjustmentSerializer(serializers.Serializer[Any]):
    new_on_hand = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=0)
    reason = serializers.CharField(max_length=500, trim_whitespace=True)


class InventorySettingsSerializer(serializers.Serializer[Any]):
    low_stock_threshold = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=0,
    )
    nearest_expiry_date = serializers.DateField(allow_null=True)


class StockMovementSerializer(serializers.ModelSerializer[StockMovement]):
    product_name_ar = serializers.CharField(source="variant.product.name_ar", read_only=True)
    product_name_en = serializers.CharField(source="variant.product.name_en", read_only=True)
    variant_name_ar = serializers.CharField(source="variant.name_ar", read_only=True)
    variant_name_en = serializers.CharField(source="variant.name_en", read_only=True)
    sku = serializers.CharField(source="variant.sku", read_only=True)
    warehouse_name_ar = serializers.CharField(source="warehouse.name_ar", read_only=True)
    warehouse_name_en = serializers.CharField(source="warehouse.name_en", read_only=True)
    actor_name = serializers.CharField(
        source="actor.user.full_name",
        read_only=True,
        allow_null=True,
    )
    actor_employee_code = serializers.CharField(
        source="actor.employee_code",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = StockMovement
        fields = (
            "id",
            "balance",
            "warehouse",
            "warehouse_name_ar",
            "warehouse_name_en",
            "variant",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "movement_type",
            "on_hand_before",
            "on_hand_delta",
            "on_hand_after",
            "reserved_before",
            "reserved_delta",
            "reserved_after",
            "unit",
            "unit_value",
            "reason",
            "reference_type",
            "reference_id",
            "actor",
            "actor_name",
            "actor_employee_code",
            "created_at",
        )
        read_only_fields = fields


class InventorySummarySerializer(serializers.Serializer[Any]):
    total = serializers.IntegerField()
    in_stock = serializers.IntegerField()
    low_stock = serializers.IntegerField()
    out_of_stock = serializers.IntegerField()
    expired = serializers.IntegerField()
    expiring_soon = serializers.IntegerField()


class StockCountSessionSerializer(serializers.ModelSerializer[StockCountSession]):
    warehouse_name_ar = serializers.CharField(source="warehouse.name_ar", read_only=True)
    warehouse_name_en = serializers.CharField(source="warehouse.name_en", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    category_name_ar = serializers.CharField(
        source="category.name_ar",
        read_only=True,
        allow_null=True,
    )
    category_name_en = serializers.CharField(
        source="category.name_en",
        read_only=True,
        allow_null=True,
    )
    created_by_name = serializers.CharField(
        source="created_by.user.full_name",
        read_only=True,
        allow_null=True,
    )
    completed_by_name = serializers.CharField(
        source="completed_by.user.full_name",
        read_only=True,
        allow_null=True,
    )
    cancelled_by_name = serializers.CharField(
        source="cancelled_by.user.full_name",
        read_only=True,
        allow_null=True,
    )
    line_count = serializers.IntegerField(read_only=True)
    counted_count = serializers.IntegerField(read_only=True)
    variance_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = StockCountSession
        fields = (
            "id",
            "code",
            "title",
            "warehouse",
            "warehouse_name_ar",
            "warehouse_name_en",
            "warehouse_code",
            "scope",
            "category",
            "category_name_ar",
            "category_name_en",
            "status",
            "snapshot_at",
            "notes",
            "created_by",
            "created_by_name",
            "completed_by",
            "completed_by_name",
            "completed_at",
            "cancelled_by",
            "cancelled_by_name",
            "cancelled_at",
            "cancellation_reason",
            "line_count",
            "counted_count",
            "variance_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class StockCountCreateSerializer(serializers.Serializer[Any]):
    warehouse_id = serializers.UUIDField()
    title = serializers.CharField(max_length=180, trim_whitespace=True)
    scope = serializers.ChoiceField(choices=StockCountSession.Scope.choices)
    category_id = serializers.UUIDField(required=False, allow_null=True)
    variant_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=True,
        default=list,
        max_length=500,
    )
    notes = serializers.CharField(required=False, allow_blank=True)


class StockCountLineSerializer(serializers.ModelSerializer[StockCountLine]):
    difference = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        read_only=True,
        allow_null=True,
    )
    counted_by_name = serializers.CharField(
        source="counted_by.user.full_name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = StockCountLine
        fields = (
            "id",
            "session",
            "balance",
            "variant",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "expected_on_hand",
            "reserved_at_snapshot",
            "counted_quantity",
            "difference",
            "reason",
            "counted_by",
            "counted_by_name",
            "counted_at",
            "sort_order",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class StockCountLineWriteSerializer(serializers.Serializer[Any]):
    line_id = serializers.UUIDField()
    counted_quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=0,
        allow_null=True,
    )
    reason = serializers.CharField(required=False, allow_blank=True, max_length=400)


class StockCountLinesWriteSerializer(serializers.Serializer[Any]):
    lines = StockCountLineWriteSerializer(many=True, allow_empty=False)


class StockCountCompleteSerializer(serializers.Serializer[Any]):
    confirm = serializers.BooleanField(default=True)

    def validate_confirm(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError("Confirmation is required.")
        return value


class StockCountCancelSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=500, trim_whitespace=True)


class StockCountSummarySerializer(serializers.Serializer[Any]):
    draft = serializers.IntegerField()
    completed = serializers.IntegerField()
    cancelled = serializers.IntegerField()


class StockCountWarehouseOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    code = serializers.CharField()
    is_default = serializers.BooleanField()


class StockCountCategoryOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    parent_id = serializers.UUIDField(allow_null=True)
    parent_name_ar = serializers.CharField(allow_null=True)
    parent_name_en = serializers.CharField(allow_null=True)


class StockCountVariantOptionSerializer(serializers.Serializer[Any]):
    balance_id = serializers.UUIDField()
    variant_id = serializers.UUIDField()
    product_name_ar = serializers.CharField()
    product_name_en = serializers.CharField()
    variant_name_ar = serializers.CharField()
    variant_name_en = serializers.CharField()
    sku = serializers.CharField()
    barcode = serializers.CharField()
    on_hand = serializers.DecimalField(max_digits=18, decimal_places=3)
