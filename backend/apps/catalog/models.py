from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower, Trim

from apps.common.models import TenantModel


class Category(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="categories",
        db_index=False,
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="children",
        blank=True,
        null=True,
    )
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    slug = models.SlugField(max_length=120, db_index=False)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "parent_id", "sort_order", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "parent", "is_active", "sort_order", "id"),
                name="catalog_cat_tree_idx",
            ),
            models.Index(
                fields=("organization", "is_active", "sort_order", "id"),
                name="catalog_cat_active_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "slug"),
                name="catalog_category_org_slug_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "parent", "name_ar"),
                name="catalog_category_sibling_ar_uniq",
                nulls_distinct=False,
            ),
            models.UniqueConstraint(
                fields=("organization", "parent", "name_en"),
                name="catalog_category_sibling_en_uniq",
                nulls_distinct=False,
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="catalog_category_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="catalog_category_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(slug="") & models.Q(slug=Lower(Trim("slug"))),
                name="catalog_category_slug_canonical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization.name_ar} — {self.name_ar}"

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.slug = self.slug.strip().lower()
        self.description_ar = self.description_ar.strip()
        self.description_en = self.description_en.strip()

        parent = self.parent
        if parent is None:
            return
        errors: dict[str, str] = {}
        if self.organization_id and parent.organization_id != self.organization_id:
            errors["parent"] = "The parent category must belong to the same organization."
        seen_ids = {self.pk}
        ancestor: Category | None = parent
        while ancestor is not None:
            if ancestor.pk in seen_ids:
                errors["parent"] = "A category cannot be moved below itself or its descendants."
                break
            seen_ids.add(ancestor.pk)
            ancestor = ancestor.parent
        if errors:
            raise ValidationError(errors)

    def display_name(self, language: str) -> str:
        if language == "en":
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en

    @property
    def depth(self) -> int:
        depth = 0
        seen_ids = {self.pk}
        ancestor = self.parent
        while ancestor is not None and ancestor.pk not in seen_ids:
            seen_ids.add(ancestor.pk)
            depth += 1
            ancestor = ancestor.parent
        return depth


class Brand(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="brands",
        db_index=False,
    )
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    slug = models.SlugField(max_length=120, db_index=False)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "sort_order", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "sort_order", "id"),
                name="catalog_brand_active_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "slug"),
                name="catalog_brand_org_slug_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "name_ar"),
                name="catalog_brand_org_name_ar_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "name_en"),
                name="catalog_brand_org_name_en_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="catalog_brand_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="catalog_brand_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(slug="") & models.Q(slug=Lower(Trim("slug"))),
                name="catalog_brand_slug_canonical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization.name_ar} — {self.name_ar}"

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.slug = self.slug.strip().lower()
        self.description_ar = self.description_ar.strip()
        self.description_en = self.description_en.strip()

    def display_name(self, language: str) -> str:
        if language == "en":
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en
