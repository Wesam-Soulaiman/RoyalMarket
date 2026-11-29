from datetime import timedelta
from urllib.parse import urljoin
from uuid import UUID

import structlog
from celery import shared_task  # type: ignore[import-untyped]
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.notifications.gateways import (
    PushGatewayDisabledError,
    PushSendResult,
    PushTarget,
    get_push_gateway,
)
from apps.notifications.models import PushDelivery, PushDevice, PushNotification

logger = structlog.get_logger(__name__)


def _notification_target(notification: PushNotification, device: PushDevice) -> PushTarget:
    is_english = device.language == PushDevice.Language.ENGLISH
    safe_path = (
        notification.path
        if notification.path.startswith("/") and not notification.path.startswith("//")
        else "/"
    )
    link = urljoin(f"{settings.STOREFRONT_PUBLIC_URL}/", safe_path.lstrip("/"))
    return PushTarget(
        installation_id=device.installation_id,
        title=notification.title_en if is_english else notification.title_ar,
        body=notification.body_en if is_english else notification.body_ar,
        link=link,
        data={
            "notification_id": str(notification.id),
            "kind": notification.kind,
            "order_id": str(notification.order_id or ""),
            "link": link,
        },
    )


def _mark_provider_disabled(notification: PushNotification, message: str) -> None:
    notification.status = PushNotification.Status.DISABLED
    notification.last_error = message[:1000]
    notification.save(update_fields=("status", "last_error", "updated_at"))


def _apply_delivery_result(
    *,
    notification: PushNotification,
    device: PushDevice,
    result: PushSendResult,
) -> None:
    delivery = PushDelivery.objects.get(notification=notification, device=device)
    now = timezone.now()
    if result.success:
        delivery.status = PushDelivery.Status.SENT
        delivery.external_message_id = result.message_id
        delivery.error_code = ""
        delivery.error_message = ""
        delivery.sent_at = now
        device.failure_count = 0
        device.last_error = ""
        device.save(update_fields=("failure_count", "last_error", "updated_at"))
    else:
        delivery.status = PushDelivery.Status.FAILED
        delivery.external_message_id = ""
        delivery.error_code = result.error_code[:120]
        delivery.error_message = result.error_message[:1000]
        delivery.sent_at = None
        device.failure_count += 1
        device.last_error = result.error_message[:500]
        update_fields = ["failure_count", "last_error", "updated_at"]
        if result.invalid_registration:
            device.is_active = False
            device.disabled_at = now
            update_fields.extend(("is_active", "disabled_at"))
        device.save(update_fields=update_fields)
    delivery.save(
        update_fields=(
            "status",
            "external_message_id",
            "error_code",
            "error_message",
            "sent_at",
            "updated_at",
        )
    )


@shared_task(bind=True, max_retries=3)  # type: ignore[untyped-decorator]
def send_push_notification(self: object, notification_id: str) -> None:
    notification_uuid = UUID(notification_id)
    with transaction.atomic():
        notification = (
            PushNotification.objects.select_for_update()
            .select_related("organization", "customer")
            .get(pk=notification_uuid)
        )
        if notification.status in {
            PushNotification.Status.PROCESSING,
            PushNotification.Status.SENT,
            PushNotification.Status.PARTIALLY_SENT,
            PushNotification.Status.NO_DEVICES,
            PushNotification.Status.DISABLED,
        }:
            return
        stale_cutoff = timezone.now() - timedelta(days=settings.PUSH_REGISTRATION_STALE_DAYS)
        devices = list(
            PushDevice.objects.filter(
                organization=notification.organization,
                customer=notification.customer,
                is_active=True,
                last_seen_at__gte=stale_cutoff,
            ).order_by("id")
        )
        if not devices:
            notification.status = PushNotification.Status.NO_DEVICES
            notification.target_count = 0
            notification.success_count = 0
            notification.failure_count = 0
            notification.last_error = ""
            notification.save(
                update_fields=(
                    "status",
                    "target_count",
                    "success_count",
                    "failure_count",
                    "last_error",
                    "updated_at",
                )
            )
            return
        if not settings.FCM_ENABLED:
            _mark_provider_disabled(notification, "Firebase Cloud Messaging is disabled.")
            return
        for device in devices:
            PushDelivery.objects.get_or_create(
                organization=notification.organization,
                notification=notification,
                device=device,
            )
        notification.status = PushNotification.Status.PROCESSING
        notification.target_count = len(devices)
        notification.attempt_count += 1
        notification.last_error = ""
        notification.save(
            update_fields=(
                "status",
                "target_count",
                "attempt_count",
                "last_error",
                "updated_at",
            )
        )

    try:
        results = get_push_gateway().send(
            [_notification_target(notification, device) for device in devices]
        )
    except PushGatewayDisabledError as exc:
        with transaction.atomic():
            locked = PushNotification.objects.select_for_update().get(pk=notification_uuid)
            _mark_provider_disabled(locked, str(exc))
        return
    except Exception as exc:
        logger.exception("push_notification_send_failed", notification_id=notification_id)
        PushNotification.objects.filter(pk=notification_uuid).update(
            status=PushNotification.Status.FAILED,
            last_error=str(exc)[:1000],
        )
        retry = getattr(self, "retry", None)
        if retry is None:
            raise
        raise retry(exc=exc, countdown=2 ** min(notification.attempt_count, 6)) from exc

    results_by_fid = {result.installation_id: result for result in results}
    with transaction.atomic():
        locked_notification = PushNotification.objects.select_for_update().get(pk=notification_uuid)
        locked_devices = {
            device.installation_id: device
            for device in PushDevice.objects.select_for_update().filter(
                id__in=[device.id for device in devices]
            )
        }
        for installation_id, device in locked_devices.items():
            result = results_by_fid.get(
                installation_id,
                PushSendResult(
                    installation_id=installation_id,
                    success=False,
                    error_code="missing_response",
                    error_message="Firebase returned no result for this installation.",
                ),
            )
            _apply_delivery_result(
                notification=locked_notification,
                device=device,
                result=result,
            )
        success_count = sum(1 for result in results_by_fid.values() if result.success)
        failure_count = len(devices) - success_count
        locked_notification.success_count = success_count
        locked_notification.failure_count = failure_count
        locked_notification.sent_at = timezone.now()
        locked_notification.last_error = ""
        if success_count == len(devices):
            locked_notification.status = PushNotification.Status.SENT
        elif success_count:
            locked_notification.status = PushNotification.Status.PARTIALLY_SENT
        else:
            locked_notification.status = PushNotification.Status.FAILED
        locked_notification.save(
            update_fields=(
                "status",
                "success_count",
                "failure_count",
                "sent_at",
                "last_error",
                "updated_at",
            )
        )
