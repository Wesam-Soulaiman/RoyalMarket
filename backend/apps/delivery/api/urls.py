from django.urls import path

from apps.delivery.api.views import (
    DeliveryAssignmentListCreateView,
    DeliveryCompleteView,
    DeliveryDriverListView,
    DeliveryFailView,
    DeliveryMyAssignmentsView,
    DeliveryReadyOrdersView,
    DeliveryStartView,
    DeliverySummaryView,
)

app_name = "delivery-api"

urlpatterns = [
    path("summary/", DeliverySummaryView.as_view(), name="summary"),
    path("drivers/", DeliveryDriverListView.as_view(), name="driver-list"),
    path("ready-orders/", DeliveryReadyOrdersView.as_view(), name="ready-orders"),
    path("assignments/", DeliveryAssignmentListCreateView.as_view(), name="assignment-list"),
    path("my-assignments/", DeliveryMyAssignmentsView.as_view(), name="my-assignments"),
    path(
        "assignments/<uuid:assignment_id>/start/",
        DeliveryStartView.as_view(),
        name="assignment-start",
    ),
    path(
        "assignments/<uuid:assignment_id>/complete/",
        DeliveryCompleteView.as_view(),
        name="assignment-complete",
    ),
    path(
        "assignments/<uuid:assignment_id>/fail/",
        DeliveryFailView.as_view(),
        name="assignment-fail",
    ),
]
