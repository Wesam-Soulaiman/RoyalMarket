from dataclasses import dataclass

from django.db import transaction

from apps.organizations.models import Branch, Organization, Warehouse


@dataclass(frozen=True, slots=True)
class OrganizationSetup:
    organization: Organization
    branch: Branch
    warehouse: Warehouse


@transaction.atomic
def create_organization_with_defaults(
    *,
    organization_name_ar: str,
    organization_name_en: str,
    organization_slug: str,
    branch_name_ar: str,
    branch_name_en: str,
    branch_code: str,
    warehouse_name_ar: str,
    warehouse_name_en: str,
    warehouse_code: str,
) -> OrganizationSetup:
    organization = Organization(
        name_ar=organization_name_ar.strip(),
        name_en=organization_name_en.strip(),
        slug=organization_slug.strip().lower(),
    )
    organization.full_clean()
    organization.save()

    branch = Branch(
        organization=organization,
        name_ar=branch_name_ar.strip(),
        name_en=branch_name_en.strip(),
        code=branch_code.strip().upper(),
        is_default=True,
    )
    branch.full_clean()
    branch.save()

    warehouse = Warehouse(
        organization=organization,
        branch=branch,
        name_ar=warehouse_name_ar.strip(),
        name_en=warehouse_name_en.strip(),
        code=warehouse_code.strip().upper(),
        is_default=True,
    )
    warehouse.full_clean()
    warehouse.save()

    return OrganizationSetup(
        organization=organization,
        branch=branch,
        warehouse=warehouse,
    )
