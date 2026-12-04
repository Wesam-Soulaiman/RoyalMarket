from django.core.exceptions import ImproperlyConfigured

from config.settings.base import *  # noqa: F403
from config.settings.base import env

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=3600)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = env.bool("DJANGO_SECURE_HSTS_PRELOAD", default=False)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

_PLACEHOLDER_FRAGMENTS = (
    "change-in-production",
    "replace-with",
    "example",
    "unsafe-development",
    "local-development",
    "dev_password",
)


def _reject_placeholder(name: str, value: str) -> None:
    normalized = value.strip().lower()
    if not normalized or any(fragment in normalized for fragment in _PLACEHOLDER_FRAGMENTS):
        raise ImproperlyConfigured(f"{name} must be configured for production.")


if APP_ENV != "production":  # noqa: F405
    raise ImproperlyConfigured("APP_ENV must be 'production' when using production settings.")

if E2E_SEED_ENABLED:  # noqa: F405
    raise ImproperlyConfigured("E2E_SEED_ENABLED must be false in production.")

_reject_placeholder("DJANGO_SECRET_KEY", SECRET_KEY)
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must contain at least 50 characters.")

_database_password = str(DATABASES["default"]["PASSWORD"])  # noqa: F405
_reject_placeholder("POSTGRES_PASSWORD", _database_password)
if len(_database_password) < 16:
    raise ImproperlyConfigured("POSTGRES_PASSWORD must contain at least 16 characters.")

if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must list explicit production hosts.")

if not CSRF_TRUSTED_ORIGINS:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_CSRF_TRUSTED_ORIGINS is required in production.")

if OTP_PROVIDER != "sms_api":  # noqa: F405
    raise ImproperlyConfigured("OTP_PROVIDER must be 'sms_api' in production.")
_reject_placeholder("SMS_URL", SMS_URL)  # noqa: F405
_reject_placeholder("SMS_API_KEY", SMS_API_KEY)  # noqa: F405
_reject_placeholder("OTP_HASH_SECRET", OTP_HASH_SECRET)  # noqa: F405

if STORAGE_BACKEND not in {"filesystem", "s3"}:  # noqa: F405
    raise ImproperlyConfigured("STORAGE_BACKEND must be either 'filesystem' or 's3'.")

if STORAGE_BACKEND == "s3":  # noqa: F405
    _reject_placeholder("S3_BUCKET_NAME", S3_BUCKET_NAME)  # noqa: F405
    if bool(S3_ACCESS_KEY) != bool(S3_SECRET_KEY):  # noqa: F405
        raise ImproperlyConfigured(
            "S3_ACCESS_KEY and S3_SECRET_KEY must be configured together."
        )
    if S3_ENDPOINT_URL and not S3_PUBLIC_BASE_URL:  # noqa: F405
        raise ImproperlyConfigured(
            "S3_PUBLIC_BASE_URL is required with a custom S3_ENDPOINT_URL."
        )
