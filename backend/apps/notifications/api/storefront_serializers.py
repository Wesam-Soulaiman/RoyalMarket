from typing import Any

from rest_framework import serializers

from apps.notifications.models import PushDevice


class PushDeviceSerializer(serializers.ModelSerializer[PushDevice]):
    class Meta:
        model = PushDevice
        fields = ("id", "platform", "language", "is_active", "last_seen_at")
        read_only_fields = fields


class PushDeviceRegistrationSerializer(serializers.Serializer[Any]):
    installation_id = serializers.CharField(max_length=255, trim_whitespace=True)
    language = serializers.ChoiceField(choices=PushDevice.Language.choices)


class PushDeviceUnregisterSerializer(serializers.Serializer[Any]):
    installation_id = serializers.CharField(max_length=255, trim_whitespace=True)


class PushDeviceSummarySerializer(serializers.Serializer[Any]):
    active_count = serializers.IntegerField(read_only=True)
    registrations = PushDeviceSerializer(many=True, read_only=True)
