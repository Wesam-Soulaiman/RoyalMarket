from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.access_control.services import (
    MANAGE_ROLES_PERMISSION,
    employee_has_permission,
    ensure_roles_manager_exists,
)
from apps.accounts.models import CustomerProfile, EmployeeProfile, User
from apps.accounts.validators import normalize_phone_number, phone_number_validator
from apps.audit.services import AuditContext, record_audit_event
from apps.organizations.models import Branch, Organization


@transaction.atomic
def get_or_create_customer_profile(
    *,
    user: User,
    organization: Organization,
) -> tuple[CustomerProfile, bool]:
    existing = CustomerProfile.objects.filter(
        user=user,
        organization=organization,
    ).first()
    if existing is not None:
        return existing, False

    profile = CustomerProfile(user=user, organization=organization)
    profile.full_clean()
    profile.save()
    return profile, True


@transaction.atomic
def create_employee_profile(
    *,
    user: User,
    organization: Organization,
    employee_code: str,
    branch: Branch | None = None,
    job_title_ar: str = "",
    job_title_en: str = "",
    hired_at: date | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> EmployeeProfile:
    profile = EmployeeProfile(
        user=user,
        organization=organization,
        branch=branch,
        employee_code=employee_code.strip().upper(),
        job_title_ar=job_title_ar.strip(),
        job_title_en=job_title_en.strip(),
        hired_at=hired_at,
    )
    profile.full_clean()
    profile.save()
    record_audit_event(
        organization=organization,
        actor=performed_by,
        action="accounts.employee.created",
        resource_type="accounts.employee",
        resource_id=profile.id,
        new_values={
            "employee_code": profile.employee_code,
            "branch_id": profile.branch_id,
            "job_title_ar": profile.job_title_ar,
            "job_title_en": profile.job_title_en,
            "is_active": profile.is_active,
        },
        context=audit_context,
    )
    return profile


@transaction.atomic
def create_employee_account(
    *,
    phone_number: str,
    full_name: str,
    organization: Organization,
    employee_code: str,
    branch: Branch,
    job_title_ar: str = "",
    job_title_en: str = "",
    hired_at: date | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> EmployeeProfile:
    locked_organization = Organization.objects.select_for_update().get(pk=organization.pk)
    normalized_phone = normalize_phone_number(phone_number)
    phone_number_validator(normalized_phone)
    user = User.objects.select_for_update().filter(phone_number=normalized_phone).first()
    if user is None:
        user = User.objects.create_user(
            phone_number=normalized_phone,
            full_name=full_name.strip(),
        )
    elif not user.is_active:
        raise ValidationError({"phone_number": "Cannot employ an inactive user account."})
    elif not user.full_name.strip() and full_name.strip():
        user.full_name = full_name.strip()
        user.save(update_fields=("full_name",))

    if EmployeeProfile.objects.filter(
        organization=locked_organization,
        user=user,
    ).exists():
        raise ValidationError(
            {"phone_number": "This user is already an employee of the organization."}
        )

    return create_employee_profile(
        user=user,
        organization=locked_organization,
        branch=branch,
        employee_code=employee_code,
        job_title_ar=job_title_ar,
        job_title_en=job_title_en,
        hired_at=hired_at,
        performed_by=performed_by,
        audit_context=audit_context,
    )


@transaction.atomic
def update_employee_profile(
    employee: EmployeeProfile,
    *,
    employee_code: str,
    branch: Branch | None,
    job_title_ar: str = "",
    job_title_en: str = "",
    hired_at: date | None = None,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> EmployeeProfile:
    locked_organization = Organization.objects.select_for_update().get(pk=employee.organization_id)
    locked_employee = EmployeeProfile.objects.select_for_update().get(
        pk=employee.pk,
        organization=locked_organization,
    )
    old_values = {
        "employee_code": locked_employee.employee_code,
        "branch_id": locked_employee.branch_id,
        "job_title_ar": locked_employee.job_title_ar,
        "job_title_en": locked_employee.job_title_en,
        "hired_at": locked_employee.hired_at,
    }
    locked_employee.employee_code = employee_code
    locked_employee.branch = branch
    locked_employee.job_title_ar = job_title_ar
    locked_employee.job_title_en = job_title_en
    locked_employee.hired_at = hired_at
    locked_employee.full_clean()
    locked_employee.save(
        update_fields=(
            "employee_code",
            "branch",
            "job_title_ar",
            "job_title_en",
            "hired_at",
            "updated_at",
        )
    )
    new_values = {
        "employee_code": locked_employee.employee_code,
        "branch_id": locked_employee.branch_id,
        "job_title_ar": locked_employee.job_title_ar,
        "job_title_en": locked_employee.job_title_en,
        "hired_at": locked_employee.hired_at,
    }
    if old_values != new_values:
        record_audit_event(
            organization=locked_organization,
            actor=performed_by,
            action="accounts.employee.updated",
            resource_type="accounts.employee",
            resource_id=locked_employee.id,
            old_values=old_values,
            new_values=new_values,
            context=audit_context,
        )
    return locked_employee


@transaction.atomic
def set_employee_active(
    employee: EmployeeProfile,
    *,
    is_active: bool,
    performed_by: EmployeeProfile | None = None,
    audit_context: AuditContext | None = None,
) -> EmployeeProfile:
    locked_organization = Organization.objects.select_for_update().get(pk=employee.organization_id)
    locked_employee = EmployeeProfile.objects.select_for_update().get(
        pk=employee.pk,
        organization=locked_organization,
    )
    if locked_employee.is_active == is_active:
        return locked_employee

    was_roles_manager = employee_has_permission(
        locked_employee,
        MANAGE_ROLES_PERMISSION,
    )
    old_is_active = locked_employee.is_active
    locked_employee.is_active = is_active
    locked_employee.save(update_fields=("is_active", "updated_at"))
    if not is_active and was_roles_manager:
        ensure_roles_manager_exists(locked_organization.id)

    record_audit_event(
        organization=locked_organization,
        actor=performed_by,
        action=("accounts.employee.activated" if is_active else "accounts.employee.deactivated"),
        resource_type="accounts.employee",
        resource_id=locked_employee.id,
        old_values={"is_active": old_is_active},
        new_values={"is_active": is_active},
        context=audit_context,
    )
    return locked_employee
