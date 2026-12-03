from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.orders.models import OrderStatusEvent
from apps.orders.realtime import broadcast_order_status_event


@receiver(
    post_save,
    sender=OrderStatusEvent,
    dispatch_uid="orders.broadcast_committed_status_event",
)
def broadcast_committed_status_event(
    sender: type[OrderStatusEvent],
    instance: OrderStatusEvent,
    created: bool,
    **kwargs: object,
) -> None:
    del sender, kwargs
    if not created:
        return
    status_event_id = instance.id
    transaction.on_commit(lambda: broadcast_order_status_event(status_event_id))
