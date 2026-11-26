from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Prefetch, Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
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
    ProductImageOrderSerializer,
    ProductImageSerializer,
    ProductImageUpdateSerializer,
    ProductImageUploadSerializer,
    ProductSerializer,
    ProductUpdateSerializer,
    ProductWriteSerializer,
)
from apps.catalog.image_services import (
    create_product_image,
    delete_product_image,
    reorder_product_images,
    update_product_image,
)
from apps.catalog.models import Brand, Category, Product, ProductImage, ProductVariantOptionValue
from apps.catalog.services import (
    OptionSelectionInput,
    OptionValueInput,
    ProductOptionInput,
    VariantInput,
    create_brand,
    create_category,
    create_product,
    get_category_tree,
    set_brand_active,
    set_category_active,
    set_product_active,
    update_brand,
    update_category,
    update_product,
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


def _variant_inputs(raw_variants: list[dict[str, Any]]) -> list[VariantInput]:
    return [
        VariantInput(
            id=cast(UUID | None, item.get("id")),
            name_ar=cast(str, item["name_ar"]),
            name_en=cast(str, item["name_en"]),
            sku=cast(str, item.get("sku", "")),
            barcode=cast(str, item.get("barcode", "")),
            unit=cast(str, item["unit"]),
            unit_value=cast(Decimal, item["unit_value"]),
            sale_type=cast(str, item["sale_type"]),
            sale_price=cast(Decimal, item["sale_price"]),
            sale_currency=cast(str, item["sale_currency"]),
            offer_price=cast(Decimal | None, item.get("offer_price")),
            purchase_cost_usd=cast(Decimal, item["purchase_cost_usd"]),
            sort_order=cast(int, item.get("sort_order", 0)),
            is_default=cast(bool, item.get("is_default", False)),
            is_active=cast(bool, item.get("is_active", True)),
            option_selections=(
                tuple(
                    OptionSelectionInput(
                        option_code=cast(str, selection["option_code"]),
                        value_code=cast(str, selection["value_code"]),
                    )
                    for selection in cast(list[dict[str, Any]], item["option_selections"])
                )
                if "option_selections" in item
                else None
            ),
        )
        for item in raw_variants
    ]


def _option_inputs(raw_options: list[dict[str, Any]]) -> list[ProductOptionInput]:
    return [
        ProductOptionInput(
            id=cast(UUID | None, item.get("id")),
            code=cast(str, item["code"]),
            name_ar=cast(str, item["name_ar"]),
            name_en=cast(str, item["name_en"]),
            is_required=cast(bool, item.get("is_required", True)),
            sort_order=cast(int, item.get("sort_order", 0)),
            is_active=cast(bool, item.get("is_active", True)),
            values=tuple(
                OptionValueInput(
                    id=cast(UUID | None, value.get("id")),
                    code=cast(str, value["code"]),
                    name_ar=cast(str, value["name_ar"]),
                    name_en=cast(str, value["name_en"]),
                    color_hex=cast(str, value.get("color_hex", "")),
                    sort_order=cast(int, value.get("sort_order", 0)),
                    is_active=cast(bool, value.get("is_active", True)),
                )
                for value in cast(list[dict[str, Any]], item["values"])
            ),
        )
        for item in raw_options
    ]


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


class ProductListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view", "POST": "catalog.manage"}

    @extend_schema(responses={status.HTTP_200_OK: ProductSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        products = (
            Product.objects.filter(organization=self.organization)
            .select_related("category", "brand")
            .prefetch_related(
                "images",
                "options__values",
                Prefetch(
                    "variants__option_value_links",
                    queryset=ProductVariantOptionValue.objects.select_related(
                        "option", "value"
                    ).order_by("option__sort_order", "option__name_ar", "option_id"),
                ),
            )
        )
        search = request.query_params.get("search", "").strip()
        if search:
            products = products.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(slug__icontains=search)
                | Q(variants__sku__icontains=search)
                | Q(variants__barcode__icontains=search)
            ).distinct()
        active = request.query_params.get("is_active")
        if active in {"true", "false"}:
            products = products.filter(is_active=active == "true")

        raw_category_id = request.query_params.get("category_id")
        if raw_category_id:
            try:
                category_id = UUID(raw_category_id)
            except ValueError as exc:
                raise ValidationError({"category_id": "Enter a valid UUID."}) from exc
            products = products.filter(category_id=category_id)

        raw_brand_id = request.query_params.get("brand_id")
        if raw_brand_id == "none":
            products = products.filter(brand__isnull=True)
        elif raw_brand_id:
            try:
                brand_id = UUID(raw_brand_id)
            except ValueError as exc:
                raise ValidationError({"brand_id": "Enter a valid UUID or none."}) from exc
            products = products.filter(brand_id=brand_id)

        return _paginated_response(
            request=request,
            view=self,
            queryset=products.order_by("sort_order", "name_ar", "id"),
            serializer_class=ProductSerializer,
        )

    @extend_schema(
        request=ProductWriteSerializer,
        responses={status.HTTP_201_CREATED: ProductSerializer},
    )
    def post(self, request: Request, organization_id: UUID) -> Response:
        del organization_id
        serializer = ProductWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        category = get_object_or_404(
            Category,
            id=data["category_id"],
            organization=self.organization,
            is_active=True,
        )
        brand_id = data.get("brand_id")
        brand = None
        if brand_id is not None:
            brand = get_object_or_404(
                Brand,
                id=brand_id,
                organization=self.organization,
                is_active=True,
            )
        try:
            product = create_product(
                organization=self.organization,
                category=category,
                brand=brand,
                name_ar=cast(str, data["name_ar"]),
                name_en=cast(str, data["name_en"]),
                slug=cast(str, data["slug"]),
                description_ar=cast(str, data.get("description_ar", "")),
                description_en=cast(str, data.get("description_en", "")),
                sort_order=cast(int, data.get("sort_order", 0)),
                options=_option_inputs(cast(list[dict[str, Any]], data.get("options", []))),
                variants=_variant_inputs(cast(list[dict[str, Any]], data["variants"])),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(ProductSerializer(product).data, status=status.HTTP_201_CREATED)


class ProductDetailView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view", "PATCH": "catalog.manage"}

    def _product(self, product_id: UUID) -> Product:
        return get_object_or_404(
            Product.objects.select_related("category", "brand").prefetch_related(
                "images",
                "options__values",
                Prefetch(
                    "variants__option_value_links",
                    queryset=ProductVariantOptionValue.objects.select_related(
                        "option", "value"
                    ).order_by("option__sort_order", "option__name_ar", "option_id"),
                ),
            ),
            id=product_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: ProductSerializer})
    def get(self, request: Request, organization_id: UUID, product_id: UUID) -> Response:
        del request, organization_id
        return Response(ProductSerializer(self._product(product_id)).data)

    @extend_schema(
        request=ProductUpdateSerializer,
        responses={status.HTTP_200_OK: ProductSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        product_id: UUID,
    ) -> Response:
        del organization_id
        product = self._product(product_id)
        serializer = ProductUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if "category_id" not in data or data["category_id"] == product.category_id:
            category = product.category
        else:
            category = get_object_or_404(
                Category,
                id=data["category_id"],
                organization=self.organization,
                is_active=True,
            )

        if "brand_id" not in data:
            brand = product.brand
        elif data["brand_id"] is None:
            brand = None
        elif data["brand_id"] == product.brand_id:
            brand = product.brand
        else:
            brand = get_object_or_404(
                Brand,
                id=data["brand_id"],
                organization=self.organization,
                is_active=True,
            )

        raw_variants = data.get("variants")
        variants = (
            _variant_inputs(cast(list[dict[str, Any]], raw_variants))
            if raw_variants is not None
            else None
        )
        raw_options = data.get("options")
        options = (
            _option_inputs(cast(list[dict[str, Any]], raw_options))
            if raw_options is not None
            else None
        )
        try:
            product = update_product(
                product,
                category=category,
                brand=brand,
                name_ar=cast(str, data.get("name_ar", product.name_ar)),
                name_en=cast(str, data.get("name_en", product.name_en)),
                slug=cast(str, data.get("slug", product.slug)),
                description_ar=cast(str, data.get("description_ar", product.description_ar)),
                description_en=cast(str, data.get("description_en", product.description_en)),
                sort_order=cast(int, data.get("sort_order", product.sort_order)),
                options=options,
                variants=variants,
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        product = self._product(product.id)
        return Response(ProductSerializer(product).data)


class ProductStatusView(OrganizationAPIView):
    required_permissions = {"PUT": "catalog.manage"}

    @extend_schema(
        request=CatalogStatusSerializer,
        responses={status.HTTP_200_OK: ProductSerializer},
    )
    def put(
        self,
        request: Request,
        organization_id: UUID,
        product_id: UUID,
    ) -> Response:
        del organization_id
        product = get_object_or_404(
            Product,
            id=product_id,
            organization=self.organization,
        )
        serializer = CatalogStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            product = set_product_active(
                product,
                is_active=cast(bool, serializer.validated_data["is_active"]),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        product = get_object_or_404(
            Product.objects.select_related("category", "brand").prefetch_related(
                "images",
                "options__values",
                Prefetch(
                    "variants__option_value_links",
                    queryset=ProductVariantOptionValue.objects.select_related(
                        "option", "value"
                    ).order_by("option__sort_order", "option__name_ar", "option_id"),
                ),
            ),
            id=product.id,
            organization=self.organization,
        )
        return Response(ProductSerializer(product).data)


class ProductImageListCreateView(OrganizationAPIView):
    required_permissions = {"GET": "catalog.view", "POST": "catalog.manage"}
    parser_classes = (MultiPartParser, FormParser)

    def _product(self, product_id: UUID) -> Product:
        return get_object_or_404(
            Product,
            id=product_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: ProductImageSerializer(many=True)})
    def get(self, request: Request, organization_id: UUID, product_id: UUID) -> Response:
        del request, organization_id
        images = ProductImage.objects.filter(
            organization=self.organization,
            product=self._product(product_id),
        ).order_by("sort_order", "created_at", "id")
        return Response(ProductImageSerializer(images, many=True).data)

    @extend_schema(
        request=ProductImageUploadSerializer,
        responses={status.HTTP_201_CREATED: ProductImageSerializer},
    )
    def post(self, request: Request, organization_id: UUID, product_id: UUID) -> Response:
        del organization_id
        serializer = ProductImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            image = create_product_image(
                product=self._product(product_id),
                upload=cast(UploadedFile, data["image"]),
                alt_text_ar=cast(str, data.get("alt_text_ar", "")),
                alt_text_en=cast(str, data.get("alt_text_en", "")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(ProductImageSerializer(image).data, status=status.HTTP_201_CREATED)


class ProductImageDetailView(OrganizationAPIView):
    required_permissions = {
        "GET": "catalog.view",
        "PATCH": "catalog.manage",
        "DELETE": "catalog.manage",
    }

    def _image(self, product_id: UUID, image_id: UUID) -> ProductImage:
        return get_object_or_404(
            ProductImage.objects.select_related("product"),
            id=image_id,
            product_id=product_id,
            organization=self.organization,
        )

    @extend_schema(responses={status.HTTP_200_OK: ProductImageSerializer})
    def get(
        self,
        request: Request,
        organization_id: UUID,
        product_id: UUID,
        image_id: UUID,
    ) -> Response:
        del request, organization_id
        return Response(ProductImageSerializer(self._image(product_id, image_id)).data)

    @extend_schema(
        request=ProductImageUpdateSerializer,
        responses={status.HTTP_200_OK: ProductImageSerializer},
    )
    def patch(
        self,
        request: Request,
        organization_id: UUID,
        product_id: UUID,
        image_id: UUID,
    ) -> Response:
        del organization_id
        serializer = ProductImageUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            image = update_product_image(
                self._image(product_id, image_id),
                alt_text_ar=cast(str | None, data.get("alt_text_ar")),
                alt_text_en=cast(str | None, data.get("alt_text_en")),
                sort_order=cast(int | None, data.get("sort_order")),
                make_primary=cast(bool, data.get("is_primary", False)),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(ProductImageSerializer(image).data)

    @extend_schema(responses={status.HTTP_204_NO_CONTENT: None})
    def delete(
        self,
        request: Request,
        organization_id: UUID,
        product_id: UUID,
        image_id: UUID,
    ) -> Response:
        del organization_id
        try:
            delete_product_image(
                self._image(product_id, image_id),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductImageOrderView(OrganizationAPIView):
    required_permissions = {"PUT": "catalog.manage"}

    @extend_schema(
        request=ProductImageOrderSerializer,
        responses={status.HTTP_200_OK: ProductImageSerializer(many=True)},
    )
    def put(self, request: Request, organization_id: UUID, product_id: UUID) -> Response:
        del organization_id
        product = get_object_or_404(
            Product,
            id=product_id,
            organization=self.organization,
        )
        serializer = ProductImageOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            images = reorder_product_images(
                product,
                image_ids=cast(list[UUID], data["image_ids"]),
                primary_image_id=cast(UUID | None, data.get("primary_image_id")),
                performed_by=self.employee_profile,
                audit_context=audit_context_from_request(request),
            )
        except DjangoValidationError as exc:
            raise_api_validation_error(exc)
        return Response(ProductImageSerializer(images, many=True).data)
