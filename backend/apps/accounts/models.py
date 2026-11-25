import uuid
from typing import ClassVar

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Trim, Upper
from django.utils import timezone

from apps.accounts.managers import UserManager
from apps.accounts.validators import normalize_phone_number, phone_number_validator
from apps.common.models import TenantModel


class User(AbstractBaseUser, PermissionsMixin):
    class Language(models.TextChoices):
        ARABIC = "ar", "Arabic"
        ENGLISH = "en", "English"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(
        max_length=16,
        unique=True,
        validators=[phone_number_validator],
    )
    full_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    preferred_language = models.CharField(
        max_length=2,
        choices=Language.choices,
        default=Language.ARABIC,
    )
    is_phone_verified = models.BooleanField(default=False)
    marketing_notifications_enabled = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        ordering = ("-date_joined",)
        verbose_name = "user"
        verbose_name_plural = "users"

    def clean(self) -> None:
        super().clean()
        self.phone_number = normalize_phone_number(self.phone_number)
        self.email = self.__class__.objects.normalize_email(self.email)

    def get_full_name(self) -> str:
        return self.full_name.strip()

    def get_short_name(self) -> str:
        return self.full_name.strip() or self.phone_number

    def __str__(self) -> str:
        return self.full_name.strip() or self.phone_number


class CustomerProfile(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="customer_profiles",
        db_index=False,
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="customer_profiles",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "-created_at", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "user"),
                name="accounts_customer_org_user_uniq",
            )
        ]

    def __str__(self) -> str:
        return f"{self.organization.name_ar} — {self.user}"


class EmployeeProfile(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="employee_profiles",
        db_index=False,
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="employee_profiles",
    )
    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.PROTECT,
        related_name="employee_profiles",
        blank=True,
        null=True,
    )
    employee_code = models.CharField(max_length=50)
    job_title_ar = models.CharField(max_length=150, blank=True)
    job_title_en = models.CharField(max_length=150, blank=True)
    is_active = models.BooleanField(default=True)
    hired_at = models.DateField(blank=True, null=True)

    class Meta:
        ordering = ("organization_id", "employee_code", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "user"),
                name="accounts_employee_org_user_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "employee_code"),
                name="accounts_employee_org_code_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(employee_code="")
                & models.Q(employee_code=Upper(Trim("employee_code"))),
                name="accounts_employee_code_canonical",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.employee_code = self.employee_code.strip().upper()
        self.job_title_ar = self.job_title_ar.strip()
        self.job_title_en = self.job_title_en.strip()

        branch = self.branch
        if (
            branch is not None
            and self.organization_id
            and branch.organization_id != self.organization_id
        ):
            raise ValidationError(
                {"branch": "The employee branch must belong to the same organization."}
            )

    def __str__(self) -> str:
        return f"{self.employee_code} — {self.user}"
