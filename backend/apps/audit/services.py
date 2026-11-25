import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction

from apps.accounts.models import EmployeeProfile
from apps.audit.models import AuditLog
from apps.organizations.models import Organization

SENSITIVE_KEY_PARTS = frozenset(
    {
        "api_key",
        "authorization",
        "cookie",
        "otp",
        "passcode",
        "password",
        "secret",
        "token",
    }
)


@dataclass(frozen=True, slots=True)
class AuditContext:
    source: str = AuditLog.Source.SYSTEM
    request_id: UUID | None = None
    ip_address: str | None = None
    user_agent: str = ""


def _reject_sensitive_keys(value: object, path: str = "") -> None:
    if isinstance(value, Mapping):
        for raw_key, child in value.items():
            key = str(raw_key)
            normalized_key = key.strip().lower()
            child_path = f"{path}.{key}" if path else key
            if any(part in normalized_key for part in SENSITIVE_KEY_PARTS):
                raise ValidationError(
                    {"audit_payload": f"Sensitive field cannot be audited: {child_path}"}
                )
            _reject_sensitive_keys(child, child_path)
    elif isinstance(value, list | tuple):
        for index, child in enumerate(value):
            _reject_sensitive_keys(child, f"{path}[{index}]")


def _json_safe_mapping(value: Mapping[str, object] | None) -> dict[str, Any]:
    raw_value = dict(value or {})
    _reject_sensitive_keys(raw_value)
    serialized = json.dumps(raw_value, cls=DjangoJSONEncoder)
    return cast(dict[str, Any], json.loads(serialized))


@transaction.atomic
def record_audit_event(
    *,
    organization: Organization,
    action: str,
    resource_type: str,
    resource_id: UUID | str,
    actor: EmployeeProfile | None = None,
    old_values: Mapping[str, object] | None = None,
    new_values: Mapping[str, object] | None = None,
    metadata: Mapping[str, object] | None = None,
    context: AuditContext | None = None,
) -> AuditLog:
    if actor is not None and actor.organization_id != organization.id:
        raise ValidationError({"actor": "The audit actor must belong to the same organization."})

    event_context = context or AuditContext()
    entry = AuditLog(
        organization=organization,
        actor=actor,
        actor_employee_code=actor.employee_code if actor is not None else "",
        action=action.strip().lower(),
        resource_type=resource_type.strip().lower(),
        resource_id=str(resource_id).strip(),
        old_values=_json_safe_mapping(old_values),
        new_values=_json_safe_mapping(new_values),
        metadata=_json_safe_mapping(metadata),
        source=event_context.source,
        request_id=event_context.request_id,
        ip_address=event_context.ip_address,
        user_agent=event_context.user_agent,
    )
    entry.full_clean()
    entry.save(force_insert=True)
    return entry
