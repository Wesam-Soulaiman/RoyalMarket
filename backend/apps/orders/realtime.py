from uuid import UUID

import structlog
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer  # type: ignore[import-untyped]

from apps.orders.models import OrderStatusEvent

logger = structlog.get_logger(__name__)


def order_group_name(organization_id: UUID) -> str:
    return f"orders_{organization_id.hex}"


def broadcast_order_status_event(status_event_id: UUID) -> None:
    """Publish a committed order event without affecting the business transaction."""

    try:
        status_event = (
            OrderStatusEvent.objects.select_related("order")
            .only(
                "id",
                "organization_id",
                "from_status",
                "to_status",
                "created_at",
                "order__id",
                "order__order_number",
                "order__status",
                "order__customer_name",
                "order__total_syp",
                "order__final_total_syp",
                "order__updated_at",
            )
            .get(pk=status_event_id)
        )
        channel_layer = get_channel_layer()
        if channel_layer is None:
            logger.warning(
                "order_realtime_channel_layer_unavailable",
                status_event_id=str(status_event_id),
            )
            return

        order = status_event.order
        total_syp = order.final_total_syp if order.final_total_syp is not None else order.total_syp
        message = {
            "type": "order.event",
            "version": 1,
            "event_id": str(status_event.id),
            "event_kind": "created" if not status_event.from_status else "status_changed",
            "organization_id": str(status_event.organization_id),
            "occurred_at": status_event.created_at.isoformat(),
            "order": {
                "id": str(order.id),
                "order_number": order.order_number,
                "status": order.status,
                "previous_status": status_event.from_status or None,
                "customer_name": order.customer_name,
                "total_syp": str(total_syp),
                "updated_at": order.updated_at.isoformat(),
            },
        }
        async_to_sync(channel_layer.group_send)(
            order_group_name(status_event.organization_id),
            {"type": "orders.event", "message": message},
        )
    except Exception:
        logger.exception(
            "order_realtime_broadcast_failed",
            status_event_id=str(status_event_id),
        )
