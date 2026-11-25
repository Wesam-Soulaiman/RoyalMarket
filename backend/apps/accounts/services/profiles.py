from datetime import date

from django.db import transaction

from apps.accounts.models import CustomerProfile, EmployeeProfile, User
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
    return profile
