from datetime import date
from typing import cast
from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import OrganizationAPIView
from apps.access_control.services import employee_has_permission
from apps.reports.api.serializers import (
    DashboardReportQuerySerializer,
    DashboardReportSerializer,
)
from apps.reports.services import build_dashboard_report, resolve_report_period


class DashboardReportView(OrganizationAPIView):
    required_permissions = {"GET": "reports.view_sales"}

    @extend_schema(
        parameters=[DashboardReportQuerySerializer],
        responses={status.HTTP_200_OK: DashboardReportSerializer},
    )
    def get(self, request: Request, organization_id: UUID) -> Response:
        query = DashboardReportQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        period = resolve_report_period(
            cast(str, query.validated_data["period"]),
            date_from=cast(date | None, query.validated_data.get("date_from")),
            date_to=cast(date | None, query.validated_data.get("date_to")),
        )
        include_profit = employee_has_permission(
            self.employee_profile,
            "reports.view_profit",
        )
        cache_key = (
            f"reports:dashboard:v3:{organization_id}:{period.preset}:"
            f"{period.date_from.isoformat()}:{period.date_to.isoformat()}:"
            f"profit={int(include_profit)}"
        )
        data = cache.get(cache_key)
        if data is None:
            data = build_dashboard_report(
                organization_id,
                period,
                include_profit=include_profit,
            )
            cache.set(
                cache_key,
                data,
                timeout=settings.REPORT_DASHBOARD_CACHE_TIMEOUT,
            )
        return Response(DashboardReportSerializer(data).data)
