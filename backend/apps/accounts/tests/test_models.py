import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import User


@pytest.mark.django_db
def test_create_user_uses_normalized_phone_number() -> None:
    user = User.objects.create_user(
        phone_number="00963 944 123 456",
        full_name="Test Customer",
    )

    assert user.phone_number == "+963944123456"
    assert user.get_full_name() == "Test Customer"
    assert not user.has_usable_password()
    assert not user.is_phone_verified


@pytest.mark.django_db
def test_create_user_rejects_non_international_phone_number() -> None:
    with pytest.raises(ValidationError):
        User.objects.create_user(phone_number="0944123456")


@pytest.mark.django_db
def test_create_superuser_sets_required_flags() -> None:
    user = User.objects.create_superuser(
        phone_number="+963944123456",
        password="strong-test-password",
    )

    assert user.is_staff
    assert user.is_superuser
    assert user.is_active
    assert user.check_password("strong-test-password")
