from io import StringIO

import pytest
from django.core.management import call_command

from apps.organizations.models import Branch, Organization, Warehouse


@pytest.mark.django_db
def test_bootstrap_store_is_idempotent() -> None:
    first_output = StringIO()
    second_output = StringIO()

    call_command("bootstrap_store", stdout=first_output)
    call_command("bootstrap_store", stdout=second_output)

    assert Organization.objects.count() == 1
    assert Branch.objects.count() == 1
    assert Warehouse.objects.count() == 1
    assert Organization.objects.get().slug == "royal-market"
    assert Branch.objects.get().is_default
    assert Warehouse.objects.get().is_default
    assert "Store created" in first_output.getvalue()
    assert "Store already exists" in second_output.getvalue()
