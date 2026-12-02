from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.promotions.models import Promotion


def _active_key(organization_id: UUID) -> str:
    return f"promotions:active:v1:{organization_id}"


def active_promotion_ids(organization_id: UUID) -> list[str]:
    key = _active_key(organization_id)
    cached = cache.get(key)
    if isinstance(cached, list) and all(isinstance(value, str) for value in cached):
        return cached
    now = timezone.now()
    values = [
        str(value)
        for value in Promotion.objects.filter(
            organization_id=organization_id,
            is_active=True,
            starts_at__lte=now,
            ends_at__gt=now,
        )
        .order_by("priority", "id")
        .values_list("id", flat=True)
    ]
    cache.set(key, values, timeout=settings.PROMOTIONS_CACHE_TIMEOUT)
    return values


def invalidate_promotions_cache(organization_id: UUID) -> None:
    cache.delete(_active_key(organization_id))
