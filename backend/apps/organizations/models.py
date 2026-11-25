from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower, Trim, Upper

from apps.common.models import TenantModel, UUIDTimestampedModel


class Organization(UUIDTimestampedModel):
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    slug = models.SlugField(max_length=100, db_index=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name_ar", "id")
        constraints = [
            models.UniqueConstraint(fields=("slug",), name="org_slug_uniq"),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="org_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="org_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(slug="") & models.Q(slug=Lower(Trim("slug"))),
                name="org_slug_canonical",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.slug = self.slug.strip().lower()

    def display_name(self, language: str) -> str:
        if language == "en":
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en

    def __str__(self) -> str:
        return self.name_ar


class Branch(TenantModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="branches",
        db_index=False,
    )
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    code = models.CharField(max_length=50)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "name_ar", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="org_branch_code_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization",),
                condition=models.Q(is_default=True),
                name="org_one_default_branch",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="org_branch_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="org_branch_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(code="") & models.Q(code=Upper(Trim("code"))),
                name="org_branch_code_canonical",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.code = self.code.strip().upper()

    def display_name(self, language: str) -> str:
        if language == "en":
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en

    def __str__(self) -> str:
        return f"{self.organization.name_ar} — {self.name_ar}"


class Warehouse(TenantModel):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="warehouses",
        db_index=False,
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.PROTECT,
        related_name="warehouses",
    )
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    code = models.CharField(max_length=50)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "branch_id", "name_ar", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                name="org_warehouse_code_uniq",
            ),
            models.UniqueConstraint(
                fields=("branch",),
                condition=models.Q(is_default=True),
                name="org_one_default_warehouse",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="org_warehouse_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="org_warehouse_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(code="") & models.Q(code=Upper(Trim("code"))),
                name="org_warehouse_code_canonical",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.code = self.code.strip().upper()

        if (
            self.branch_id
            and self.organization_id
            and self.branch.organization_id != self.organization_id
        ):
            raise ValidationError(
                {"branch": "The warehouse branch must belong to the same organization."}
            )

    def display_name(self, language: str) -> str:
        if language == "en":
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en

    def __str__(self) -> str:
        return f"{self.branch.name_ar} — {self.name_ar}"
