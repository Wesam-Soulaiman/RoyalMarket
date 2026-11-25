from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from apps.access_control.api.base import (
    OrganizationAPIView,
    audit_context_from_request,
    raise_api_validation_error,
)
from apps.catalog.api.serializers import (
    BrandSerializer,
    BrandUpdateSerializer,
    BrandWriteSerializer,
    CatalogStatusSerializer,
    CategorySerializer,
    CategoryTreeNodeSerializer,
    CategoryUpdateSerializer,
    CategoryWriteSerializer,
)
from apps.catalog.models import Brand, Category
from apps.catalog.services import (
    create_brand,
    create_category,
    get_category_tree,
    set_brand_active,
    set_category_active,
    update_brand,
    update_category,
)
from apps.common.pagination import StandardPageNumberPagination


def _paginated_response(
    *,
    request: Request,
    view: OrganizationAPIView,
    queryset: QuerySet[Any],
    serializer_class: type[Any],
) -> Response:
    paginator = StandardPageNumberPagination()
    page = paginator.paginate_queryset(queryset, request, view=view)
    return paginator.get_paginated_response(serializer_class(page, many=True).data)


class CategoryListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view", "POST": "catalog.manage"}

    @extend_schema(responses={status.HTTP_200_OK: CategorySerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        categories = Category.objects.filter(organization=self.organization).select_related(
            "parent"
        )
        search = request.query_params.get("search", "").strip()
        if search:
            categories = categories.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(slug__icontains=search)
            )
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            categories = categories.filter(is_active=active == "true")
        raw_parent_id = request.query_params.get("parent_id")
        if raw_parent_id == "root":
            categories = categories.filter(parent__isnull=True)
        elif raw_parent_id:
            try:
                parent_id = UUID(raw_parent_id)
            except ValueError as exc:
                raise ValidationError({"parent_id": "Enter a valid UUID or root."}) from exc
            categories = categories.filter(parent_id=parent_id)
        return _paginated_response(
            request=request,
            view=self,
            queryset=categories.order_by("sort_order", "name_ar", "id"),
            serializer_class=CategorySerializer,
        )

    @extend_schema(
        request=CategoryWriteSerializer,
        responses={status.HTTP_201_CREATED: CategorySerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = CategoryWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        parent_id = data.get("parent_id")
        parent = None
        if parent_id is not None:
            parent = get_object_or_404(
                Category,
                id=parent_id,
                organization=self.organization,
                is_active=True,
            )
        try:
            category = create_category(
                organization=self.organization,
                parent=parent,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                slug=cast(str, data["slug"]),
                description_ar=cast(str, data.get("description_ar", "")),
                description_en=cast(str, data.get("description_en", "")),
                sort_order=cast(int, data.get("sort_order", 0)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(
            CategorySerializer(category).data,
            status=status.HTTP_201_CREATED,
        )


class CategoryDetailView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view", "PATCH": "catalog.manage"}

    def _category(self, category_id: UUID) -> Category:
        return get_object_or_404(
            Category.objects.select_related("parent"),
            id=category_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: CategorySerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        category_id: UUID,
    ) -> Response:
        del request, organization_id
        return Response(CategorySerializer(self._category(category_id)).data)

    @extend_schema(
        request=CategoryUpdateSerializer,
        responses={status.HTTP_200_OK: CategorySerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        category_id: UUID,
    ) -> Response:
        del organization_id
        category = self._category(category_id)
        serializer = CategoryUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if "parent_id" not in data:
            parent = category.parent
        elif data["parent_id"] is None:
            parent = None
        else:
            parent = get_object_or_404(
                Category,
                id=data["parent_id"],
                organization=self.organization,
                is_active=True,
            )
        try:
            category = update_category(
                category,
                parent=parent,
                name_ar=cast(str, data.get("name_ar", category.name_ar)),
                name_en=cast(str, data.get("name_en", category.name_en)),
                slug=cast(str, data.get("slug", category.slug)),
                description_ar=cast(
                    str,
                    data.get("description_ar", category.description_ar),
                ),
                description_en=cast(
                    str,
                    data.get("description_en", category.description_en),
                ),
                sort_order=cast(int, data.get("sort_order", category.sort_order)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(CategorySerializer(category).data)


class CategoryStatusView(OrganizationAPIView):
    required_permissions = {"PUT": "catalog.manage"}

    @extend_schema(
        request=CatalogStatusSerializer,
        responses={status.HTTP_200_OK: CategorySerializer},
    )
    def put(
        self,
        request: Request,
        organization_id: UUID,
        category_id: UUID,
    ) -> Response:
        del organization_id
        category = get_object_or_404(
            Category,
            id=category_id,
            organization=self.organization,
        )
        serializer = CatalogStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            category = set_category_active(
                category,
                is_active=cast(bool, serializer.validated_data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(CategorySerializer(category).data)


class CategoryTreeView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view"}

    @extend_schema(responses={status.HTTP_200_OK: CategoryTreeNodeSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        include_inactive = request.query_params.get("include_inactive") == "true"
        tree = get_category_tree(
            self.organization,
            include_inactive=include_inactive,
        )
        return Response(CategoryTreeNodeSerializer(tree, many=True).data)


class BrandListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view", "POST": "catalog.manage"}

    @extend_schema(responses={status.HTTP_200_OK: BrandSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        brands = Brand.objects.filter(organization=self.organization)
        search = request.query_params.get("search", "").strip()
        if search:
            brands = brands.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(slug__icontains=search)
            )
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            brands = brands.filter(is_active=active == "true")
        return _paginated_response(
            request=request,
            view=self,
            queryset=brands.order_by("sort_order", "name_ar", "id"),
            serializer_class=BrandSerializer,
        )

    @extend_schema(
        request=BrandWriteSerializer,
        responses={status.HTTP_201_CREATED: BrandSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = BrandWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            brand = create_brand(
                organization=self.organization,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                slug=cast(str, data["slug"]),
                description_ar=cast(str, data.get("description_ar", "")),
                description_en=cast(str, data.get("description_en", "")),
                sort_order=cast(int, data.get("sort_order", 0)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(BrandSerializer(brand).data, status=status.HTTP_201_CREATED)


class BrandDetailView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view", "PATCH": "catalog.manage"}

    def _brand(self, brand_id: UUID) -> Brand:
        return get_object_or_404(
            Brand,
            id=brand_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: BrandSerializer})
    def get(self, request: Request, organization_id: UUID, brand_id: UUID) -> Response:
        del request, organization_id
        return Response(BrandSerializer(self._brand(brand_id)).data)

    @extend_schema(
        request=BrandUpdateSerializer,
        responses={status.HTTP_200_OK: BrandSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        brand_id: UUID,
    ) -> Response:
        del organization_id
        brand = self._brand(brand_id)
        serializer = BrandUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            brand = update_brand(
                brand,
                name_ar=cast(str, data.get("name_ar", brand.name_ar)),
                name_en=cast(str, data.get("name_en", brand.name_en)),
                slug=cast(str, data.get("slug", brand.slug)),
                description_ar=cast(
                    str,
                    data.get("description_ar", brand.description_ar),
                ),
                description_en=cast(
                    str,
                    data.get("description_en", brand.description_en),
                ),
                sort_order=cast(int, data.get("sort_order", brand.sort_order)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(BrandSerializer(brand).data)


class BrandStatusView(OrganizationAPIView):
    required_permissions = {"PUT": "catalog.manage"}

    @extend_schema(
        request=CatalogStatusSerializer,
        responses={status.HTTP_200_OK: BrandSerializer},
    )
    def put(
        self,
        request: Request,
        organization_id: UUID,
        brand_id: UUID,
    ) -> Response:
        del organization_id
        brand = get_object_or_404(
            Brand,
            id=brand_id,
            organization=self.organization,
        )
        serializer = CatalogStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            brand = set_brand_active(
                brand,
                is_active=cast(bool, serializer.validated_data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(BrandSerializer(brand).data)
