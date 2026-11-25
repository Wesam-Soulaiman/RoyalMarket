from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.access_control.models import EmployeeRole, Permission, Role, RolePermission
from apps.accounts.models import EmployeeProfile, User
from apps.organizations.models import Organization

MANAGE_ROLES_PERMISSION = "roles.manage"


def _active_employee_roles(at: datetime | None = None) -> QuerySet[EmployeeRole]:
    effective_at = at or timezone.now()
    return EmployeeRole.objects.filter(
        is_active=True,
        employee__is_active=True,
        employee__user__is_active=True,
        role__is_active=True,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=effective_at))


def _organization_has_permission_holder(
    organization_id: UUID,
    permission_code: str,
    *,
    at: datetime | None = None,
) -> bool:
    return (
        _active_employee_roles(at)
        .filter(
            organization_id=organization_id,
            role__role_permissions__organization_id=organization_id,
            role__role_permissions__permission__code=permission_code,
            role__role_permissions__permission__is_active=True,
        )
        .exists()
    )


def _ensure_roles_manager_exists(organization_id: UUID) -> None:
    if not _organization_has_permission_holder(
        organization_id,
        MANAGE_ROLES_PERMISSION,
    ):
        raise ValidationError(
            "This action would remove the last active employee who can manage roles."
        )


def _normalize_permission_codes(permission_codes: Iterable[str]) -> set[str]:
    codes = {code.strip().lower() for code in permission_codes if code.strip()}
    return codes


@transaction.atomic
def create_role(
    *,
    organization: Organization,
    name_ar: str,
    name_en: str,
    permission_codes: Iterable[str] = (),
    description_ar: str = "",
    description_en: str = "",
) -> Role:
    Organization.objects.select_for_update().get(pk=organization.pk)
    role = Role(
        organization=organization,
        name_ar=name_ar,
        name_en=name_en,
        description_ar=description_ar,
        description_en=description_en,
    )
    role.full_clean()
    role.save()
    set_role_permissions(role, permission_codes)
    return role


@transaction.atomic
def set_role_permissions(role: Role, permission_codes: Iterable[str]) -> list[Permission]:
    locked_role = Role.objects.select_for_update().get(pk=role.pk)
    Organization.objects.select_for_update().get(pk=locked_role.organization_id)
    requested_codes = _normalize_permission_codes(permission_codes)
    permissions = {
        permission.code: permission
        for permission in Permission.objects.filter(
            code__in=requested_codes,
            is_active=True,
        )
    }
    missing_codes = requested_codes - permissions.keys()
    if missing_codes:
        missing_list = ", ".join(sorted(missing_codes))
        raise ValidationError(
            {"permission_codes": f"Unknown or inactive permissions: {missing_list}"}
        )

    existing_codes = set(
        RolePermission.objects.filter(role=locked_role).values_list(
            "permission__code",
            flat=True,
        )
    )
    codes_to_remove = existing_codes - requested_codes
    RolePermission.objects.filter(
        role=locked_role,
        permission__code__in=codes_to_remove,
    ).delete()

    RolePermission.objects.bulk_create(
        [
            RolePermission(
                organization_id=locked_role.organization_id,
                role=locked_role,
                permission=permissions[code],
            )
            for code in requested_codes - existing_codes
        ]
    )

    if MANAGE_ROLES_PERMISSION in codes_to_remove:
        _ensure_roles_manager_exists(locked_role.organization_id)

    return [permissions[code] for code in sorted(requested_codes)]


@transaction.atomic
def assign_role(
    *,
    employee: EmployeeProfile,
    role: Role,
    assigned_by: User | None = None,
    expires_at: datetime | None = None,
) -> EmployeeRole:
    Organization.objects.select_for_update().get(pk=employee.organization_id)
    locked_employee = EmployeeProfile.objects.select_for_update().get(pk=employee.pk)
    locked_role = Role.objects.select_for_update().get(pk=role.pk)

    errors: dict[str, str] = {}
    if locked_employee.organization_id != locked_role.organization_id:
        errors["role"] = "The role and employee must belong to the same organization."
    if not locked_employee.is_active:
        errors["employee"] = "Cannot assign a role to an inactive employee."
    if not locked_role.is_active:
        errors["role"] = "Cannot assign an inactive role."
    if expires_at is not None and expires_at <= timezone.now():
        errors["expires_at"] = "The expiration time must be in the future."
    if errors:
        raise ValidationError(errors)

    assignment, _created = EmployeeRole.objects.update_or_create(
        organization_id=locked_employee.organization_id,
        employee=locked_employee,
        role=locked_role,
        defaults={
            "assigned_by": assigned_by,
            "expires_at": expires_at,
            "is_active": True,
        },
    )
    assignment.full_clean()
    assignment.save()
    return assignment


@transaction.atomic
def revoke_role_assignment(assignment: EmployeeRole) -> EmployeeRole:
    Organization.objects.select_for_update().get(pk=assignment.organization_id)
    locked_assignment = EmployeeRole.objects.select_for_update().get(pk=assignment.pk)
    if not locked_assignment.is_active:
        return locked_assignment

    locked_assignment.is_active = False
    locked_assignment.save(update_fields=("is_active", "updated_at"))
    if RolePermission.objects.filter(
        role=locked_assignment.role,
        permission__code=MANAGE_ROLES_PERMISSION,
        permission__is_active=True,
    ).exists():
        _ensure_roles_manager_exists(locked_assignment.organization_id)
    return locked_assignment


@transaction.atomic
def deactivate_role(role: Role) -> Role:
    Organization.objects.select_for_update().get(pk=role.organization_id)
    locked_role = Role.objects.select_for_update().get(pk=role.pk)
    if not locked_role.is_active:
        return locked_role

    locked_role.is_active = False
    locked_role.save(update_fields=("is_active", "updated_at"))
    if RolePermission.objects.filter(
        role=locked_role,
        permission__code=MANAGE_ROLES_PERMISSION,
        permission__is_active=True,
    ).exists():
        _ensure_roles_manager_exists(locked_role.organization_id)
    return locked_role


def get_effective_permission_codes(
    employee: EmployeeProfile,
    *,
    at: datetime | None = None,
) -> set[str]:
    return set(
        Permission.objects.filter(
            is_active=True,
            role_permissions__organization_id=employee.organization_id,
            role_permissions__role__employee_roles__organization_id=employee.organization_id,
            role_permissions__role__employee_roles__employee=employee,
            role_permissions__role__employee_roles__in=_active_employee_roles(at),
        )
        .values_list("code", flat=True)
        .distinct()
    )


def employee_has_permission(
    employee: EmployeeProfile,
    permission_code: str,
    *,
    at: datetime | None = None,
) -> bool:
    normalized_code = permission_code.strip().lower()
    if not normalized_code:
        return False
    return normalized_code in get_effective_permission_codes(employee, at=at)
