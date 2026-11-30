from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import UploadedFile
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import (
    OrganizationAPIView,
    audit_context_from_request,
    raise_api_validation_error,
)
from apps.catalog.api.serializers import (
    ProductBulkUpdateSerializer,
    ProductExcelImportSerializer,
)
from apps.catalog.spreadsheet_services import (
    apply_bulk_update,
    apply_product_import,
    build_bulk_update_workbook,
    build_product_import_template,
    preview_bulk_update,
    preview_product_import,
)


class SpreadsheetResultSerializer(serializers.Serializer[Any]):
    summary = serializers.DictField()
    rows = serializers.ListField(child=serializers.DictField())


def _excel_response(content: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response


def _upload_content(upload: UploadedFile) -> bytes:
    return b"".join(upload.chunks())


class ProductBulkUpdateView(OrganizationAPIView):
    required_permissions = {"GET": "products.bulk_update", "POST": "products.bulk_update"}
    parser_classes = (MultiPartParser, FormParser)

    @extend_schema(
        responses={
            (
                status.HTTP_200_OK,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ): OpenApiTypes.BINARY
        }
    )
    def get(self, request: Request, organization_id: UUID) -> HttpResponse:
        del request, organization_id
        return _excel_response(
            build_bulk_update_workbook(self.organization),
            f"{self.organization.slug}-bulk-product-update.xlsx",
        )

    @extend_schema(
        request=ProductBulkUpdateSerializer,
        responses={status.HTTP_200_OK: SpreadsheetResultSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = ProductBulkUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        content = _upload_content(cast(UploadedFile, data["file"]))
        try:
            if cast(bool, data.get("apply", False)):
                result = apply_bulk_update(
                    self.organization,
                    content,
                    reason=cast(str, data.get("reason", "")),
                    performed_by=self.employee_profile,
                    audit_context=audit_context_from_request(request),
                )
            else:
                result = preview_bulk_update(self.organization, content)
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(result)


class ProductExcelImportView(OrganizationAPIView):
    required_permissions = {"GET": "products.import", "POST": "products.import"}
    parser_classes = (MultiPartParser, FormParser)

    @extend_schema(
        responses={
            (
                status.HTTP_200_OK,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ): OpenApiTypes.BINARY
        }
    )
    def get(self, request: Request, organization_id: UUID) -> HttpResponse:
        del request, organization_id
        return _excel_response(
            build_product_import_template(self.organization),
            f"{self.organization.slug}-new-products-template.xlsx",
        )

    @extend_schema(
        request=ProductExcelImportSerializer,
        responses={status.HTTP_200_OK: SpreadsheetResultSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = ProductExcelImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        content = _upload_content(cast(UploadedFile, data["file"]))
        try:
            if cast(bool, data.get("apply", False)):
                result = apply_product_import(
                    self.organization,
                    content,
                    performed_by=self.employee_profile,
                    audit_context=audit_context_from_request(request),
                )
            else:
                result = preview_product_import(self.organization, content)
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(result)
