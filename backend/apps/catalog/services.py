from collections import defaultdict, deque
from collections.abc import Iterable
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import EmployeeProfile
from apps.audit.services import AuditContext, record_audit_event
from apps.catalog.cache import (
    get_cached_category_tree,
    invalidate_category_tree_cache,
    set_cached_category_tree,
)
from apps.catalog.models import Brand, Category
from apps.organizations.models import Organization


def _category_values(category: Category) -> dict[str, object]:
    return {
        "parent_id": category.parent_id,
        "name_ar": category.name_ar,
        "name_en": category.name_en,
        "slug": category.slug,
        "description_ar": category.description_ar,
        "description_en": category.description_en,
        "sort_order": category.sort_order,
        "is_active": category.is_active,
    }


def _brand_values(brand: Brand) -> dict[str, object]:
    return {
        "name_ar": brand.name_ar,
        "name_en": brand.name_en,
        "slug": brand.slug,
        "description_ar": brand.description_ar,
        "description_en": brand.description_en,
        "sort_order": brand.sort_order,
        "is_active": brand.is_active,
    }


def _validate_parent(organization: Organization, parent: Category | None) -> None:
    if parent is None:
        return
    if parent.organization_id != organization.id:
        raise ValidationError(
            {"parent_id": "The parent category must belong to the same organization."}
        )
    if not parent.is_active:
        raise ValidationError({"parent_id": "The parent category must be active."})


@transaction.atomic
def create_category(
    *,
    organization: Organization,
    parent: Category | None,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Category:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    _validate_parent(locked_organization, parent)
    category = Category(
        organization=locked_organization,
        parent=parent,
        name_ar=name_ar,
        name_en=name_en,
        slug=slug,
        description_ar=description_ar,
        description_en=description_en,
        sort_order=sort_order,
    )
    category.full_clean()
    category.save()
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="catalog.category.created",
        resource_type="catalog.category",
        resource_id=category.id,
        new_values=_category_values(category),
        context=audit_context,
    )
    invalidate_category_tree_cache(locked_organization.id)
    return category


@transaction.atomic
def update_category(
    category: Category,
    *,
    parent: Category | None,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Category:
    locked_organization = Organization.objects.select_for_update().get(pk=category.organization_id)
    locked_category = Category.objects.select_for_update().get(
        pk=category.pk,
        organization=locked_organization,
    )
    _validate_parent(locked_organization, parent)
    old_values = _category_values(locked_category)
    locked_category.parent = parent
    locked_category.name_ar = name_ar
    locked_category.name_en = name_en
    locked_category.slug = slug
    locked_category.description_ar = description_ar
    locked_category.description_en = description_en
    locked_category.sort_order = sort_order
    locked_category.full_clean()
    locked_category.save(
        update_fields=(
            "parent",
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "sort_order",
            "updated_at",
        )
    )
    new_values = _category_values(locked_category)
    if old_values != new_values:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="catalog.category.updated",
            resource_type="catalog.category",
            resource_id=locked_category.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
        invalidate_category_tree_cache(locked_organization.id)
    return locked_category


def _category_subtree_ids(
    root_id: UUID,
    relationships: Iterable[tuple[UUID, UUID | None]],
) -> set[UUID]:
    children: dict[UUID, list[UUID]] = defaultdict(list)
    for category_id, parent_id in relationships:
        if parent_id is not None:
            children[parent_id].append(category_id)

    result: set[UUID] = set()
    queue = deque([root_id])
    while queue:
        category_id = queue.popleft()
        if category_id in result:
            continue
        result.add(category_id)
        queue.extend(children.get(category_id, ()))
    return result


@transaction.atomic
def set_category_active(
    category: Category,
    *,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Category:
    locked_organization = Organization.objects.select_for_update().get(pk=category.organization_id)
    locked_category = Category.objects.select_for_update().get(
        pk=category.pk,
        organization=locked_organization,
    )
    if locked_category.is_active == is_active:
        return locked_category

    if is_active:
        if locked_category.parent is not None and not locked_category.parent.is_active:
            raise ValidationError(
                {"is_active": "Activate the parent category before this category."}
            )
        affected_count = 1
        locked_category.is_active = True
        locked_category.save(update_fields=("is_active", "updated_at"))
    else:
        relationships = Category.objects.filter(organization=locked_organization).values_list(
            "id", "parent_id"
        )
        subtree_ids = _category_subtree_ids(locked_category.id, relationships)
        affected_count = Category.objects.filter(
            organization=locked_organization,
            id__in=subtree_ids,
            is_active=True,
        ).update(is_active=False, updated_at=timezone.now())
        locked_category.is_active = False

    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=("catalog.category.activated" if is_active else "catalog.category.deactivated"),
        resource_type="catalog.category",
        resource_id=locked_category.id,
        old_values={"is_active": not is_active},
        new_values={"is_active": is_active},
        metadata={"affected_category_count": affected_count},
        context=audit_context,
    )
    invalidate_category_tree_cache(locked_organization.id)
    return locked_category


def get_category_tree(
    organization: Organization,
    *,
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    cached = get_cached_category_tree(
        organization.id,
        include_inactive=include_inactive,
    )
    if cached is not None:
        return cached

    categories = Category.objects.filter(organization=organization)
    if not include_inactive:
        categories = categories.filter(is_active=True)
    categories = categories.order_by("sort_order", "name_ar", "id")

    nodes: dict[UUID, dict[str, Any]] = {}
    parent_ids: dict[UUID, UUID | None] = {}
    for category in categories:
        nodes[category.id] = {
            "id": str(category.id),
            "parent_id": str(category.parent_id) if category.parent_id else None,
            "name_ar": category.name_ar,
            "name_en": category.name_en,
            "slug": category.slug,
            "description_ar": category.description_ar,
            "description_en": category.description_en,
            "sort_order": category.sort_order,
            "is_active": category.is_active,
            "children": [],
        }
        parent_ids[category.id] = category.parent_id

    roots: list[dict[str, Any]] = []
    for category_id, node in nodes.items():
        parent_id = parent_ids[category_id]
        if parent_id is None:
            roots.append(node)
        elif parent_id in nodes:
            nodes[parent_id]["children"].append(node)

    set_cached_category_tree(
        organization.id,
        roots,
        include_inactive=include_inactive,
    )
    return roots


@transaction.atomic
def create_brand(
    *,
    organization: Organization,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Brand:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    brand = Brand(
        organization=locked_organization,
        name_ar=name_ar,
        name_en=name_en,
        slug=slug,
        description_ar=description_ar,
        description_en=description_en,
        sort_order=sort_order,
    )
    brand.full_clean()
    brand.save()
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="catalog.brand.created",
        resource_type="catalog.brand",
        resource_id=brand.id,
        new_values=_brand_values(brand),
        context=audit_context,
    )
    return brand


@transaction.atomic
def update_brand(
    brand: Brand,
    *,
    name_ar: str,
    name_en: str,
    slug: str,
    description_ar: str = "",
    description_en: str = "",
    sort_order: int = 0,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Brand:
    locked_organization = Organization.objects.select_for_update().get(pk=brand.organization_id)
    locked_brand = Brand.objects.select_for_update().get(
        pk=brand.pk,
        organization=locked_organization,
    )
    old_values = _brand_values(locked_brand)
    locked_brand.name_ar = name_ar
    locked_brand.name_en = name_en
    locked_brand.slug = slug
    locked_brand.description_ar = description_ar
    locked_brand.description_en = description_en
    locked_brand.sort_order = sort_order
    locked_brand.full_clean()
    locked_brand.save(
        update_fields=(
            "name_ar",
            "name_en",
            "slug",
            "description_ar",
            "description_en",
            "sort_order",
            "updated_at",
        )
    )
    new_values = _brand_values(locked_brand)
    if old_values != new_values:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="catalog.brand.updated",
            resource_type="catalog.brand",
            resource_id=locked_brand.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked_brand


@transaction.atomic
def set_brand_active(
    brand: Brand,
    *,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Brand:
    locked_organization = Organization.objects.select_for_update().get(pk=brand.organization_id)
    locked_brand = Brand.objects.select_for_update().get(
        pk=brand.pk,
        organization=locked_organization,
    )
    if locked_brand.is_active == is_active:
        return locked_brand
    old_is_active = locked_brand.is_active
    locked_brand.is_active = is_active
    locked_brand.save(update_fields=("is_active", "updated_at"))
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=("catalog.brand.activated" if is_active else "catalog.brand.deactivated"),
        resource_type="catalog.brand",
        resource_id=locked_brand.id,
        old_values={"is_active": old_is_active},
        new_values={"is_active": is_active},
        context=audit_context,
    )
    return locked_brand
