import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError

from apps.catalog.models import Brand, Category
from apps.catalog.services import (
    create_brand,
    create_category,
    get_category_tree,
    set_category_active,
    update_category,
)
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _store(slug: str) -> OrganizationSetup:
    return create_organization_with_defaults(
        organization_name_ar=f"متجر {slug}",
        organization_name_en=f"Store {slug}",
        organization_slug=slug,
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


def _category(
    store: OrganizationSetup,
    *,
    name_ar: str,
    slug: str,
    parent: Category | None = None,
    sort_order: int = 0,
) -> Category:
    return create_category(
        organization=store.organization,
        parent=parent,
        name_ar=name_ar,
        name_en=slug.replace("-", " ").title(),
        slug=slug,
        sort_order=sort_order,
    )


@pytest.mark.django_db
def test_category_supports_arbitrary_hierarchy_and_tree_output() -> None:
    store = _store("royal-market")
    cleaning = _category(store, name_ar="منظفات", slug="cleaning")
    dishes = _category(
        store,
        name_ar="تنظيف الأطباق",
        slug="dish-cleaning",
        parent=cleaning,
    )
    liquid = _category(
        store,
        name_ar="سائل جلي",
        slug="dish-liquid",
        parent=dishes,
    )

    tree = get_category_tree(store.organization)

    assert liquid.depth == 2
    assert tree[0]["slug"] == "cleaning"
    assert tree[0]["children"][0]["slug"] == "dish-cleaning"
    assert tree[0]["children"][0]["children"][0]["slug"] == "dish-liquid"


@pytest.mark.django_db
def test_category_rejects_cross_tenant_parent_and_cycles() -> None:
    first_store = _store("first-store")
    second_store = _store("second-store")
    root = _category(first_store, name_ar="منظفات", slug="cleaning")
    child = _category(
        first_store,
        name_ar="تنظيف الأطباق",
        slug="dish-cleaning",
        parent=root,
    )

    with pytest.raises(ValidationError, match="same organization"):
        _category(
            second_store,
            name_ar="قسم خاطئ",
            slug="invalid",
            parent=root,
        )

    with pytest.raises(ValidationError, match="descendants"):
        update_category(
            root,
            parent=child,
            name_ar=root.name_ar,
            name_en=root.name_en,
            slug=root.slug,
        )

    root.refresh_from_db()
    assert root.parent is None


@pytest.mark.django_db
def test_deactivating_parent_hides_subtree_and_reactivation_is_ordered() -> None:
    store = _store("royal-market")
    root = _category(store, name_ar="منظفات", slug="cleaning")
    child = _category(
        store,
        name_ar="تنظيف الأطباق",
        slug="dish-cleaning",
        parent=root,
    )

    set_category_active(root, is_active=False)
    root.refresh_from_db()
    child.refresh_from_db()
    assert not root.is_active
    assert not child.is_active
    assert get_category_tree(store.organization) == []

    with pytest.raises(ValidationError, match="parent"):
        set_category_active(child, is_active=True)

    set_category_active(root, is_active=True)
    set_category_active(child, is_active=True)
    assert get_category_tree(store.organization)[0]["children"][0]["id"] == str(child.id)


@pytest.mark.django_db
def test_category_names_are_unique_only_between_siblings() -> None:
    store = _store("royal-market")
    first_root = _category(store, name_ar="منظفات", slug="cleaning")
    second_root = _category(store, name_ar="مطبخ", slug="kitchen")
    _category(store, name_ar="سائل", slug="cleaning-liquid", parent=first_root)
    same_name_other_parent = _category(
        store,
        name_ar="سائل",
        slug="kitchen-liquid",
        parent=second_root,
    )

    assert same_name_other_parent.parent == second_root
    with pytest.raises(ValidationError):
        _category(
            store,
            name_ar="سائل",
            slug="duplicate-liquid",
            parent=first_root,
        )


@pytest.mark.django_db
def test_brand_is_independent_and_tenant_scoped() -> None:
    first_store = _store("first-store")
    second_store = _store("second-store")
    first = create_brand(
        organization=first_store.organization,
        name_ar="نورا",
        name_en="Noura",
        slug="noura",
    )
    second = create_brand(
        organization=second_store.organization,
        name_ar="نورا",
        name_en="Noura",
        slug="noura",
    )

    assert first.organization != second.organization
    assert Brand.objects.count() == 2


@pytest.mark.django_db(transaction=True)
def test_category_tree_cache_is_invalidated_after_committed_write() -> None:
    cache.clear()
    store = _store("royal-market")
    root = _category(store, name_ar="منظفات", slug="cleaning")
    assert get_category_tree(store.organization)[0]["children"] == []

    child = _category(
        store,
        name_ar="تنظيف الأطباق",
        slug="dish-cleaning",
        parent=root,
    )

    assert get_category_tree(store.organization)[0]["children"][0]["id"] == str(child.id)
