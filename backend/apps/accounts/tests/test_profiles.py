import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError

from apps.accounts.models import CustomerProfile, EmployeeProfile, User
from apps.accounts.services.profiles import (
    create_employee_profile,
    get_or_create_customer_profile,
)
from apps.organizations.models import Organization
from apps.organizations.services import OrganizationSetup, create_organization_with_defaults


def _user(phone_number: str = "+963944200001") -> User:
    return User.objects.create_user(phone_number=phone_number, full_name="Test User")


def _store(slug: str = "royal-market") -> OrganizationSetup:
    return create_organization_with_defaults(
        organization_name_ar=f"متجر {slug}",
        organization_name_en=f"Store {slug}",
        organization_slug=slug,
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )


@pytest.mark.django_db
def test_customer_profile_is_idempotent_per_organization() -> None:
    user = _user()
    store = _store()

    first, first_created = get_or_create_customer_profile(
        user=user,
        organization=store.organization,
    )
    second, second_created = get_or_create_customer_profile(
        user=user,
        organization=store.organization,
    )

    assert first == second
    assert first_created
    assert not second_created
    assert CustomerProfile.objects.count() == 1


@pytest.mark.django_db
def test_customer_can_belong_to_multiple_organizations() -> None:
    user = _user()
    first_store = _store("first-store")
    second_store = _store("second-store")

    get_or_create_customer_profile(user=user, organization=first_store.organization)
    get_or_create_customer_profile(user=user, organization=second_store.organization)

    assert CustomerProfile.objects.filter(user=user).count() == 2
    assert set(
        CustomerProfile.objects.filter(user=user).values_list(
            "organization__slug",
            flat=True,
        )
    ) == {"first-store", "second-store"}


@pytest.mark.django_db
def test_employee_profile_normalizes_code_and_titles() -> None:
    user = _user()
    store = _store()

    employee = create_employee_profile(
        user=user,
        organization=store.organization,
        branch=store.branch,
        employee_code=" emp-001 ",
        job_title_ar=" خدمة عملاء ",
        job_title_en=" Customer Service ",
    )

    assert employee.employee_code == "EMP-001"
    assert employee.job_title_ar == "خدمة عملاء"
    assert employee.job_title_en == "Customer Service"
    assert employee.branch == store.branch


@pytest.mark.django_db
def test_employee_rejects_branch_from_another_organization() -> None:
    user = _user()
    first_store = _store("first-store")
    second_store = _store("second-store")

    with pytest.raises(ValidationError, match="same organization"):
        create_employee_profile(
            user=user,
            organization=second_store.organization,
            branch=first_store.branch,
            employee_code="EMP-001",
        )

    assert not EmployeeProfile.objects.exists()


@pytest.mark.django_db
def test_profile_protects_user_history_from_deletion() -> None:
    user = _user()
    store = _store()
    get_or_create_customer_profile(user=user, organization=store.organization)

    with pytest.raises(ProtectedError):
        user.delete()

    assert User.objects.filter(id=user.id).exists()
    assert Organization.objects.filter(id=store.organization.id).exists()
