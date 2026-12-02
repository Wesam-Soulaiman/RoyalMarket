from typing import Any

from rest_framework import serializers


class DashboardReportQuerySerializer(serializers.Serializer[Any]):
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


class ReportPeriodSerializer(serializers.Serializer[Any]):
    preset = serializers.CharField()
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    timezone = serializers.CharField()


class SalesMetricsSerializer(serializers.Serializer[Any]):
    sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    refunds_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    net_sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    orders_created = serializers.IntegerField()
    delivered_orders = serializers.IntegerField()
    cancelled_orders = serializers.IntegerField()
    rejected_orders = serializers.IntegerField()
    active_orders = serializers.IntegerField()
    average_order_value_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    cash_collected_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    cash_outstanding_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    estimated_profit_syp = serializers.DecimalField(
        max_digits=24,
        decimal_places=2,
        allow_null=True,
    )
    profit_visible = serializers.BooleanField()
    profit_is_estimated = serializers.BooleanField()


class InventoryMetricsSerializer(serializers.Serializer[Any]):
    tracked_variants = serializers.IntegerField()
    low_stock = serializers.IntegerField()
    out_of_stock = serializers.IntegerField()
    expiring_within_30_days = serializers.IntegerField()


class ProcurementMetricsSerializer(serializers.Serializer[Any]):
    purchases_usd = serializers.DecimalField(max_digits=24, decimal_places=4)
    paid_usd = serializers.DecimalField(max_digits=24, decimal_places=4)
    period_outstanding_usd = serializers.DecimalField(max_digits=24, decimal_places=4)
    supplier_outstanding_usd = serializers.DecimalField(max_digits=24, decimal_places=4)


class ReturnMetricsSerializer(serializers.Serializer[Any]):
    return_count = serializers.IntegerField()
    returned_quantity = serializers.DecimalField(max_digits=24, decimal_places=3)
    saleable_quantity = serializers.DecimalField(max_digits=24, decimal_places=3)
    damaged_quantity = serializers.DecimalField(max_digits=24, decimal_places=3)
    product_refunds_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    delivery_refunds_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    total_refunds_syp = serializers.DecimalField(max_digits=24, decimal_places=2)


class MarketingMetricsSerializer(serializers.Serializer[Any]):
    total_discount_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    promotion_discount_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    coupon_discount_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    promotion_uses = serializers.IntegerField()
    coupon_uses = serializers.IntegerField()


class DailyMetricSerializer(serializers.Serializer[Any]):
    date = serializers.DateField()
    sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    refunds_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    net_sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)
    orders_created = serializers.IntegerField()
    cash_collected_syp = serializers.DecimalField(max_digits=24, decimal_places=2)


class RankedMetricSerializer(serializers.Serializer[Any]):
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=24, decimal_places=3)
    sales_syp = serializers.DecimalField(max_digits=24, decimal_places=2)


class DashboardReportSerializer(serializers.Serializer[Any]):
    period = ReportPeriodSerializer()
    sales = SalesMetricsSerializer()
    inventory = InventoryMetricsSerializer()
    procurement = ProcurementMetricsSerializer()
    returns = ReturnMetricsSerializer()
    marketing = MarketingMetricsSerializer()
    daily_series = DailyMetricSerializer(many=True)
    top_products = RankedMetricSerializer(many=True)
    top_categories = RankedMetricSerializer(many=True)
    generated_at = serializers.DateTimeField()
    cache_ttl_seconds = serializers.IntegerField()
