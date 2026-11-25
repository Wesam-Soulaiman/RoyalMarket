from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.access_control.models import EmployeeRole, Permission, Role, RolePermission
from apps.accounts.models import EmployeeProfile, User
from apps.audit.services import AuditContext, record_audit_event
from apps.organizations.models import Organization

MANAGE_ROLES_PERMISSION = "roles.manage"
ROLE_RESOURCE_TYPE = "access.role"
EMPLOYEE_ROLE_RESOURCE_TYPE = "access.employee_role"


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


def ensure_roles_manager_exists(organization_id: UUID) -> None:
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
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Role:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    role = Role(
        organization=locked_organization,
        name_ar=name_ar,
        name_en=name_en,
        description_ar=description_ar,
        description_en=description_en,
    )
    role.full_clean()
    role.save()
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="access.role.created",
        resource_type=ROLE_RESOURCE_TYPE,
        resource_id=role.id,
        new_values={
            "name_ar": role.name_ar,
            "name_en": role.name_en,
            "is_active": role.is_active,
        },
        context=audit_context,
    )
    set_role_permissions(
        role,
        permission_codes,
        performed_by=performed_by,
        audit_context=audit_context,
    )
    return role


@transaction.atomic
def update_role(
    role: Role,
    *,
    name_ar: str,
    name_en: str,
    description_ar: str = "",
    description_en: str = "",
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Role:
    locked_organization = Organization.objects.select_for_update().get(pk=role.organization_id)
    locked_role = Role.objects.select_for_update().get(pk=role.pk)
    old_values = {
        "name_ar": locked_role.name_ar,
        "name_en": locked_role.name_en,
        "description_ar": locked_role.description_ar,
        "description_en": locked_role.description_en,
    }
    locked_role.name_ar = name_ar
    locked_role.name_en = name_en
    locked_role.description_ar = description_ar
    locked_role.description_en = description_en
    locked_role.full_clean()
    locked_role.save(
        update_fields=(
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "updated_at",
        )
    )
    new_values = {
        "name_ar": locked_role.name_ar,
        "name_en": locked_role.name_en,
        "description_ar": locked_role.description_ar,
        "description_en": locked_role.description_en,
    }
    if old_values != new_values:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="access.role.updated",
            resource_type=ROLE_RESOURCE_TYPE,
            resource_id=locked_role.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked_role


@transaction.atomic
def copy_role(
    source_role: Role,
    *,
    name_ar: str,
    name_en: str,
    description_ar: str | None = None,
    description_en: str | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Role:
    locked_organization = Organization.objects.select_for_update().get(
        pk=source_role.organization_id
    )
    locked_source = Role.objects.select_for_update().get(
        pk=source_role.pk,
        organization=locked_organization,
    )
    permission_codes = list(
        locked_source.role_permissions.filter(permission__is_active=True)
        .order_by("permission__code")
        .values_list("permission__code", flat=True)
    )
    copied_role = create_role(
        organization=locked_organization,
        name_ar=name_ar,
        name_en=name_en,
        description_ar=(locked_source.description_ar if description_ar is None else description_ar),
        description_en=(locked_source.description_en if description_en is None else description_en),
        permission_codes=permission_codes,
        performed_by=performed_by,
        audit_context=audit_context,
    )
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="access.role.copied",
        resource_type=ROLE_RESOURCE_TYPE,
        resource_id=copied_role.id,
        metadata={"source_role_id": locked_source.id},
        context=audit_context,
    )
    return copied_role


@transaction.atomic
def set_role_permissions(
    role: Role,
    permission_codes: Iterable[str],
    *,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> list[Permission]:
    locked_role = Role.objects.select_for_update().get(pk=role.pk)
    locked_organization = Organization.objects.select_for_update().get(
        pk=locked_role.organization_id
    )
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
        ensure_roles_manager_exists(locked_role.organization_id)

    if existing_codes != requested_codes:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="access.role.permissions_changed",
            resource_type=ROLE_RESOURCE_TYPE,
            resource_id=locked_role.id,
            old_values={"permission_codes": sorted(existing_codes)},
            new_values={"permission_codes": sorted(requested_codes)},
            context=audit_context,
        )

    return [permissions[code] for code in sorted(requested_codes)]


@transaction.atomic
def assign_role(
    *,
    employee: EmployeeProfile,
    role: Role,
    assigned_by: User | None = None,
    expires_at: datetime | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> EmployeeRole:
    locked_organization = Organization.objects.select_for_update().get(pk=employee.organization_id)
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

    previous_assignment = (
        EmployeeRole.objects.select_for_update()
        .filter(
            organization_id=locked_employee.organization_id,
            employee=locked_employee,
            role=locked_role,
        )
        .first()
    )
    old_values: dict[str, object] = {}
    if previous_assignment is not None:
        old_values = {
            "is_active": previous_assignment.is_active,
            "expires_at": previous_assignment.expires_at,
            "assigned_by_id": previous_assignment.assigned_by_id,
        }

    effective_assigned_by = assigned_by
    if effective_assigned_by is None and performed_by is not None:
        effective_assigned_by = performed_by.user
    assignment, _created = EmployeeRole.objects.update_or_create(
        organization_id=locked_employee.organization_id,
        employee=locked_employee,
        role=locked_role,
        defaults={
            "assigned_by": effective_assigned_by,
            "expires_at": expires_at,
            "is_active": True,
        },
    )
    assignment.full_clean()
    assignment.save()
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="access.employee_role.assigned",
        resource_type=EMPLOYEE_ROLE_RESOURCE_TYPE,
        resource_id=assignment.id,
        old_values=old_values,
        new_values={
            "employee_id": assignment.employee_id,
            "role_id": assignment.role_id,
            "is_active": assignment.is_active,
            "expires_at": assignment.expires_at,
            "assigned_by_id": assignment.assigned_by_id,
        },
        context=audit_context,
    )
    return assignment


@transaction.atomic
def revoke_role_assignment(
    assignment: EmployeeRole,
    *,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> EmployeeRole:
    locked_organization = Organization.objects.select_for_update().get(
        pk=assignment.organization_id
    )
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
        ensure_roles_manager_exists(locked_assignment.organization_id)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="access.employee_role.revoked",
        resource_type=EMPLOYEE_ROLE_RESOURCE_TYPE,
        resource_id=locked_assignment.id,
        old_values={"is_active": True},
        new_values={"is_active": False},
        metadata={
            "employee_id": locked_assignment.employee_id,
            "role_id": locked_assignment.role_id,
        },
        context=audit_context,
    )
    return locked_assignment


@transaction.atomic
def deactivate_role(
    role: Role,
    *,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Role:
    locked_organization = Organization.objects.select_for_update().get(pk=role.organization_id)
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
        ensure_roles_manager_exists(locked_role.organization_id)
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="access.role.deactivated",
        resource_type=ROLE_RESOURCE_TYPE,
        resource_id=locked_role.id,
        old_values={"is_active": True},
        new_values={"is_active": False},
        context=audit_context,
    )
    return locked_role


@transaction.atomic
def activate_role(
    role: Role,
    *,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> Role:
    locked_organization = Organization.objects.select_for_update().get(pk=role.organization_id)
    locked_role = Role.objects.select_for_update().get(pk=role.pk)
    if locked_role.is_active:
        return locked_role

    locked_role.is_active = True
    locked_role.save(update_fields=("is_active", "updated_at"))
    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action="access.role.activated",
        resource_type=ROLE_RESOURCE_TYPE,
        resource_id=locked_role.id,
        old_values={"is_active": False},
        new_values={"is_active": True},
        context=audit_context,
    )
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
