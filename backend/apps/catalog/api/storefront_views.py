from collections import defaultdict
from decimal import Decimal
from typing import Any

from django.db.models import Count, F, Prefetch, Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.api.storefront_serializers import (
    StorefrontCategoryTreeSerializer,
    StorefrontMetaSerializer,
    StorefrontProductSerializer,
)
from apps.catalog.models import (
    Category,
    Product,
    ProductImage,
    ProductOption,
    ProductOptionValue,
    ProductVariant,
    ProductVariantOptionValue,
)
from apps.common.pagination import StandardPageNumberPagination
from apps.orders.models import SalesExchangeRate
from apps.organizations.models import Organization, Warehouse
from apps.promotions.services import (
    build_storefront_promotion_map,
    storefront_promoted_product_ids,
)


class StorefrontPagination(StandardPageNumberPagination):
    page_size = 20
    max_page_size = 48


class StorefrontContextView(APIView):
    authentication_classes: list[type[Any]] = []
    permission_classes = [AllowAny]

    organization: Organization
    warehouse: Warehouse
    exchange_rate: Decimal | None

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)
        organization_slug = str(kwargs["organization_slug"]).strip().lower()
        self.organization = get_object_or_404(
            Organization,
            slug=organization_slug,
            is_active=True,
        )
        self.warehouse = get_object_or_404(
            Warehouse.objects.select_related("branch"),
            organization=self.organization,
            branch__is_default=True,
            branch__is_active=True,
            is_default=True,
            is_active=True,
        )
        active_rate = (
            SalesExchangeRate.objects.filter(
                organization=self.organization,
                is_active=True,
            )
            .order_by("-effective_at", "-created_at")
            .first()
        )
        self.exchange_rate = active_rate.usd_to_syp if active_rate is not None else None

    def serializer_context(
        self,
        products: list[Product] | None = None,
    ) -> dict[str, Any]:
        promotion_map: dict[Any, Any] = {}
        if products is not None:
            variants = [
                variant
                for product in products
                for variant in getattr(product, "storefront_variants", ())
            ]
            promotion_map = build_storefront_promotion_map(self.organization, variants)
        return {
            "exchange_rate": self.exchange_rate,
            "promotion_map": promotion_map,
        }

    def active_categories(self) -> list[Category]:
        categories = list(
            Category.objects.filter(organization=self.organization, is_active=True)
            .select_related("parent")
            .order_by("sort_order", "name_ar", "id")
        )
        by_id = {category.id: category for category in categories}
        validity: dict[Any, bool] = {}

        def has_active_ancestors(category: Category) -> bool:
            if category.id in validity:
                return validity[category.id]
            if category.parent_id is None:
                validity[category.id] = True
                return True
            parent = by_id.get(category.parent_id)
            valid = parent is not None and has_active_ancestors(parent)
            validity[category.id] = valid
            return valid

        return [category for category in categories if has_active_ancestors(category)]

    def available_products(self, category_ids: set[Any]) -> QuerySet[Product]:
        return (
            Product.objects.filter(
                organization=self.organization,
                is_active=True,
                category_id__in=category_ids,
                variants__is_active=True,
                variants__inventory_balances__warehouse=self.warehouse,
                variants__inventory_balances__on_hand__gt=F(
                    "variants__inventory_balances__reserved"
                ),
            )
            .filter(Q(brand__isnull=True) | Q(brand__is_active=True))
            .distinct()
        )

    def optimized_products(self, products: QuerySet[Product]) -> QuerySet[Product]:
        available_variants = (
            ProductVariant.objects.filter(
                organization=self.organization,
                is_active=True,
                inventory_balances__warehouse=self.warehouse,
                inventory_balances__on_hand__gt=F("inventory_balances__reserved"),
            )
            .select_related("product", "product__category")
            .annotate(
                available_quantity=F("inventory_balances__on_hand")
                - F("inventory_balances__reserved")
            )
            .prefetch_related(
                Prefetch(
                    "option_value_links",
                    queryset=ProductVariantOptionValue.objects.select_related(
                        "option",
                        "value",
                    ).order_by("option__sort_order", "option_id"),
                )
            )
            .order_by("sort_order", "name_ar", "id")
        )
        active_options = ProductOption.objects.filter(
            organization=self.organization,
            is_active=True,
        ).prefetch_related(
            Prefetch(
                "values",
                queryset=ProductOptionValue.objects.filter(is_active=True).order_by(
                    "sort_order",
                    "name_ar",
                    "id",
                ),
                to_attr="storefront_values",
            )
        )
        ready_images = ProductImage.objects.filter(
            organization=self.organization,
            status=ProductImage.Status.READY,
        ).order_by("sort_order", "created_at", "id")
        return (
            products.select_related("category", "brand")
            .prefetch_related(
                Prefetch("variants", queryset=available_variants, to_attr="storefront_variants"),
                Prefetch("options", queryset=active_options, to_attr="storefront_options"),
                Prefetch("images", queryset=ready_images, to_attr="storefront_images"),
            )
            .order_by("sort_order", "name_ar", "id")
        )


class StorefrontMetaView(StorefrontContextView):
    @extend_schema(responses={status.HTTP_200_OK: StorefrontMetaSerializer})
    def get(self, request: Request, organization_slug: str) -> Response:
        del request, organization_slug
        data = {
            "organization_id": self.organization.id,
            "organization_slug": self.organization.slug,
            "organization_name_ar": self.organization.name_ar,
            "organization_name_en": self.organization.name_en,
            "branch_id": self.warehouse.branch_id,
            "branch_name_ar": self.warehouse.branch.name_ar,
            "branch_name_en": self.warehouse.branch.name_en,
            "warehouse_id": self.warehouse.id,
            "currency": "SYP",
            "exchange_rate_usd_to_syp": self.exchange_rate,
        }
        return Response(StorefrontMetaSerializer(data).data)


class StorefrontCategoryTreeView(StorefrontContextView):
    @extend_schema(responses={status.HTTP_200_OK: StorefrontCategoryTreeSerializer(many=True)})
    def get(self, request: Request, organization_slug: str) -> Response:
        del request, organization_slug
        categories = self.active_categories()
        category_ids = {category.id for category in categories}
        direct_counts = {
            row["category_id"]: row["total"]
            for row in self.available_products(category_ids)
            .values("category_id")
            .annotate(total=Count("id", distinct=True))
        }
        nodes = {
            category.id: {
                "id": category.id,
                "parent_id": category.parent_id,
                "name_ar": category.name_ar,
                "name_en": category.name_en,
                "slug": category.slug,
                "description_ar": category.description_ar,
                "description_en": category.description_en,
                "product_count": direct_counts.get(category.id, 0),
                "children": [],
            }
            for category in categories
        }
        roots: list[dict[str, Any]] = []
        for category in reversed(categories):
            node = nodes[category.id]
            parent = nodes.get(category.parent_id) if category.parent_id is not None else None
            if parent is not None:
                parent["product_count"] += node["product_count"]
        for category in categories:
            node = nodes[category.id]
            parent = nodes.get(category.parent_id) if category.parent_id is not None else None
            if parent is None:
                roots.append(node)
            else:
                parent["children"].append(node)
        return Response(StorefrontCategoryTreeSerializer(roots, many=True).data)


class StorefrontProductListView(StorefrontContextView):
    @extend_schema(
        parameters=[
            OpenApiParameter("page", int),
            OpenApiParameter("page_size", int),
            OpenApiParameter("search", str),
            OpenApiParameter("category", str),
            OpenApiParameter("brand", str),
            OpenApiParameter("offers", bool),
        ],
        responses={status.HTTP_200_OK: StorefrontProductSerializer(many=True)},
    )
    def get(self, request: Request, organization_slug: str) -> Response:
        del organization_slug
        categories = self.active_categories()
        category_ids = {category.id for category in categories}
        products = self.available_products(category_ids)

        search = request.query_params.get("search", "").strip()
        if search:
            products = products.filter(
                Q(name_ar__icontains=search)
                | Q(name_en__icontains=search)
                | Q(brand__name_ar__icontains=search)
                | Q(brand__name_en__icontains=search)
            )

        category_slug = request.query_params.get("category", "").strip().lower()
        if category_slug:
            by_id = {category.id: category for category in categories}
            selected = next(
                (category for category in categories if category.slug == category_slug),
                None,
            )
            if selected is None:
                products = products.none()
            else:
                children: dict[Any, list[Any]] = defaultdict(list)
                for category in categories:
                    children[category.parent_id].append(category.id)
                selected_ids = {selected.id}
                pending = [selected.id]
                while pending:
                    current = pending.pop()
                    for child_id in children[current]:
                        if child_id in by_id and child_id not in selected_ids:
                            selected_ids.add(child_id)
                            pending.append(child_id)
                products = products.filter(category_id__in=selected_ids)

        brand_slug = request.query_params.get("brand", "").strip().lower()
        if brand_slug:
            products = products.filter(brand__slug=brand_slug, brand__is_active=True)
        if request.query_params.get("offers", "").lower() == "true":
            promoted_product_ids = storefront_promoted_product_ids(self.organization)
            products = products.filter(
                Q(variants__offer_price__isnull=False) | Q(id__in=promoted_product_ids)
            ).distinct()

        paginator = StorefrontPagination()
        paginated_products = paginator.paginate_queryset(
            self.optimized_products(products),
            request,
            view=self,
        )
        page = list(paginated_products or ())
        serializer = StorefrontProductSerializer(
            page,
            many=True,
            context=self.serializer_context(page),
        )
        return paginator.get_paginated_response(serializer.data)


class StorefrontProductDetailView(StorefrontContextView):
    @extend_schema(responses={status.HTTP_200_OK: StorefrontProductSerializer})
    def get(
        self,
        request: Request,
        organization_slug: str,
        product_slug: str,
    ) -> Response:
        del request, organization_slug
        categories = self.active_categories()
        category_ids = {category.id for category in categories}
        product = get_object_or_404(
            self.optimized_products(self.available_products(category_ids)),
            slug=product_slug,
        )
        return Response(
            StorefrontProductSerializer(
                product,
                context=self.serializer_context([product]),
            ).data
        )
