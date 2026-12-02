from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models import (
    Count,
    DecimalField,
    ExpressionWrapper,
    F,
    Q,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone

from apps.delivery.models import DeliveryAssignment
from apps.inventory.models import InventoryBalance
from apps.orders.models import Order, OrderLine, OrderReturn, OrderReturnLine
from apps.procurement.models import PurchaseInvoice, Supplier
from apps.promotions.models import OrderDiscount

ZERO_SYP = Decimal("0.00")
ZERO_USD = Decimal("0.0000")
SYP_FIELD: DecimalField[Decimal, Decimal] = DecimalField(max_digits=24, decimal_places=2)
USD_FIELD: DecimalField[Decimal, Decimal] = DecimalField(max_digits=24, decimal_places=4)
QUANTITY_FIELD: DecimalField[Decimal, Decimal] = DecimalField(
    max_digits=24,
    decimal_places=3,
)


@dataclass(frozen=True, slots=True)
class ReportPeriod:
    preset: str
    date_from: date
    date_to: date
    start_at: datetime
    end_at: datetime


def resolve_report_period(
    preset: str,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> ReportPeriod:
    today = timezone.localdate()
    if preset == "today":
        start_date = today
        end_date = today
    elif preset == "week":
        start_date = today - timedelta(days=today.weekday())
        end_date = today
    elif preset == "month":
        start_date = today.replace(day=1)
        end_date = today
    else:
        if date_from is None or date_to is None:
            raise ValueError("Custom report periods require both dates.")
        start_date = date_from
        end_date = date_to

    current_timezone = timezone.get_current_timezone()
    start_at = timezone.make_aware(datetime.combine(start_date, time.min), current_timezone)
    end_at = timezone.make_aware(
        datetime.combine(end_date + timedelta(days=1), time.min),
        current_timezone,
    )
    return ReportPeriod(
        preset=preset,
        date_from=start_date,
        date_to=end_date,
        start_at=start_at,
        end_at=end_at,
    )


def build_dashboard_report(
    organization_id: UUID,
    period: ReportPeriod,
    *,
    include_profit: bool,
) -> dict[str, Any]:
    orders = Order.objects.filter(
        organization_id=organization_id,
        created_at__gte=period.start_at,
        created_at__lt=period.end_at,
    )
    terminal_statuses = {
        Order.Status.DELIVERED,
        Order.Status.REJECTED,
        Order.Status.CANCELLED,
        Order.Status.DELIVERY_FAILED,
        Order.Status.PARTIALLY_RETURNED,
        Order.Status.RETURNED,
    }
    order_metrics = orders.aggregate(
        orders_created=Count("id"),
        cancelled_orders=Count("id", filter=Q(status=Order.Status.CANCELLED)),
        rejected_orders=Count("id", filter=Q(status=Order.Status.REJECTED)),
        active_orders=Count("id", filter=~Q(status__in=terminal_statuses)),
    )

    completed_deliveries = DeliveryAssignment.objects.filter(
        organization_id=organization_id,
        status=DeliveryAssignment.Status.DELIVERED,
        completed_at__gte=period.start_at,
        completed_at__lt=period.end_at,
    )
    delivery_metrics = completed_deliveries.aggregate(
        delivered_orders=Count("id"),
        sales_syp=Coalesce(Sum("amount_due_syp"), Value(ZERO_SYP), output_field=SYP_FIELD),
        cash_collected_syp=Coalesce(
            Sum("collected_amount_syp"),
            Value(ZERO_SYP),
            output_field=SYP_FIELD,
        ),
    )
    sales_syp = Decimal(delivery_metrics["sales_syp"])
    collected_syp = Decimal(delivery_metrics["cash_collected_syp"])
    delivered_orders = int(delivery_metrics["delivered_orders"])
    average_order_value_syp = (
        (sales_syp / delivered_orders).quantize(Decimal("0.01")) if delivered_orders else ZERO_SYP
    )

    delivered_lines = OrderLine.objects.filter(
        organization_id=organization_id,
        order__delivery_assignment__status=DeliveryAssignment.Status.DELIVERED,
        order__delivery_assignment__completed_at__gte=period.start_at,
        order__delivery_assignment__completed_at__lt=period.end_at,
        fulfilled_quantity__gt=0,
        is_removed=False,
    )
    delivered_discounts = OrderDiscount.objects.filter(
        organization_id=organization_id,
        order__delivery_assignment__status=DeliveryAssignment.Status.DELIVERED,
        order__delivery_assignment__completed_at__gte=period.start_at,
        order__delivery_assignment__completed_at__lt=period.end_at,
    )
    effective_discount = Coalesce(
        F("final_amount_syp"),
        F("amount_syp"),
        output_field=SYP_FIELD,
    )
    marketing_metrics = delivered_discounts.aggregate(
        total_discount_syp=Coalesce(
            Sum(effective_discount),
            Value(ZERO_SYP),
            output_field=SYP_FIELD,
        ),
        promotion_discount_syp=Coalesce(
            Sum(
                effective_discount,
                filter=Q(source=OrderDiscount.Source.PROMOTION),
            ),
            Value(ZERO_SYP),
            output_field=SYP_FIELD,
        ),
        coupon_discount_syp=Coalesce(
            Sum(
                effective_discount,
                filter=Q(source=OrderDiscount.Source.COUPON),
            ),
            Value(ZERO_SYP),
            output_field=SYP_FIELD,
        ),
        promotion_uses=Count(
            "id",
            filter=Q(source=OrderDiscount.Source.PROMOTION),
        ),
        coupon_uses=Count(
            "id",
            filter=Q(source=OrderDiscount.Source.COUPON),
        ),
    )
    period_returns = OrderReturn.objects.filter(
        organization_id=organization_id,
        processed_at__gte=period.start_at,
        processed_at__lt=period.end_at,
    )
    return_metrics = period_returns.aggregate(
        return_count=Count("id"),
        product_refunds_syp=Coalesce(
            Sum("product_refund_syp"),
            Value(ZERO_SYP),
            output_field=SYP_FIELD,
        ),
        delivery_refunds_syp=Coalesce(
            Sum("delivery_refund_syp"),
            Value(ZERO_SYP),
            output_field=SYP_FIELD,
        ),
        total_refunds_syp=Coalesce(
            Sum("total_refund_syp"),
            Value(ZERO_SYP),
            output_field=SYP_FIELD,
        ),
    )
    period_return_lines = OrderReturnLine.objects.filter(
        organization_id=organization_id,
        order_return__processed_at__gte=period.start_at,
        order_return__processed_at__lt=period.end_at,
    )
    return_line_metrics = period_return_lines.aggregate(
        returned_quantity=Coalesce(
            Sum("quantity"),
            Value(Decimal("0.000")),
            output_field=QUANTITY_FIELD,
        ),
        saleable_quantity=Coalesce(
            Sum("quantity", filter=Q(condition=OrderReturnLine.Condition.SALEABLE)),
            Value(Decimal("0.000")),
            output_field=QUANTITY_FIELD,
        ),
        damaged_quantity=Coalesce(
            Sum("quantity", filter=Q(condition=OrderReturnLine.Condition.DAMAGED)),
            Value(Decimal("0.000")),
            output_field=QUANTITY_FIELD,
        ),
    )
    refunded_syp = Decimal(return_metrics["total_refunds_syp"])
    estimated_profit_syp: Decimal | None = None
    if include_profit:
        estimated_cost = ExpressionWrapper(
            F("fulfilled_quantity")
            * F("variant__purchase_cost_usd")
            * F("order__exchange_rate_usd_to_syp"),
            output_field=SYP_FIELD,
        )
        profit_expression = ExpressionWrapper(
            F("final_line_total_syp") - estimated_cost,
            output_field=SYP_FIELD,
        )
        estimated_profit_syp = Decimal(
            delivered_lines.aggregate(
                value=Coalesce(
                    Sum(profit_expression),
                    Value(ZERO_SYP),
                    output_field=SYP_FIELD,
                )
            )["value"]
        ).quantize(Decimal("0.01")) - Decimal(marketing_metrics["total_discount_syp"])
        returned_cost = ExpressionWrapper(
            F("quantity")
            * F("variant__purchase_cost_usd")
            * F("order_return__order__exchange_rate_usd_to_syp"),
            output_field=SYP_FIELD,
        )
        return_adjustments = period_return_lines.aggregate(
            refunded_products=Coalesce(
                Sum("refund_amount_syp"),
                Value(ZERO_SYP),
                output_field=SYP_FIELD,
            ),
            restored_cost=Coalesce(
                Sum(
                    returned_cost,
                    filter=Q(condition=OrderReturnLine.Condition.SALEABLE),
                ),
                Value(ZERO_SYP),
                output_field=SYP_FIELD,
            ),
        )
        estimated_profit_syp = (
            estimated_profit_syp
            - Decimal(return_adjustments["refunded_products"])
            + Decimal(return_adjustments["restored_cost"])
        ).quantize(Decimal("0.01"))

    inventory_balances = InventoryBalance.objects.filter(organization_id=organization_id)
    today = timezone.localdate()
    inventory_metrics = inventory_balances.aggregate(
        tracked_variants=Count("id"),
        out_of_stock=Count("id", filter=Q(on_hand__lte=F("reserved"))),
        low_stock=Count(
            "id",
            filter=Q(on_hand__gt=F("reserved"))
            & Q(on_hand__lte=F("reserved") + F("low_stock_threshold")),
        ),
        expiring_within_30_days=Count(
            "id",
            filter=Q(
                nearest_expiry_date__gte=today,
                nearest_expiry_date__lte=today + timedelta(days=30),
            ),
        ),
    )

    period_purchases = PurchaseInvoice.objects.filter(
        organization_id=organization_id,
        status=PurchaseInvoice.Status.RECEIVED,
        invoice_date__gte=period.date_from,
        invoice_date__lte=period.date_to,
    ).aggregate(
        purchases_usd=Coalesce(Sum("total_usd"), Value(ZERO_USD), output_field=USD_FIELD),
        paid_usd=Coalesce(Sum("paid_usd"), Value(ZERO_USD), output_field=USD_FIELD),
        period_outstanding_usd=Coalesce(
            Sum("remaining_usd"),
            Value(ZERO_USD),
            output_field=USD_FIELD,
        ),
    )
    supplier_outstanding = Supplier.objects.filter(organization_id=organization_id).aggregate(
        opening=Coalesce(
            Sum("opening_balance_usd"),
            Value(ZERO_USD),
            output_field=USD_FIELD,
        ),
        invoices=Coalesce(
            Sum(
                "purchase_invoices__remaining_usd",
                filter=Q(purchase_invoices__status=PurchaseInvoice.Status.RECEIVED),
            ),
            Value(ZERO_USD),
            output_field=USD_FIELD,
        ),
    )

    daily_series = _daily_series(orders, completed_deliveries, period_returns, period)
    top_products = list(
        delivered_lines.values("product_name_ar", "product_name_en")
        .annotate(
            quantity=Coalesce(
                Sum("fulfilled_quantity"),
                Value(Decimal("0.000")),
                output_field=QUANTITY_FIELD,
            ),
            sales_syp=Coalesce(
                Sum("final_line_total_syp"),
                Value(ZERO_SYP),
                output_field=SYP_FIELD,
            ),
        )
        .order_by("-sales_syp", "product_name_ar")[:5]
    )
    top_categories = list(
        delivered_lines.values("category_name_ar", "category_name_en")
        .annotate(
            quantity=Coalesce(
                Sum("fulfilled_quantity"),
                Value(Decimal("0.000")),
                output_field=QUANTITY_FIELD,
            ),
            sales_syp=Coalesce(
                Sum("final_line_total_syp"),
                Value(ZERO_SYP),
                output_field=SYP_FIELD,
            ),
        )
        .order_by("-sales_syp", "category_name_ar")[:5]
    )

    return {
        "period": {
            "preset": period.preset,
            "date_from": period.date_from,
            "date_to": period.date_to,
            "timezone": settings.TIME_ZONE,
        },
        "sales": {
            "sales_syp": sales_syp,
            "refunds_syp": refunded_syp,
            "net_sales_syp": sales_syp - refunded_syp,
            "orders_created": order_metrics["orders_created"],
            "delivered_orders": delivered_orders,
            "cancelled_orders": order_metrics["cancelled_orders"],
            "rejected_orders": order_metrics["rejected_orders"],
            "active_orders": order_metrics["active_orders"],
            "average_order_value_syp": average_order_value_syp,
            "cash_collected_syp": collected_syp,
            "cash_outstanding_syp": max(sales_syp - collected_syp, ZERO_SYP),
            "estimated_profit_syp": estimated_profit_syp,
            "profit_visible": include_profit,
            "profit_is_estimated": True,
        },
        "inventory": inventory_metrics,
        "procurement": {
            **period_purchases,
            "supplier_outstanding_usd": Decimal(supplier_outstanding["opening"])
            + Decimal(supplier_outstanding["invoices"]),
        },
        "returns": {
            **return_metrics,
            **return_line_metrics,
        },
        "marketing": marketing_metrics,
        "daily_series": daily_series,
        "top_products": [
            {
                "name_ar": item.pop("product_name_ar"),
                "name_en": item.pop("product_name_en"),
                **item,
            }
            for item in top_products
        ],
        "top_categories": [
            {
                "name_ar": item.pop("category_name_ar"),
                "name_en": item.pop("category_name_en"),
                **item,
            }
            for item in top_categories
        ],
        "generated_at": timezone.now(),
        "cache_ttl_seconds": settings.REPORT_DASHBOARD_CACHE_TIMEOUT,
    }


def _daily_series(
    orders: Any,
    deliveries: Any,
    returns: Any,
    period: ReportPeriod,
) -> list[dict[str, Any]]:
    current_timezone = timezone.get_current_timezone()
    order_rows = {
        item["day"]: item["count"]
        for item in orders.annotate(day=TruncDate("created_at", tzinfo=current_timezone))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    }
    delivery_rows = {
        item["day"]: item
        for item in deliveries.annotate(day=TruncDate("completed_at", tzinfo=current_timezone))
        .values("day")
        .annotate(
            sales_syp=Coalesce(
                Sum("amount_due_syp"),
                Value(ZERO_SYP),
                output_field=SYP_FIELD,
            ),
            cash_collected_syp=Coalesce(
                Sum("collected_amount_syp"),
                Value(ZERO_SYP),
                output_field=SYP_FIELD,
            ),
        )
        .order_by("day")
    }
    return_rows = {
        item["day"]: item["refunds_syp"]
        for item in returns.annotate(day=TruncDate("processed_at", tzinfo=current_timezone))
        .values("day")
        .annotate(
            refunds_syp=Coalesce(
                Sum("total_refund_syp"),
                Value(ZERO_SYP),
                output_field=SYP_FIELD,
            )
        )
        .order_by("day")
    }
    series: list[dict[str, Any]] = []
    day = period.date_from
    while day <= period.date_to:
        delivery = delivery_rows.get(day, {})
        day_sales = delivery.get("sales_syp", ZERO_SYP)
        day_refunds = return_rows.get(day, ZERO_SYP)
        series.append(
            {
                "date": day,
                "sales_syp": day_sales,
                "refunds_syp": day_refunds,
                "net_sales_syp": day_sales - day_refunds,
                "orders_created": order_rows.get(day, 0),
                "cash_collected_syp": delivery.get("cash_collected_syp", ZERO_SYP),
            }
        )
        day += timedelta(days=1)
    return series
