import json
from io import StringIO
from typing import Any
from uuid import UUID

import pytest
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.access_control.services import assign_role, create_role
from apps.accounts.models import EmployeeProfile, User
from apps.accounts.services.profiles import create_employee_profile
from apps.audit.models import AuditLog
from apps.catalog.models import Brand, Category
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


def _employee(store: OrganizationSetup, sequence: int) -> EmployeeProfile:
    user = User.objects.create_user(
        phone_number=f"+96397710{sequence:04d}",
        full_name=f"Employee {sequence}",
    )
    return create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code=f"EMP-{sequence:04d}",
    )


def _catalog_manager(store: OrganizationSetup) -> EmployeeProfile:
    employee = _employee(store, 1)
    role = create_role(
        organization=store.organization,
        name_ar="مدير الكتالوج",
        name_en="Catalog manager",
        permission_codes=("catalog.manage", "catalog.view"),
    )
    assign_role(employee=employee, role=role)
    return employee


def _seed_permissions() -> None:
    call_command("seed_permissions", stdout=StringIO())


def _json_request(
    client: Client,
    method: str,
    url: str,
    data: dict[str, object],
) -> Any:
    return getattr(client, method)(
        url,
        data=json.dumps(data),
        content_type="application/json",
    )


@pytest.mark.django_db
def test_category_api_builds_tree_and_cascades_visibility() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager = _catalog_manager(store)
    client = Client()
    client.force_login(manager.user)
    list_url = reverse(
        "catalog-api:category-list",
        kwargs={"organization_id": store.organization.id},
    )

    root_response = _json_request(
        client,
        "post",
        list_url,
        {"name_ar": "منظفات", "name_en": "Cleaning", "slug": "cleaning"},
    )
    assert root_response.status_code == 201
    root_id = UUID(root_response.json()["id"])
    child_response = _json_request(
        client,
        "post",
        list_url,
        {
            "parent_id": str(root_id),
            "name_ar": "تنظيف الأطباق",
            "name_en": "Dish cleaning",
            "slug": "dish-cleaning",
        },
    )
    assert child_response.status_code == 201
    child_id = UUID(child_response.json()["id"])

    tree_url = reverse(
        "catalog-api:category-tree",
        kwargs={"organization_id": store.organization.id},
    )
    tree = client.get(tree_url).json()
    assert tree[0]["id"] == str(root_id)
    assert tree[0]["children"][0]["id"] == str(child_id)

    detail_url = reverse(
        "catalog-api:category-detail",
        kwargs={"organization_id": store.organization.id, "category_id": root_id},
    )
    cycle_response = _json_request(
        client,
        "patch",
        detail_url,
        {"parent_id": str(child_id)},
    )
    assert cycle_response.status_code == 400

    status_url = reverse(
        "catalog-api:category-status",
        kwargs={"organization_id": store.organization.id, "category_id": root_id},
    )
    assert _json_request(client, "put", status_url, {"is_active": False}).status_code == 200
    assert client.get(tree_url).json() == []
    inactive_tree = client.get(tree_url, {"include_inactive": "true"}).json()
    assert inactive_tree[0]["children"][0]["id"] == str(child_id)
    assert not Category.objects.get(id=child_id).is_active
    assert AuditLog.objects.filter(
        actor=manager,
        action="catalog.category.deactivated",
        resource_id=str(root_id),
    ).exists()


@pytest.mark.django_db
def test_category_api_rejects_parent_from_another_tenant() -> None:
    _seed_permissions()
    first_store = _store("first-store")
    second_store = _store("second-store")
    manager = _catalog_manager(first_store)
    foreign = Category.objects.create(
        organization=second_store.organization,
        name_ar="خارجي",
        name_en="Foreign",
        slug="foreign",
    )
    client = Client()
    client.force_login(manager.user)
    url = reverse(
        "catalog-api:category-list",
        kwargs={"organization_id": first_store.organization.id},
    )

    response = _json_request(
        client,
        "post",
        url,
        {
            "parent_id": str(foreign.id),
            "name_ar": "قسم",
            "name_en": "Category",
            "slug": "category",
        },
    )

    assert response.status_code == 404


@pytest.mark.django_db
def test_catalog_api_enforces_permission_code() -> None:
    _seed_permissions()
    store = _store("royal-market")
    employee = _employee(store, 1)
    role = create_role(
        organization=store.organization,
        name_ar="اسم مضلل",
        name_en="Catalog manager",
        permission_codes=("products.view",),
    )
    assign_role(employee=employee, role=role)
    client = Client()
    client.force_login(employee.user)
    url = reverse(
        "catalog-api:category-list",
        kwargs={"organization_id": store.organization.id},
    )

    assert client.get(url).status_code == 403


@pytest.mark.django_db
def test_brand_api_crud_status_and_audit() -> None:
    _seed_permissions()
    store = _store("royal-market")
    manager = _catalog_manager(store)
    client = Client()
    client.force_login(manager.user)
    list_url = reverse(
        "catalog-api:brand-list",
        kwargs={"organization_id": store.organization.id},
    )

    create_response = _json_request(
        client,
        "post",
        list_url,
        {"name_ar": "نورا", "name_en": "Noura", "slug": "noura"},
    )
    assert create_response.status_code == 201
    brand_id = UUID(create_response.json()["id"])
    assert client.get(list_url).json()["count"] == 1

    detail_url = reverse(
        "catalog-api:brand-detail",
        kwargs={"organization_id": store.organization.id, "brand_id": brand_id},
    )
    patch_response = _json_request(
        client,
        "patch",
        detail_url,
        {"description_ar": "منتجات تنظيف"},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["description_ar"] == "منتجات تنظيف"

    status_url = reverse(
        "catalog-api:brand-status",
        kwargs={"organization_id": store.organization.id, "brand_id": brand_id},
    )
    status_response = _json_request(client, "put", status_url, {"is_active": False})
    assert status_response.status_code == 200
    assert status_response.json()["is_active"] is False
    assert not Brand.objects.get(id=brand_id).is_active
    assert AuditLog.objects.filter(
        actor=manager,
        action="catalog.brand.updated",
        resource_id=str(brand_id),
    ).exists()
