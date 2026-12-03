# mypy: disable-error-code="no-untyped-call"

import json
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from asgiref.sync import async_to_sync
from asgiref.testing import ApplicationCommunicator
from channels.layers import get_channel_layer  # type: ignore[import-untyped]
from django.test import override_settings

from apps.orders.consumers import OrderEventsConsumer
from apps.orders.realtime import order_group_name


@override_settings(CHANNEL_LAYERS={"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}})
@pytest.mark.django_db(transaction=True)
def test_order_consumer_authorizes_joins_group_and_answers_heartbeat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    organization_id = uuid4()
    user_id = uuid4()

    async def allow_orders(_user_id: UUID, _organization_id: UUID) -> bool:
        return True

    monkeypatch.setattr("apps.orders.consumers._can_view_orders", allow_orders)

    async def scenario() -> None:
        communicator = ApplicationCommunicator(
            OrderEventsConsumer.as_asgi(),
            {
                "type": "websocket",
                "path": f"/ws/organizations/{organization_id}/orders/",
                "headers": [],
                "query_string": b"",
                "subprotocols": [],
                "user": SimpleNamespace(id=user_id, is_authenticated=True),
                "url_route": {"kwargs": {"organization_id": organization_id}},
            },
        )
        await communicator.send_input({"type": "websocket.connect"})
        assert (await communicator.receive_output()) == {
            "type": "websocket.accept",
            "subprotocol": None,
        }
        ready_output = await communicator.receive_output()
        ready_message = json.loads(ready_output["text"])
        assert ready_message["type"] == "connection.ready"
        assert ready_message["organization_id"] == str(organization_id)

        channel_layer = get_channel_layer()
        assert channel_layer is not None
        await channel_layer.group_send(
            order_group_name(organization_id),
            {
                "type": "orders.event",
                "message": {"type": "order.event", "event_id": "event-1"},
            },
        )
        event_output = await communicator.receive_output()
        assert json.loads(event_output["text"])["event_id"] == "event-1"

        await communicator.send_input(
            {
                "type": "websocket.receive",
                "text": json.dumps({"type": "ping", "sent_at": "2026-12-03T12:00:00Z"}),
            }
        )
        pong_output = await communicator.receive_output()
        assert json.loads(pong_output["text"]) == {
            "type": "pong",
            "sent_at": "2026-12-03T12:00:00Z",
        }
        await communicator.send_input({"type": "websocket.disconnect", "code": 1000})
        await communicator.wait()

    async_to_sync(scenario)()


@override_settings(CHANNEL_LAYERS={"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}})
@pytest.mark.django_db(transaction=True)
def test_order_consumer_rejects_employee_without_orders_view(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def deny_orders(_user_id: UUID, _organization_id: UUID) -> bool:
        return False

    monkeypatch.setattr("apps.orders.consumers._can_view_orders", deny_orders)

    async def scenario() -> None:
        organization_id = uuid4()
        communicator = ApplicationCommunicator(
            OrderEventsConsumer.as_asgi(),
            {
                "type": "websocket",
                "path": f"/ws/organizations/{organization_id}/orders/",
                "headers": [],
                "query_string": b"",
                "subprotocols": [],
                "user": SimpleNamespace(id=uuid4(), is_authenticated=True),
                "url_route": {"kwargs": {"organization_id": organization_id}},
            },
        )
        await communicator.send_input({"type": "websocket.connect"})
        assert await communicator.receive_output() == {"type": "websocket.close", "code": 4403}
        await communicator.wait()

    async_to_sync(scenario)()
