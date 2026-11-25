import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError

from apps.organizations.models import Branch, Organization, Warehouse
from apps.organizations.services import create_organization_with_defaults


def _organization(slug: str = "royal-market") -> Organization:
    organization = Organization(
        name_ar="رويال ماركت",
        name_en="Royal Market",
        slug=slug,
    )
    organization.full_clean()
    organization.save()
    return organization


@pytest.mark.django_db
def test_create_organization_with_default_branch_and_warehouse() -> None:
    setup = create_organization_with_defaults(
        organization_name_ar=" رويال ماركت ",
        organization_name_en=" Royal Market ",
        organization_slug=" Royal-Market ",
        branch_name_ar=" الفرع الرئيسي ",
        branch_name_en=" Main Branch ",
        branch_code=" main ",
        warehouse_name_ar=" المستودع الرئيسي ",
        warehouse_name_en=" Main Warehouse ",
        warehouse_code=" main-wh ",
    )

    assert setup.organization.slug == "royal-market"
    assert setup.branch.code == "MAIN"
    assert setup.branch.organization == setup.organization
    assert setup.branch.is_default
    assert setup.warehouse.code == "MAIN-WH"
    assert setup.warehouse.organization == setup.organization
    assert setup.warehouse.branch == setup.branch
    assert setup.warehouse.is_default


@pytest.mark.django_db
def test_branch_code_is_unique_case_insensitively_per_organization() -> None:
    organization = _organization()
    Branch.objects.create(
        organization=organization,
        name_ar="الفرع الأول",
        name_en="First Branch",
        code="MAIN",
    )
    duplicate = Branch(
        organization=organization,
        name_ar="الفرع الثاني",
        name_en="Second Branch",
        code="main",
    )

    with pytest.raises(ValidationError):
        duplicate.full_clean()


@pytest.mark.django_db
def test_same_branch_code_is_allowed_in_another_organization() -> None:
    first_organization = _organization("first-store")
    second_organization = _organization("second-store")

    first = Branch.objects.create(
        organization=first_organization,
        name_ar="رئيسي",
        name_en="Main",
        code="MAIN",
    )
    second = Branch(
        organization=second_organization,
        name_ar="رئيسي",
        name_en="Main",
        code="main",
    )
    second.full_clean()
    second.save()

    assert first.organization != second.organization


@pytest.mark.django_db
def test_warehouse_rejects_branch_from_another_organization() -> None:
    first_organization = _organization("first-store")
    second_organization = _organization("second-store")
    branch = Branch.objects.create(
        organization=first_organization,
        name_ar="رئيسي",
        name_en="Main",
        code="MAIN",
    )
    warehouse = Warehouse(
        organization=second_organization,
        branch=branch,
        name_ar="مستودع",
        name_en="Warehouse",
        code="WH",
    )

    with pytest.raises(ValidationError, match="same organization"):
        warehouse.full_clean()


@pytest.mark.django_db
def test_hierarchy_is_protected_from_accidental_deletion() -> None:
    setup = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )

    with pytest.raises(ProtectedError):
        setup.organization.delete()
    with pytest.raises(ProtectedError):
        setup.branch.delete()


@pytest.mark.django_db
def test_only_one_default_branch_and_warehouse_are_allowed() -> None:
    setup = create_organization_with_defaults(
        organization_name_ar="رويال ماركت",
        organization_name_en="Royal Market",
        organization_slug="royal-market",
        branch_name_ar="الفرع الرئيسي",
        branch_name_en="Main Branch",
        branch_code="MAIN",
        warehouse_name_ar="المستودع الرئيسي",
        warehouse_name_en="Main Warehouse",
        warehouse_code="MAIN-WH",
    )
    another_branch = Branch(
        organization=setup.organization,
        name_ar="فرع ثانٍ",
        name_en="Second Branch",
        code="SECOND",
        is_default=True,
    )
    another_warehouse = Warehouse(
        organization=setup.organization,
        branch=setup.branch,
        name_ar="مستودع ثانٍ",
        name_en="Second Warehouse",
        code="SECOND-WH",
        is_default=True,
    )

    with pytest.raises(ValidationError):
        another_branch.full_clean()
    with pytest.raises(ValidationError):
        another_warehouse.full_clean()


@pytest.mark.django_db
def test_setup_rolls_back_when_any_child_is_invalid() -> None:
    with pytest.raises(ValidationError):
        create_organization_with_defaults(
            organization_name_ar="رويال ماركت",
            organization_name_en="Royal Market",
            organization_slug="royal-market",
            branch_name_ar="الفرع الرئيسي",
            branch_name_en="Main Branch",
            branch_code="MAIN",
            warehouse_name_ar="المستودع الرئيسي",
            warehouse_name_en="",
            warehouse_code="MAIN-WH",
        )

    assert not Organization.objects.exists()
    assert not Branch.objects.exists()
    assert not Warehouse.objects.exists()
