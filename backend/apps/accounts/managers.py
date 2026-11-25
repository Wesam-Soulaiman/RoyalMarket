from typing import TYPE_CHECKING, Any

from django.contrib.auth.base_user import BaseUserManager

from apps.accounts.validators import normalize_phone_number, phone_number_validator

if TYPE_CHECKING:
    from apps.accounts.models import User


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def create_user(
        self,
        phone_number: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        if not phone_number:
            raise ValueError("The phone number must be provided.")

        normalized_phone_number = normalize_phone_number(phone_number)
        phone_number_validator(normalized_phone_number)

        user = self.model(phone_number=normalized_phone_number, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        phone_number: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("A superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("A superuser must have is_superuser=True.")

        return self.create_user(phone_number, password, **extra_fields)
