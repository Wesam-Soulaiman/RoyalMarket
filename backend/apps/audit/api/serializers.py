from datetime import datetime

from rest_framework import serializers

from apps.audit.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer[AuditLog]):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor",
            "actor_employee_code",
            "actor_name",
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

    def get_actor_name(self, audit_log: AuditLog) -> str:
        if audit_log.actor is None:
            return ""
        return audit_log.actor.user.full_name


class AuditLogFilterSerializer(serializers.Serializer[dict[str, object]]):
    search = serializers.CharField(required=False, allow_blank=True, max_length=150)
    action = serializers.CharField(required=False, allow_blank=True, max_length=100)
    resource_type = serializers.CharField(required=False, allow_blank=True, max_length=100)
    resource_id = serializers.CharField(required=False, allow_blank=True, max_length=64)
    actor_id = serializers.UUIDField(required=False)
    event_source = serializers.ChoiceField(required=False, choices=AuditLog.Source.choices)
    created_from = serializers.DateTimeField(required=False)
    created_to = serializers.DateTimeField(required=False)

    def validate(self, attrs: dict[str, object]) -> dict[str, object]:
        created_from = attrs.get("created_from")
        created_to = attrs.get("created_to")
        if (
            isinstance(created_from, datetime)
            and isinstance(created_to, datetime)
            and created_from > created_to
        ):
            raise serializers.ValidationError(
                {"created_to": "The end time must be after the start time."}
            )
        return attrs

    def validate_action(self, value: str) -> str:
        return value.strip().lower()

    def validate_resource_type(self, value: str) -> str:
        return value.strip().lower()
