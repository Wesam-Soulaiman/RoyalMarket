from uuid import uuid4

import structlog
from django.core.cache import cache
from django.db import connection
from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET

logger = structlog.get_logger(__name__)


@require_GET
def liveness(_request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok"})


@require_GET
def readiness(_request: HttpRequest) -> JsonResponse:
    checks = {
        "database": _database_is_ready(),
        "redis": _redis_is_ready(),
    }
    is_ready = all(checks.values())

    return JsonResponse(
        {
            "status": "ok" if is_ready else "unavailable",
            "checks": checks,
        },
        status=200 if is_ready else 503,
    )


def _database_is_ready() -> bool:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            result: tuple[int] | None = cursor.fetchone()
            return result == (1,)
    except Exception:
        logger.exception("database_readiness_check_failed")
        return False


def _redis_is_ready() -> bool:
    cache_key = f"health:ready:{uuid4()}"

    try:
        cache.set(cache_key, "ok", timeout=5)
        cached_value: object = cache.get(cache_key)
        is_ready = cached_value == "ok"
        cache.delete(cache_key)
        return is_ready
    except Exception:
        logger.exception("redis_readiness_check_failed")
        return False
