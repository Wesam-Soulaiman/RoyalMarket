from typing import Any

from rest_framework import serializers

from apps.inventory.models import InventoryBalance, StockMovement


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
