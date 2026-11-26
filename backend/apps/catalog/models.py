from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower, Trim, Upper

from apps.common.models import TenantModel


def product_image_original_path(instance: "ProductImage", filename: str) -> str:
    extension = Path(filename).suffix.lower() or ".bin"
    return (
        f"organizations/{instance.organization_id}/products/{instance.product_id}/"
        f"images/{instance.id}/original{extension}"
    )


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


class Product(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="products",
        db_index=False,
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        db_index=False,
    )
    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        related_name="products",
        blank=True,
        null=True,
        db_index=False,
    )
    name_ar = models.CharField(max_length=180)
    name_en = models.CharField(max_length=180)
    slug = models.SlugField(max_length=160, db_index=False)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "sort_order", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active", "sort_order", "id"),
                name="catalog_prod_list_idx",
            ),
            models.Index(
                fields=("organization", "category", "is_active", "id"),
                name="catalog_prod_cat_idx",
            ),
            models.Index(
                fields=("organization", "brand", "is_active", "id"),
                name="catalog_prod_brand_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "slug"),
                name="catalog_product_org_slug_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="catalog_product_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="catalog_product_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(slug="") & models.Q(slug=Lower(Trim("slug"))),
                name="catalog_product_slug_canonical",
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

        errors: dict[str, str] = {}
        if (
            self.organization_id
            and self.category_id
            and self.category.organization_id != self.organization_id
        ):
            errors["category"] = "The category must belong to the same organization."
        if (
            self.organization_id
            and self.brand_id
            and self.brand is not None
            and self.brand.organization_id != self.organization_id
        ):
            errors["brand"] = "The brand must belong to the same organization."
        if errors:
            raise ValidationError(errors)

    def display_name(self, language: str) -> str:
        if language == "en":
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en


class ProductImage(TenantModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="product_images",
        db_index=False,
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="images",
        db_index=False,
    )
    original = models.ImageField(upload_to=product_image_original_path, max_length=500)
    thumbnail = models.FileField(blank=True, max_length=500)
    card = models.FileField(blank=True, max_length=500)
    detail = models.FileField(blank=True, max_length=500)
    alt_text_ar = models.CharField(max_length=180, blank=True)
    alt_text_en = models.CharField(max_length=180, blank=True)
    mime_type = models.CharField(max_length=50)
    file_size = models.PositiveBigIntegerField()
    original_width = models.PositiveIntegerField()
    original_height = models.PositiveIntegerField()
    thumbnail_width = models.PositiveIntegerField(default=0)
    thumbnail_height = models.PositiveIntegerField(default=0)
    card_width = models.PositiveIntegerField(default=0)
    card_height = models.PositiveIntegerField(default=0)
    detail_width = models.PositiveIntegerField(default=0)
    detail_height = models.PositiveIntegerField(default=0)
    sort_order = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    processing_error = models.TextField(blank=True)

    class Meta:
        ordering = ("product_id", "sort_order", "created_at", "id")
        indexes = [
            models.Index(
                fields=("organization", "product", "status", "sort_order", "id"),
                name="catalog_img_list_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("product",),
                condition=models.Q(is_primary=True),
                name="catalog_image_product_primary_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(original_width__gt=0) & models.Q(original_height__gt=0),
                name="catalog_image_dimensions_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(file_size__gt=0),
                name="catalog_image_file_size_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product.name_ar} — {self.id}"

    def clean(self) -> None:
        super().clean()
        self.alt_text_ar = self.alt_text_ar.strip()
        self.alt_text_en = self.alt_text_en.strip()
        self.mime_type = self.mime_type.strip().lower()
        if (
            self.organization_id
            and self.product_id
            and self.product.organization_id != self.organization_id
        ):
            raise ValidationError(
                {"product": "The image product must belong to the same organization."}
            )


class ProductVariant(TenantModel):
    class Unit(models.TextChoices):
        PIECE = "piece", "Piece"
        BOX = "box", "Box"
        KILOGRAM = "kilogram", "Kilogram"
        GRAM = "gram", "Gram"
        LITER = "liter", "Liter"

    class SaleType(models.TextChoices):
        UNIT = "unit", "Fixed unit"
        WEIGHT = "weight", "Actual weight"

    class Currency(models.TextChoices):
        USD = "USD", "US Dollar"
        SYP = "SYP", "Syrian Pound"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="product_variants",
        db_index=False,
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="variants",
        db_index=False,
    )
    name_ar = models.CharField(max_length=180)
    name_en = models.CharField(max_length=180)
    sku = models.CharField(max_length=80, blank=True)
    barcode = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=16, choices=Unit.choices)
    unit_value = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    sale_type = models.CharField(max_length=16, choices=SaleType.choices, default=SaleType.UNIT)
    sale_price = models.DecimalField(max_digits=18, decimal_places=2)
    sale_currency = models.CharField(max_length=3, choices=Currency.choices)
    offer_price = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)
    purchase_cost_usd = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    sort_order = models.PositiveIntegerField(default=0)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("product_id", "sort_order", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "product", "is_active", "sort_order", "id"),
                name="catalog_var_list_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "sku"),
                condition=~models.Q(sku=""),
                name="catalog_variant_org_sku_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "barcode"),
                condition=~models.Q(barcode=""),
                name="catalog_variant_org_barcode_uniq",
            ),
            models.UniqueConstraint(
                fields=("product",),
                condition=models.Q(is_default=True),
                name="catalog_variant_product_default_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="catalog_variant_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="catalog_variant_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=models.Q(sku="") | models.Q(sku=Upper(Trim("sku"))),
                name="catalog_variant_sku_canonical",
            ),
            models.CheckConstraint(
                condition=models.Q(barcode="") | models.Q(barcode=Trim("barcode")),
                name="catalog_variant_barcode_canonical",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_value__gt=0),
                name="catalog_variant_unit_value_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(sale_price__gt=0),
                name="catalog_variant_sale_price_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(offer_price__isnull=True)
                    | (
                        models.Q(offer_price__gt=0)
                        & models.Q(offer_price__lte=models.F("sale_price"))
                    )
                ),
                name="catalog_variant_offer_price_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(purchase_cost_usd__gte=0),
                name="catalog_variant_cost_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product.name_ar} — {self.name_ar}"

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.sku = self.sku.strip().upper()
        self.barcode = self.barcode.strip()

        errors: dict[str, str] = {}
        if (
            self.organization_id
            and self.product_id
            and self.product.organization_id != self.organization_id
        ):
            errors["product"] = "The product must belong to the same organization."
        if self.offer_price is not None:
            if self.offer_price <= 0:
                errors["offer_price"] = "The offer price must be greater than zero."
            elif self.sale_price and self.offer_price > self.sale_price:
                errors["offer_price"] = "The offer price cannot exceed the sale price."
        if errors:
            raise ValidationError(errors)


class ProductOption(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="product_options",
        db_index=False,
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="options",
        db_index=False,
    )
    code = models.SlugField(max_length=80)
    name_ar = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    is_required = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("product_id", "sort_order", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "product", "is_active", "sort_order", "id"),
                name="catalog_opt_list_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("product", "code"),
                name="catalog_option_product_code_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(code="") & models.Q(code=Lower(Trim("code"))),
                name="catalog_option_code_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="catalog_option_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="catalog_option_name_en_canonical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product.name_ar} — {self.name_ar}"

    def clean(self) -> None:
        super().clean()
        self.code = self.code.strip().lower()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        if (
            self.organization_id
            and self.product_id
            and self.product.organization_id != self.organization_id
        ):
            raise ValidationError(
                {"product": "The option product must belong to the same organization."}
            )


class ProductOptionValue(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="product_option_values",
        db_index=False,
    )
    option = models.ForeignKey(
        ProductOption,
        on_delete=models.PROTECT,
        related_name="values",
        db_index=False,
    )
    code = models.SlugField(max_length=80)
    name_ar = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    color_hex = models.CharField(
        max_length=7,
        blank=True,
        validators=(
            RegexValidator(
                regex=r"^#[0-9A-Fa-f]{6}$",
                message="Enter a color in #RRGGBB format.",
            ),
        ),
    )
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("option_id", "sort_order", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "option", "is_active", "sort_order", "id"),
                name="catalog_optval_list_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("option", "code"),
                name="catalog_option_value_code_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(code="") & models.Q(code=Lower(Trim("code"))),
                name="catalog_optval_code_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="catalog_optval_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="catalog_optval_name_en_canonical",
            ),
            models.CheckConstraint(
                condition=models.Q(color_hex="") | models.Q(color_hex=Upper(Trim("color_hex"))),
                name="catalog_optval_color_canonical",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.option.name_ar} — {self.name_ar}"

    def clean(self) -> None:
        super().clean()
        self.code = self.code.strip().lower()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.color_hex = self.color_hex.strip().upper()
        if (
            self.organization_id
            and self.option_id
            and self.option.organization_id != self.organization_id
        ):
            raise ValidationError(
                {"option": "The option value must belong to the same organization."}
            )


class ProductVariantOptionValue(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="variant_option_values",
        db_index=False,
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT,
        related_name="option_value_links",
        db_index=False,
    )
    option = models.ForeignKey(
        ProductOption,
        on_delete=models.PROTECT,
        related_name="variant_value_links",
        db_index=False,
    )
    value = models.ForeignKey(
        ProductOptionValue,
        on_delete=models.PROTECT,
        related_name="variant_links",
        db_index=False,
    )

    class Meta:
        ordering = (
            "variant_id",
            "option__sort_order",
            "option__name_ar",
            "option_id",
        )
        indexes = [
            models.Index(
                fields=("organization", "variant", "option"),
                name="catalog_varopt_variant_idx",
            ),
            models.Index(
                fields=("organization", "value", "variant"),
                name="catalog_varopt_value_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("variant", "option"),
                name="catalog_variant_option_uniq",
            ),
            models.UniqueConstraint(
                fields=("variant", "value"),
                name="catalog_variant_option_value_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.variant} — {self.option.name_ar}: {self.value.name_ar}"

    def clean(self) -> None:
        super().clean()
        errors: dict[str, str] = {}
        if self.organization_id:
            if self.variant_id and self.variant.organization_id != self.organization_id:
                errors["variant"] = "The variant must belong to the same organization."
            if self.option_id and self.option.organization_id != self.organization_id:
                errors["option"] = "The option must belong to the same organization."
            if self.value_id and self.value.organization_id != self.organization_id:
                errors["value"] = "The value must belong to the same organization."
        if self.variant_id and self.option_id and self.variant.product_id != self.option.product_id:
            errors["option"] = "The option must belong to the variant product."
        if self.option_id and self.value_id and self.value.option_id != self.option_id:
            errors["value"] = "The value must belong to the selected option."
        if errors:
            raise ValidationError(errors)
