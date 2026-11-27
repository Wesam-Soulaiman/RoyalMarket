from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim
from django.utils import timezone

from apps.common.models import TenantModel


class DeliveryAssignment(TenantModel):
    class Status(models.TextChoices):
        ASSIGNED = "assigned", "Assigned"
        OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="delivery_assignments",
        db_index=False,
    )
    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="delivery_assignment",
    )
    driver = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="delivery_assignments",
        db_index=False,
    )
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.ASSIGNED)
    amount_due_syp = models.DecimalField(max_digits=18, decimal_places=2)
    collected_amount_syp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        blank=True,
        null=True,
    )
    collection_note = models.CharField(max_length=500, blank=True)
    failure_reason = models.CharField(max_length=500, blank=True)
    assigned_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="assigned_deliveries",
    )
    assigned_at = models.DateTimeField(default=timezone.now)
    started_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="started_deliveries",
        blank=True,
        null=True,
    )
    started_at = models.DateTimeField(blank=True, null=True)
    completed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="completed_deliveries",
        blank=True,
        null=True,
    )
    completed_at = models.DateTimeField(blank=True, null=True)
    failed_by = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="failed_deliveries",
        blank=True,
        null=True,
    )
    failed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ("-assigned_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "status", "-assigned_at", "id"),
                name="delivery_status_list_idx",
            ),
            models.Index(
                fields=("organization", "driver", "status", "-assigned_at", "id"),
                name="delivery_driver_list_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_due_syp__gte=0)
                & (
                    models.Q(collected_amount_syp__isnull=True)
                    | models.Q(collected_amount_syp__gte=0)
                ),
                name="delivery_amounts_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(started_by__isnull=True, started_at__isnull=True)
                    | models.Q(started_by__isnull=False, started_at__isnull=False)
                ),
                name="delivery_started_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(completed_by__isnull=True, completed_at__isnull=True)
                    | models.Q(completed_by__isnull=False, completed_at__isnull=False)
                ),
                name="delivery_completed_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(failed_by__isnull=True, failed_at__isnull=True)
                    | models.Q(failed_by__isnull=False, failed_at__isnull=False)
                ),
                name="delivery_failed_actor_time_pair",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="assigned",
                        started_at__isnull=True,
                        completed_at__isnull=True,
                        failed_at__isnull=True,
                        collected_amount_syp__isnull=True,
                        failure_reason="",
                    )
                    | models.Q(
                        status="out_for_delivery",
                        started_at__isnull=False,
                        completed_at__isnull=True,
                        failed_at__isnull=True,
                        collected_amount_syp__isnull=True,
                        failure_reason="",
                    )
                    | models.Q(
                        status="delivered",
                        started_at__isnull=False,
                        completed_at__isnull=False,
                        failed_at__isnull=True,
                        collected_amount_syp__isnull=False,
                        failure_reason="",
                    )
                    | (
                        models.Q(
                            status="failed",
                            completed_at__isnull=True,
                            failed_at__isnull=False,
                            collected_amount_syp__isnull=True,
                        )
                        & ~models.Q(failure_reason="")
                    )
                ),
                name="delivery_status_fields_valid",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(status="delivered")
                    | models.Q(collected_amount_syp=models.F("amount_due_syp"))
                    | ~models.Q(collection_note="")
                ),
                name="delivery_collection_variance_note",
            ),
            models.CheckConstraint(
                condition=models.Q(collection_note="")
                | models.Q(collection_note=Trim("collection_note")),
                name="delivery_collection_note_canon",
            ),
        ]

    @property
    def collection_difference_syp(self) -> Decimal | None:
        if self.collected_amount_syp is None:
            return None
        return self.collected_amount_syp - self.amount_due_syp

    def clean(self) -> None:
        super().clean()
        self.collection_note = self.collection_note.strip()
        self.failure_reason = self.failure_reason.strip()
        errors: dict[str, str] = {}
        if self.order_id and self.order.organization_id != self.organization_id:
            errors["order"] = "The order belongs to another organization."
        for field_name in ("driver", "assigned_by", "started_by", "completed_by", "failed_by"):
            employee = getattr(self, field_name)
            if employee is not None and employee.organization_id != self.organization_id:
                errors[field_name] = "The employee belongs to another organization."
        expected_order_statuses: dict[str, str] = {
            self.Status.ASSIGNED: "ready",
            self.Status.OUT_FOR_DELIVERY: "out_for_delivery",
            self.Status.DELIVERED: "delivered",
            self.Status.FAILED: "delivery_failed",
        }
        expected_order_status = expected_order_statuses.get(self.status)
        if self.order_id and expected_order_status and self.order.status != expected_order_status:
            errors["order"] = "The order and delivery statuses are inconsistent."
        if (
            self.status == self.Status.DELIVERED
            and self.collected_amount_syp is not None
            and self.collected_amount_syp != self.amount_due_syp
            and not self.collection_note
        ):
            errors["collection_note"] = "Explain any difference from the amount due."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.order.order_number} — {self.driver.employee_code}"
