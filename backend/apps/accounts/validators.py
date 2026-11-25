import re

from django.core.validators import RegexValidator

phone_number_validator = RegexValidator(
    regex=r"^\+[1-9]\d{7,14}$",
    message="Enter the phone number in international format, for example +9639XXXXXXXX.",
)


def normalize_phone_number(phone_number: str) -> str:
    """Normalize harmless separators and the international 00 prefix."""
    normalized = re.sub(r"[\s()\-]", "", phone_number.strip())

    if normalized.startswith("00"):
        normalized = f"+{normalized[2:]}"

    return normalized
