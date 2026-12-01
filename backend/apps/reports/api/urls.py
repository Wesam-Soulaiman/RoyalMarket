from django.urls import path

from apps.reports.api.views import DashboardReportView

app_name = "reports"

urlpatterns = [
    path("dashboard/", DashboardReportView.as_view(), name="dashboard"),
]
