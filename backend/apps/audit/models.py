import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower, Trim

audit_code_validator = RegexValidator(
    regex=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$",
    message="Use a lowercase dotted code such as access.role.created.",
)


class AuditLog(models.Model):
    """An append-only record of a security or business-sensitive change."""

    class Source(models.TextChoices):
        API = "api", "API"
        ADMIN = "admin", "Admin"
        SYSTEM = "system", "System"
        WORKER = "worker", "Worker"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="audit_logs",
        db_index=False,
    )
    actor = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="audit_logs",
        blank=True,
        null=True,
    )
    actor_employee_code = models.CharField(max_length=50, blank=True)
    action = models.CharField(max_length=100, validators=[audit_code_validator])
    resource_type = models.CharField(max_length=100, validators=[audit_code_validator])
    resource_id = models.CharField(max_length=64)
    old_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    source = models.CharField(
        max_length=10,
        choices=Source.choices,
        default=Source.SYSTEM,
    )
    request_id = models.UUIDField(blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "-created_at", "id"),
                name="audit_org_created_idx",
            ),
            models.Index(
                fields=("organization", "action", "-created_at"),
                name="audit_org_action_created_idx",
            ),
            models.Index(
                fields=("organization", "resource_type", "resource_id", "-created_at"),
                name="audit_org_resource_created_idx",
            ),
            models.Index(
                fields=("organization", "request_id"),
                name="audit_org_request_idx",
                condition=models.Q(request_id__isnull=False),
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(action="") & models.Q(action=Lower(Trim("action"))),
                name="audit_action_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(resource_type="")
                & models.Q(resource_type=Lower(Trim("resource_type"))),
                name="audit_resource_type_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(resource_id="") & models.Q(resource_id=Trim("resource_id")),
                name="audit_resource_id_canonical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.action} — {self.resource_type}:{self.resource_id}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise ValidationError("Audit log entries are immutable.")
        super().save(*args, **kwargs)

    def delete(
        self,
        using: str | None = None,
        keep_parents: bool = False,
    ) -> tuple[int, dict[str, int]]:
        raise ValidationError("Audit log entries cannot be deleted.")

    def clean(self) -> None:
        super().clean()
        self.action = self.action.strip().lower()
        self.resource_type = self.resource_type.strip().lower()
        self.resource_id = self.resource_id.strip()
        self.actor_employee_code = self.actor_employee_code.strip().upper()
        self.user_agent = self.user_agent.strip()

        actor = self.actor
        if (
            actor is not None
            and self.organization_id
            and actor.organization_id != self.organization_id
        ):
            raise ValidationError(
                {"actor": "The audit actor must belong to the same organization."}
            )
