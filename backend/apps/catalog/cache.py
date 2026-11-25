from typing import Any
from uuid import UUID

import structlog
from django.conf import settings
from django.core.cache import cache
from django.db import transaction

logger = structlog.get_logger(__name__)
CATEGORY_TREE_TTL_SECONDS = 300


def category_tree_cache_key(organization_id: UUID, *, include_inactive: bool) -> str:
    scope = "all" if include_inactive else "active"
    return f"royalmarket:{settings.APP_ENV}:{organization_id}:v1:category-tree:{scope}"


def get_cached_category_tree(
    organization_id: UUID,
    *,
    include_inactive: bool,
) -> list[dict[str, Any]] | None:
    key = category_tree_cache_key(
        organization_id,
        include_inactive=include_inactive,
    )
    try:
        value = cache.get(key)
    except Exception:
        logger.exception("category_tree_cache_read_failed", organization_id=str(organization_id))
        return None
    return value if isinstance(value, list) else None


def set_cached_category_tree(
    organization_id: UUID,
    tree: list[dict[str, Any]],
    *,
    include_inactive: bool,
) -> None:
    key = category_tree_cache_key(
        organization_id,
        include_inactive=include_inactive,
    )
    try:
        cache.set(key, tree, timeout=CATEGORY_TREE_TTL_SECONDS)
    except Exception:
        logger.exception("category_tree_cache_write_failed", organization_id=str(organization_id))


def invalidate_category_tree_cache(organization_id: UUID) -> None:
    keys = [
        category_tree_cache_key(organization_id, include_inactive=False),
        category_tree_cache_key(organization_id, include_inactive=True),
    ]

    def delete_keys() -> None:
        try:
            cache.delete_many(keys)
        except Exception:
            logger.exception(
                "category_tree_cache_invalidation_failed",
                organization_id=str(organization_id),
            )

    delete_keys()
    transaction.on_commit(delete_keys)
