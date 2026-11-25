from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower, Trim

from apps.common.models import TenantModel, UUIDTimestampedModel

permission_code_validator = RegexValidator(
    regex=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$",
    message="Use a lowercase dotted permission code such as products.update.",
)


class Permission(UUIDTimestampedModel):
    """A system capability that can be attached to any organization role."""

    code = models.CharField(
        max_length=100,
        validators=[permission_code_validator],
        db_index=False,
    )
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("code", "id")
        constraints = [
            models.UniqueConstraint(fields=("code",), name="access_permission_code_uniq"),
            models.CheckConstraint(
                condition=~models.Q(code="") & models.Q(code=Lower(Trim("code"))),
                name="access_permission_code_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="access_permission_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="access_permission_name_en_canonical",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.code = self.code.strip().lower()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.description_ar = self.description_ar.strip()
        self.description_en = self.description_en.strip()

    @property
    def module(self) -> str:
        return self.code.partition(".")[0]

    def __str__(self) -> str:
        return f"{self.code} — {self.name_ar}"


class Role(TenantModel):
    """A fully customizable role owned by one organization."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="roles",
        db_index=False,
    )
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("organization_id", "name_ar", "id")
        indexes = [
            models.Index(
                fields=("organization", "is_active"),
                name="access_role_org_active_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "name_ar"),
                name="access_role_org_name_ar_uniq",
            ),
            models.UniqueConstraint(
                fields=("organization", "name_en"),
                name="access_role_org_name_en_uniq",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_ar="") & models.Q(name_ar=Trim("name_ar")),
                name="access_role_name_ar_canonical",
            ),
            models.CheckConstraint(
                condition=~models.Q(name_en="") & models.Q(name_en=Trim("name_en")),
                name="access_role_name_en_canonical",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        self.name_ar = self.name_ar.strip()
        self.name_en = self.name_en.strip()
        self.description_ar = self.description_ar.strip()
        self.description_en = self.description_en.strip()

    def display_name(self, language: str) -> str:
        if language == "en":
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en

    def __str__(self) -> str:
        return f"{self.organization.name_ar} — {self.name_ar}"


class RolePermission(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="role_permissions",
        db_index=False,
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="role_permissions",
    )
    permission = models.ForeignKey(
        Permission,
        on_delete=models.PROTECT,
        related_name="role_permissions",
    )

    class Meta:
        ordering = ("organization_id", "role_id", "permission_id", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "role", "permission"),
                name="access_role_permission_uniq",
            )
        ]

    def clean(self) -> None:
        super().clean()
        role = self.role
        if self.organization_id and role.organization_id != self.organization_id:
            raise ValidationError(
                {"role": "The role permission must belong to the same organization."}
            )

    def __str__(self) -> str:
        return f"{self.role.name_ar} — {self.permission.code}"


class EmployeeRole(TenantModel):
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="employee_roles",
        db_index=False,
    )
    employee = models.ForeignKey(
        "accounts.EmployeeProfile",
        on_delete=models.PROTECT,
        related_name="role_assignments",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="employee_roles",
    )
    assigned_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        related_name="assigned_employee_roles",
        blank=True,
        null=True,
    )
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ("organization_id", "employee_id", "role_id", "id")
        indexes = [
            models.Index(
                fields=("organization", "role", "is_active", "expires_at"),
                name="access_er_org_role_active_idx",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "employee", "role"),
                name="access_employee_role_uniq",
            )
        ]

    def clean(self) -> None:
        super().clean()
        employee = self.employee
        role = self.role
        errors: dict[str, str] = {}
        if self.organization_id and employee.organization_id != self.organization_id:
            errors["employee"] = "The employee role must belong to the same organization."
        if self.organization_id and role.organization_id != self.organization_id:
            errors["role"] = "The assigned role must belong to the same organization."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.employee.employee_code} — {self.role.name_ar}"
