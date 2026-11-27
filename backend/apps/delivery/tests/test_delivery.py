import json
from decimal import Decimal
from io import StringIO
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.access_control.services import assign_role, create_role
from apps.audit.models import AuditLog
from apps.delivery.models import DeliveryAssignment
from apps.delivery.services import (
    assign_order_delivery,
    complete_delivery,
    fail_delivery,
    start_delivery,
)
from apps.orders.models import Order, OrderStatusEvent
from apps.orders.tests.test_orders import _employee, _store


def _seed_assignment(slug: str) -> tuple[Any, Any, DeliveryAssignment]:
    store = _store(slug)
    manager = _employee(store)
    call_command(
        "seed_delivery",
        organization_slug=store.organization.slug,
        stdout=StringIO(),
    )
    assignment = DeliveryAssignment.objects.select_related("driver", "order").get(
        organization=store.organization
    )
    return store, manager, assignment


def _json_request(client: Client, method: str, url: str, data: dict[str, object]) -> Any:
    return getattr(client, method)(url, data=json.dumps(data), content_type="application/json")


@pytest.mark.django_db
def test_delivery_lifecycle_records_collection_and_is_idempotent() -> None:
    _store_setup, _manager, assignment = _seed_assignment("delivery-lifecycle")
    driver = assignment.driver
    started = start_delivery(assignment, performed_by=driver)
    assert started.status == DeliveryAssignment.Status.OUT_FOR_DELIVERY
    started.order.refresh_from_db()
    assert started.order.status == Order.Status.OUT_FOR_DELIVERY

    delivered = complete_delivery(
        started,
        collected_amount_syp=started.amount_due_syp,
        collection_note="",
        performed_by=driver,
    )
    delivered.order.refresh_from_db()
    assert delivered.status == DeliveryAssignment.Status.DELIVERED
    assert delivered.order.status == Order.Status.DELIVERED
    assert delivered.collected_amount_syp == delivered.amount_due_syp
    assert delivered.collection_difference_syp == Decimal("0.00")
    repeated = complete_delivery(
        delivered,
        collected_amount_syp=delivered.amount_due_syp,
        collection_note="",
        performed_by=driver,
    )
    assert repeated.id == delivered.id
    assert (
        OrderStatusEvent.objects.filter(
            order=delivered.order,
            to_status=Order.Status.DELIVERED,
        ).count()
        == 1
    )
    assert (
        AuditLog.objects.filter(
            action="delivery.assignment.completed",
            resource_id=delivered.id,
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_failed_delivery_can_be_reassigned_and_collection_variance_needs_note() -> None:
    _store_setup, manager, assignment = _seed_assignment("delivery-retry")
    driver = assignment.driver
    failed = fail_delivery(
        assignment,
        reason="Customer did not answer",
        performed_by=driver,
    )
    failed.order.refresh_from_db()
    assert failed.status == DeliveryAssignment.Status.FAILED
    assert failed.order.status == Order.Status.DELIVERY_FAILED

    retried = assign_order_delivery(
        failed.order,
        driver=driver,
        performed_by=manager,
    )
    retried.order.refresh_from_db()
    assert retried.status == DeliveryAssignment.Status.ASSIGNED
    assert retried.order.status == Order.Status.READY
    started = start_delivery(retried, performed_by=driver)
    with pytest.raises(ValidationError, match="collection amount difference"):
        complete_delivery(
            started,
            collected_amount_syp=started.amount_due_syp - Decimal("1000.00"),
            collection_note="",
            performed_by=driver,
        )
    delivered = complete_delivery(
        started,
        collected_amount_syp=started.amount_due_syp - Decimal("1000.00"),
        collection_note="Customer paid one thousand less",
        performed_by=driver,
    )
    assert delivered.collection_difference_syp == Decimal("-1000.00")


@pytest.mark.django_db
def test_delivery_api_limits_driver_to_assigned_orders() -> None:
    store, manager, assignment = _seed_assignment("delivery-api")
    manager_role = create_role(
        organization=store.organization,
        name_ar="Delivery manager",
        name_en="Delivery manager",
        permission_codes=("orders.assign_delivery",),
    )
    assign_role(employee=manager, role=manager_role)
    manager_client = Client()
    manager_client.force_login(manager.user)
    list_url = reverse(
        "delivery-api:assignment-list",
        kwargs={"organization_id": store.organization.id},
    )
    assert manager_client.get(list_url).status_code == 200
    drivers_url = reverse(
        "delivery-api:driver-list",
        kwargs={"organization_id": store.organization.id},
    )
    assert manager_client.get(drivers_url).json()["count"] >= 1

    driver_client = Client()
    driver_client.force_login(assignment.driver.user)
    assert driver_client.get(list_url).status_code == 403
    my_url = reverse(
        "delivery-api:my-assignments",
        kwargs={"organization_id": store.organization.id},
    )
    my_response = driver_client.get(my_url)
    assert my_response.status_code == 200
    assert my_response.json()["count"] == 1
    start_url = reverse(
        "delivery-api:assignment-start",
        kwargs={
            "organization_id": store.organization.id,
            "assignment_id": assignment.id,
        },
    )
    assert _json_request(driver_client, "post", start_url, {}).status_code == 200
    complete_url = reverse(
        "delivery-api:assignment-complete",
        kwargs={
            "organization_id": store.organization.id,
            "assignment_id": assignment.id,
        },
    )
    complete_response = _json_request(
        driver_client,
        "post",
        complete_url,
        {"collected_amount_syp": str(assignment.amount_due_syp), "collection_note": ""},
    )
    assert complete_response.status_code == 200
    assert complete_response.json()["status"] == "delivered"


@pytest.mark.django_db
def test_delivery_seeder_is_idempotent() -> None:
    store = _store("delivery-seed")
    _employee(store)
    call_command("seed_delivery", organization_slug=store.organization.slug, stdout=StringIO())
    first = (
        DeliveryAssignment.objects.filter(organization=store.organization).count(),
        AuditLog.objects.filter(
            organization=store.organization,
            action="delivery.assignment.created",
        ).count(),
    )
    call_command("seed_delivery", organization_slug=store.organization.slug, stdout=StringIO())
    second = (
        DeliveryAssignment.objects.filter(organization=store.organization).count(),
        AuditLog.objects.filter(
            organization=store.organization,
            action="delivery.assignment.created",
        ).count(),
    )
    assert first == second == (1, 1)
