from rest_framework import serializers

from apps.audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer[AuditLog]):
    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor",
            "actor_employee_code",
            "action",
            "resource_type",
            "resource_id",
            "old_values",
            "new_values",
            "metadata",
            "source",
            "request_id",
            "ip_address",
            "user_agent",
            "created_at",
        )
        read_only_fields = fields
