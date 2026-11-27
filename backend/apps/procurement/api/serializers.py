from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.procurement.models import PurchaseInvoice, PurchaseInvoiceLine, Supplier


class SupplierSerializer(serializers.ModelSerializer[Supplier]):
    outstanding_usd = serializers.DecimalField(max_digits=18, decimal_places=4, read_only=True)

    class Meta:
        model = Supplier
        fields = (
            "id",
            "name_ar",
            "name_en",
            "contact_name",
            "phone_number",
            "whatsapp_number",
            "email",
            "address_ar",
            "address_en",
            "notes",
            "opening_balance_usd",
            "outstanding_usd",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class SupplierWriteSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField(max_length=180)
    name_en = serializers.CharField(max_length=180)
    contact_name = serializers.CharField(required=False, allow_blank=True, max_length=180)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=32)
    whatsapp_number = serializers.CharField(required=False, allow_blank=True, max_length=32)
    email = serializers.EmailField(required=False, allow_blank=True)
    address_ar = serializers.CharField(required=False, allow_blank=True)
    address_en = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    opening_balance_usd = serializers.DecimalField(
        required=False,
        max_digits=18,
        decimal_places=4,
        min_value=0,
        default=Decimal("0"),
    )


class SupplierUpdateSerializer(SupplierWriteSerializer):
    pass


class SupplierStatusSerializer(serializers.Serializer[Any]):
    is_active = serializers.BooleanField()


class SupplierSummarySerializer(serializers.ModelSerializer[Supplier]):
    class Meta:
        model = Supplier
        fields = ("id", "name_ar", "name_en", "is_active")
        read_only_fields = fields


class PurchaseLineSerializer(serializers.ModelSerializer[PurchaseInvoiceLine]):
    product_id = serializers.UUIDField(source="variant.product_id", read_only=True)
    product_name_ar = serializers.CharField(source="variant.product.name_ar", read_only=True)
    product_name_en = serializers.CharField(source="variant.product.name_en", read_only=True)

    class Meta:
        model = PurchaseInvoiceLine
        fields = (
            "id",
            "variant",
            "product_id",
            "product_name_ar",
            "product_name_en",
            "variant_name_ar",
            "variant_name_en",
            "sku",
            "barcode",
            "unit",
            "unit_value",
            "quantity",
            "unit_cost_usd",
            "line_total_usd",
            "nearest_expiry_date",
            "notes",
            "sort_order",
        )
        read_only_fields = fields


class PurchaseLineWriteSerializer(serializers.Serializer[Any]):
    variant_id = serializers.UUIDField()
    quantity = serializers.DecimalField(
        max_digits=18,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    unit_cost_usd = serializers.DecimalField(max_digits=18, decimal_places=4, min_value=0)
    nearest_expiry_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)


class PurchaseInvoiceSerializer(serializers.ModelSerializer[PurchaseInvoice]):
    supplier = SupplierSummarySerializer(read_only=True)
    warehouse_name_ar = serializers.CharField(source="warehouse.name_ar", read_only=True)
    warehouse_name_en = serializers.CharField(source="warehouse.name_en", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    created_by_name = serializers.CharField(
        source="created_by.user.full_name",
        read_only=True,
        allow_null=True,
    )
    received_by_name = serializers.CharField(
        source="received_by.user.full_name",
        read_only=True,
        allow_null=True,
    )
    cancelled_by_name = serializers.CharField(
        source="cancelled_by.user.full_name",
        read_only=True,
        allow_null=True,
    )
    lines = PurchaseLineSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseInvoice
        fields = (
            "id",
            "supplier",
            "warehouse",
            "warehouse_name_ar",
            "warehouse_name_en",
            "warehouse_code",
            "supplier_invoice_number",
            "invoice_date",
            "status",
            "subtotal_usd",
            "discount_usd",
            "total_usd",
            "paid_usd",
            "remaining_usd",
            "notes",
            "created_by",
            "created_by_name",
            "received_by",
            "received_by_name",
            "received_at",
            "cancelled_by",
            "cancelled_by_name",
            "cancelled_at",
            "cancellation_reason",
            "lines",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PurchaseInvoiceWriteSerializer(serializers.Serializer[Any]):
    supplier_id = serializers.UUIDField()
    warehouse_id = serializers.UUIDField()
    supplier_invoice_number = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=100,
    )
    invoice_date = serializers.DateField()
    discount_usd = serializers.DecimalField(
        required=False,
        max_digits=18,
        decimal_places=4,
        min_value=0,
        default=Decimal("0"),
    )
    paid_usd = serializers.DecimalField(
        required=False,
        max_digits=18,
        decimal_places=4,
        min_value=0,
        default=Decimal("0"),
    )
    notes = serializers.CharField(required=False, allow_blank=True)
    lines = PurchaseLineWriteSerializer(many=True, allow_empty=False)


class PurchaseInvoiceUpdateSerializer(PurchaseInvoiceWriteSerializer):
    pass


class PurchaseReceiveSerializer(serializers.Serializer[Any]):
    idempotency_key = serializers.UUIDField()


class PurchaseCancelSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=500, trim_whitespace=True)


class PurchaseVariantOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    product_id = serializers.UUIDField()
    product_name_ar = serializers.CharField()
    product_name_en = serializers.CharField()
    variant_name_ar = serializers.CharField()
    variant_name_en = serializers.CharField()
    sku = serializers.CharField()
    barcode = serializers.CharField()
    unit = serializers.CharField()
    unit_value = serializers.DecimalField(max_digits=12, decimal_places=3)
    current_cost_usd = serializers.DecimalField(max_digits=18, decimal_places=4)


class WarehouseOptionSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    code = serializers.CharField()
    is_default = serializers.BooleanField()


class ProcurementSummarySerializer(serializers.Serializer[Any]):
    suppliers = serializers.IntegerField()
    drafts = serializers.IntegerField()
    received = serializers.IntegerField()
    outstanding_usd = serializers.DecimalField(max_digits=18, decimal_places=4)
