from typing import Any, cast

from config.settings import base as base_settings


def test_channel_redis_read_timeout_exceeds_blocking_receive_window() -> None:
    channel_config = cast(dict[str, Any], base_settings.CHANNEL_LAYERS["default"]["CONFIG"])
    hosts = cast(list[dict[str, Any]], channel_config["hosts"])

    assert hosts[0]["socket_timeout"] > 5
    assert hosts[0]["socket_connect_timeout"] > 0
    assert hosts[0]["health_check_interval"] > 0
