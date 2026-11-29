from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim
from django.utils import timezone

from apps.common.models import TenantModel


class PushDevice(TenantModel):
    class Platform(models.TextChoices):
        WEB = "web", "Web"

    class Language(models.TextChoices):
        ARABIC = "ar", "Arabic"
        ENGLISH = "en", "English"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="push_devices",
        db_index=False,
    )
    customer = models.ForeignKey(
        "accounts.CustomerProfile",
        on_delete=models.PROTECT,
        related_name="push_devices",
        db_index=False,
    )
    installation_id = models.CharField(max_length=255)
    platform = models.CharField(max_length=16, choices=Platform.choices, default=Platform.WEB)
    language = models.CharField(max_length=8, choices=Language.choices, default=Language.ARABIC)
    user_agent = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(default=timezone.now)
    disabled_at = models.DateTimeField(blank=True, null=True)
    failure_count = models.PositiveIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ("organization_id", "customer_id", "-last_seen_at", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "installation_id"),
                name="notifications_device_org_fid_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(installation_id="")
                & models.Q(installation_id=Trim("installation_id")),
                name="notifications_device_fid_canon",
            ),
        ]
        indexes = [
            models.Index(
                fields=("organization", "customer", "is_active", "-last_seen_at", "id"),
                name="notif_device_customer_idx",
            ),
            models.Index(
                fields=("organization", "is_active", "-last_seen_at", "id"),
                name="notif_device_active_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.installation_id = self.installation_id.strip()
        self.user_agent = self.user_agent.strip()
        self.last_error = self.last_error.strip()
        if self.customer_id and self.customer.organization_id != self.organization_id:
            raise ValidationError({"customer": "The customer belongs to another organization."})

    def __str__(self) -> str:
        return f"{self.customer} — {self.platform} — {self.installation_id[:12]}"


class PushNotification(TenantModel):
    class Kind(models.TextChoices):
        ORDER_RECEIVED = "order_received", "Order received"
        ORDER_ACCEPTED = "order_accepted", "Order accepted"
        ORDER_REJECTED = "order_rejected", "Order rejected"
        ORDER_PICKING = "order_picking", "Order picking"
        ORDER_READY = "order_ready", "Order ready"
        ORDER_OUT_FOR_DELIVERY = "order_out_for_delivery", "Order out for delivery"
        ORDER_DELIVERED = "order_delivered", "Order delivered"
        ORDER_CANCELLED = "order_cancelled", "Order cancelled"
        ORDER_DELIVERY_FAILED = "order_delivery_failed", "Order delivery failed"
        ORDER_PARTIALLY_RETURNED = "order_partially_returned", "Order partially returned"
        ORDER_RETURNED = "order_returned", "Order returned"
        MARKETING = "marketing", "Marketing"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SENT = "sent", "Sent"
        PARTIALLY_SENT = "partially_sent", "Partially sent"
        FAILED = "failed", "Failed"
        NO_DEVICES = "no_devices", "No active devices"
        DISABLED = "disabled", "Provider disabled"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="push_notifications",
        db_index=False,
    )
    customer = models.ForeignKey(
        "accounts.CustomerProfile",
        on_delete=models.PROTECT,
        related_name="push_notifications",
        db_index=False,
    )
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="push_notifications",
        blank=True,
        null=True,
        db_index=False,
    )
    status_event = models.OneToOneField(
        "orders.OrderStatusEvent",
        on_delete=models.PROTECT,
        related_name="push_notification",
        blank=True,
        null=True,
    )
    event_key = models.CharField(max_length=255)
    kind = models.CharField(max_length=40, choices=Kind.choices)
    title_ar = models.CharField(max_length=180)
    title_en = models.CharField(max_length=180)
    body_ar = models.CharField(max_length=500)
    body_en = models.CharField(max_length=500)
    path = models.CharField(max_length=500)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    target_count = models.PositiveIntegerField(default=0)
    success_count = models.PositiveIntegerField(default=0)
    failure_count = models.PositiveIntegerField(default=0)
    attempt_count = models.PositiveIntegerField(default=0)
    last_error = models.CharField(max_length=1000, blank=True)
    sent_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ("organization_id", "-created_at", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "event_key"),
                name="notifications_event_key_org_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(event_key="") & models.Q(event_key=Trim("event_key")),
                name="notifications_event_key_canon",
            ),
            models.CheckConstraint(
                condition=models.Q(success_count__lte=models.F("target_count")),
                name="notifications_success_lte_target",
            ),
            models.CheckConstraint(
                condition=models.Q(failure_count__lte=models.F("target_count")),
                name="notifications_failure_lte_target",
            ),
        ]
        indexes = [
            models.Index(
                fields=("organization", "customer", "-created_at", "id"),
                name="notif_customer_created_idx",
            ),
            models.Index(
                fields=("organization", "status", "created_at", "id"),
                name="notif_status_created_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.event_key = self.event_key.strip()
        self.title_ar = self.title_ar.strip()
        self.title_en = self.title_en.strip()
        self.body_ar = self.body_ar.strip()
        self.body_en = self.body_en.strip()
        self.path = self.path.strip()
        self.last_error = self.last_error.strip()
        errors: dict[str, str] = {}
        if not self.path.startswith("/") or self.path.startswith("//"):
            errors["path"] = "The notification path must be an internal absolute path."
        if self.customer_id and self.customer.organization_id != self.organization_id:
            errors["customer"] = "The customer belongs to another organization."
        if (
            self.order_id
            and self.order is not None
            and self.order.organization_id != self.organization_id
        ):
            errors["order"] = "The order belongs to another organization."
        if (
            self.status_event_id
            and self.status_event is not None
            and self.status_event.organization_id != self.organization_id
        ):
            errors["status_event"] = "The status event belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.kind} — {self.event_key}"


class PushDelivery(TenantModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="push_deliveries",
        db_index=False,
    )
    notification = models.ForeignKey(
        PushNotification,
        on_delete=models.PROTECT,
        related_name="deliveries",
        db_index=False,
    )
    device = models.ForeignKey(
        PushDevice,
        on_delete=models.PROTECT,
        related_name="deliveries",
        db_index=False,
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    external_message_id = models.CharField(max_length=500, blank=True)
    error_code = models.CharField(max_length=120, blank=True)
    error_message = models.CharField(max_length=1000, blank=True)
    sent_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ("notification_id", "device_id", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("notification", "device"),
                name="notifications_delivery_device_uniq",
            )
        ]
        indexes = [
            models.Index(
                fields=("organization", "notification", "status", "id"),
                name="notif_delivery_status_idx",
            ),
            models.Index(
                fields=("organization", "device", "-created_at", "id"),
                name="notif_delivery_device_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.external_message_id = self.external_message_id.strip()
        self.error_code = self.error_code.strip()
        self.error_message = self.error_message.strip()
        errors: dict[str, str] = {}
        if self.notification_id and self.notification.organization_id != self.organization_id:
            errors["notification"] = "The notification belongs to another organization."
        if self.device_id and self.device.organization_id != self.organization_id:
            errors["device"] = "The device belongs to another organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.notification} — {self.device} — {self.status}"
