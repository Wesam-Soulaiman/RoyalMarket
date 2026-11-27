from decimal import Decimal
from typing import Any

from rest_framework import serializers

from apps.accounts.models import EmployeeProfile
from apps.delivery.models import DeliveryAssignment
from apps.orders.models import Order


class DeliveryDriverSerializer(serializers.ModelSerializer[EmployeeProfile]):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    phone_number = serializers.CharField(source="user.phone_number", read_only=True)
    branch_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = EmployeeProfile
        fields = (
            "id",
            "employee_code",
            "full_name",
            "phone_number",
            "branch_id",
            "job_title_ar",
            "job_title_en",
        )


class DeliveryOrderSerializer(serializers.ModelSerializer[Order]):
    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "status",
            "customer_name",
            "customer_phone",
            "delivery_zone_name_ar",
            "delivery_zone_name_en",
            "address_latitude",
            "address_longitude",
            "address_description",
            "address_floor_or_landmark",
            "final_total_syp",
            "ready_at",
            "created_at",
        )


class DeliveryAssignmentSerializer(serializers.ModelSerializer[DeliveryAssignment]):
    order = DeliveryOrderSerializer(read_only=True)
    driver = DeliveryDriverSerializer(read_only=True)
    assigned_by_code = serializers.CharField(source="assigned_by.employee_code", read_only=True)
    started_by_code = serializers.CharField(
        source="started_by.employee_code",
        read_only=True,
        allow_null=True,
    )
    completed_by_code = serializers.CharField(
        source="completed_by.employee_code",
        read_only=True,
        allow_null=True,
    )
    failed_by_code = serializers.CharField(
        source="failed_by.employee_code",
        read_only=True,
        allow_null=True,
    )
    collection_difference_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = DeliveryAssignment
        fields = (
            "id",
            "status",
            "order",
            "driver",
            "amount_due_syp",
            "collected_amount_syp",
            "collection_difference_syp",
            "collection_note",
            "failure_reason",
            "assigned_by_code",
            "assigned_at",
            "started_by_code",
            "started_at",
            "completed_by_code",
            "completed_at",
            "failed_by_code",
            "failed_at",
            "created_at",
            "updated_at",
        )


class DeliveryAssignSerializer(serializers.Serializer[Any]):
    order_id = serializers.UUIDField()
    driver_id = serializers.UUIDField()


class DeliveryCompleteSerializer(serializers.Serializer[Any]):
    collected_amount_syp = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        min_value=Decimal("0.00"),
    )
    collection_note = serializers.CharField(
        max_length=500,
        allow_blank=True,
        trim_whitespace=True,
        required=False,
        default="",
    )


class DeliveryFailSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=500, trim_whitespace=True)


class DeliverySummarySerializer(serializers.Serializer[Any]):
    ready_unassigned = serializers.IntegerField(min_value=0)
    assigned = serializers.IntegerField(min_value=0)
    out_for_delivery = serializers.IntegerField(min_value=0)
    failed = serializers.IntegerField(min_value=0)
    delivered_today = serializers.IntegerField(min_value=0)
    collected_today_syp = serializers.DecimalField(max_digits=18, decimal_places=2)
