from urllib.parse import quote

from django.conf import settings
from django.core.files.storage import default_storage


def public_media_url(name: str) -> str | None:
    if not name:
        return None
    public_base_url = str(settings.S3_PUBLIC_BASE_URL).strip()
    if public_base_url:
        return f"{public_base_url.rstrip('/')}/{quote(name.lstrip('/'), safe='/')}"
    return default_storage.url(name)
