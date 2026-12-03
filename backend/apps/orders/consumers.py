from typing import Any
from uuid import UUID

from channels.db import database_sync_to_async  # type: ignore[import-untyped]
from channels.generic.websocket import AsyncJsonWebsocketConsumer  # type: ignore[import-untyped]
from django.utils import timezone

from apps.access_control.services import employee_has_permission
from apps.accounts.models import EmployeeProfile
from apps.orders.realtime import order_group_name


@database_sync_to_async  # type: ignore[untyped-decorator]
def _can_view_orders(user_id: UUID, organization_id: UUID) -> bool:
    employee = (
        EmployeeProfile.objects.select_related("organization", "user")
        .filter(
            organization_id=organization_id,
            organization__is_active=True,
            user_id=user_id,
            user__is_active=True,
            is_active=True,
        )
        .first()
    )
    return employee is not None and employee_has_permission(employee, "orders.view")


class OrderEventsConsumer(AsyncJsonWebsocketConsumer):  # type: ignore[misc]
    group_name: str | None = None

    async def connect(self) -> None:
        user = self.scope.get("user")
        user_id = getattr(user, "id", None)
        if user_id is None or not bool(getattr(user, "is_authenticated", False)):
            await self.close(code=4401)
            return

        organization_id = self.scope["url_route"]["kwargs"]["organization_id"]
        if not isinstance(organization_id, UUID):
            organization_id = UUID(str(organization_id))
        if not await _can_view_orders(user_id, organization_id):
            await self.close(code=4403)
            return

        self.group_name = order_group_name(organization_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json(
            {
                "type": "connection.ready",
                "version": 1,
                "organization_id": str(organization_id),
                "connected_at": timezone.now().isoformat(),
            }
        )

    async def disconnect(self, close_code: int) -> None:
        del close_code
        if self.group_name is not None:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content: Any, **kwargs: Any) -> None:
        del kwargs
        if isinstance(content, dict) and content.get("type") == "ping":
            await self.send_json({"type": "pong", "sent_at": content.get("sent_at")})

    async def orders_event(self, event: dict[str, Any]) -> None:
        message = event.get("message")
        if isinstance(message, dict):
            await self.send_json(message)
