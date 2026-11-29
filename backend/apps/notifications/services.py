from dataclasses import dataclass
from uuid import UUID

import structlog
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CustomerProfile
from apps.notifications.models import PushDevice, PushNotification
from apps.orders.models import Order, OrderStatusEvent
from apps.organizations.models import Organization

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class OrderPushCopy:
    kind: str
    title_ar: str
    title_en: str
    body_ar: str
    body_en: str


def register_push_device(
    *,
    customer: CustomerProfile,
    installation_id: str,
    language: str,
    user_agent: str,
) -> PushDevice:
    normalized_fid = installation_id.strip()
    if not normalized_fid:
        raise ValidationError({"installation_id": "The installation ID is required."})
    if len(normalized_fid) > 255:
        raise ValidationError({"installation_id": "The installation ID is too long."})
    if language not in PushDevice.Language.values:
        raise ValidationError({"language": "The language is unsupported."})

    with transaction.atomic():
        organization = Organization.objects.select_for_update().get(pk=customer.organization_id)
        locked_customer = CustomerProfile.objects.select_for_update().get(
            pk=customer.pk,
            organization=organization,
            is_active=True,
            user__is_active=True,
        )
        device = (
            PushDevice.objects.select_for_update()
            .filter(
                organization=organization,
                installation_id=normalized_fid,
            )
            .first()
        )
        if device is None:
            device = PushDevice(
                organization=organization,
                customer=locked_customer,
                installation_id=normalized_fid,
            )
        device.customer = locked_customer
        device.platform = PushDevice.Platform.WEB
        device.language = language
        device.user_agent = user_agent[:500]
        device.is_active = True
        device.last_seen_at = timezone.now()
        device.disabled_at = None
        device.failure_count = 0
        device.last_error = ""
        device.full_clean()
        device.save()
        return device


@transaction.atomic
def deactivate_push_device(
    *,
    customer: CustomerProfile,
    installation_id: str,
) -> bool:
    device = (
        PushDevice.objects.select_for_update()
        .filter(
            organization=customer.organization,
            customer=customer,
            installation_id=installation_id.strip(),
            is_active=True,
        )
        .first()
    )
    if device is None:
        return False
    device.is_active = False
    device.disabled_at = timezone.now()
    device.full_clean()
    device.save(update_fields=("is_active", "disabled_at", "updated_at"))
    return True


def _order_push_copy(order: Order, status: str, reason: str) -> OrderPushCopy | None:
    order_number = order.order_number
    final_total_syp = order.final_total_syp or order.total_syp
    copies: dict[str, OrderPushCopy] = {
        Order.Status.NEW: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_RECEIVED,
            title_ar="استلمنا طلبك",
            title_en="Order received",
            body_ar=f"وصل الطلب {order_number} إلى المتجر وينتظر المراجعة.",
            body_en=f"Order {order_number} reached the store and is waiting for review.",
        ),
        Order.Status.ACCEPTED: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_ACCEPTED,
            title_ar="تم تأكيد طلبك",
            title_en="Order confirmed",
            body_ar=f"قَبِل المتجر الطلب {order_number} وسيبدأ تجهيزه.",
            body_en=f"The store accepted order {order_number} and will start preparing it.",
        ),
        Order.Status.REJECTED: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_REJECTED,
            title_ar="تعذر قبول الطلب",
            title_en="Order could not be accepted",
            body_ar=f"رُفض الطلب {order_number}. {reason}".strip(),
            body_en=f"Order {order_number} was rejected. {reason}".strip(),
        ),
        Order.Status.PICKING: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_PICKING,
            title_ar="بدأ تجهيز طلبك",
            title_en="Order preparation started",
            body_ar=f"يجمع الموظف الآن منتجات الطلب {order_number}.",
            body_en=f"A team member is now collecting the items for order {order_number}.",
        ),
        Order.Status.READY: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_READY,
            title_ar="طلبك جاهز للتوصيل",
            title_en="Order ready for delivery",
            body_ar=(
                f"اكتمل تجهيز الطلب {order_number}. المبلغ النهائي "
                f"{final_total_syp:,.0f} ل.س، وينتظر السائق."
            ),
            body_en=(
                f"Order {order_number} is ready. The final total is "
                f"SYP {final_total_syp:,.0f}, and it is waiting for a driver."
            ),
        ),
        Order.Status.OUT_FOR_DELIVERY: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_OUT_FOR_DELIVERY,
            title_ar="طلبك في الطريق إليك",
            title_en="Order is on the way",
            body_ar=f"استلم السائق الطلب {order_number} وخرج للتوصيل.",
            body_en=f"The driver collected order {order_number} and started delivery.",
        ),
        Order.Status.DELIVERED: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_DELIVERED,
            title_ar="تم تسليم طلبك",
            title_en="Order delivered",
            body_ar=f"تم تسليم الطلب {order_number} بنجاح.",
            body_en=f"Order {order_number} was delivered successfully.",
        ),
        Order.Status.CANCELLED: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_CANCELLED,
            title_ar="تم إلغاء الطلب",
            title_en="Order cancelled",
            body_ar=f"أُلغي الطلب {order_number}. {reason}".strip(),
            body_en=f"Order {order_number} was cancelled. {reason}".strip(),
        ),
        Order.Status.DELIVERY_FAILED: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_DELIVERY_FAILED,
            title_ar="تعذر توصيل الطلب",
            title_en="Delivery attempt failed",
            body_ar=f"تعذر توصيل الطلب {order_number}. {reason}".strip(),
            body_en=f"Delivery of order {order_number} failed. {reason}".strip(),
        ),
        Order.Status.PARTIALLY_RETURNED: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_PARTIALLY_RETURNED,
            title_ar="تم تسجيل مرتجع جزئي",
            title_en="Partial return recorded",
            body_ar=f"تم تسجيل مرتجع جزئي على الطلب {order_number}.",
            body_en=f"A partial return was recorded for order {order_number}.",
        ),
        Order.Status.RETURNED: OrderPushCopy(
            kind=PushNotification.Kind.ORDER_RETURNED,
            title_ar="تم إرجاع الطلب",
            title_en="Order returned",
            body_ar=f"تم تسجيل إرجاع كامل للطلب {order_number}.",
            body_en=f"A full return was recorded for order {order_number}.",
        ),
    }
    return copies.get(status)


def create_order_status_notification(status_event_id: UUID | str) -> PushNotification | None:
    event = OrderStatusEvent.objects.select_related(
        "organization",
        "order",
        "order__customer",
        "order__customer__user",
    ).get(pk=status_event_id)
    copy = _order_push_copy(event.order, event.to_status, event.reason)
    if copy is None:
        return None
    notification, _created = PushNotification.objects.get_or_create(
        organization=event.organization,
        event_key=f"order-status:{event.id}",
        defaults={
            "customer": event.order.customer,
            "order": event.order,
            "status_event": event,
            "kind": copy.kind,
            "title_ar": copy.title_ar,
            "title_en": copy.title_en,
            "body_ar": copy.body_ar,
            "body_en": copy.body_en,
            "path": f"/account/orders/{event.order_id}",
        },
    )
    return notification


def enqueue_order_status_notification(status_event_id: UUID | str) -> None:
    try:
        notification = create_order_status_notification(status_event_id)
        if notification is None or notification.status != PushNotification.Status.PENDING:
            return
        from apps.notifications.tasks import send_push_notification

        send_push_notification.delay(str(notification.id))
    except Exception:
        logger.exception(
            "push_notification_enqueue_failed",
            status_event_id=str(status_event_id),
        )
