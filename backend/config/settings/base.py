from pathlib import Path

import environ  # type: ignore[import-untyped]
import structlog
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext_lazy as _
from structlog.types import Processor

BASE_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_DIR = BASE_DIR.parent

env = environ.Env()
environ.Env.read_env(PROJECT_DIR / ".env", overwrite=False)

APP_ENV = env("APP_ENV", default="development")
SECRET_KEY = env("DJANGO_SECRET_KEY", default="unsafe-development-key")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
E2E_SEED_ENABLED = env.bool("E2E_SEED_ENABLED", default=False)

ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS",
    default=["localhost", "127.0.0.1", "backend"],
)
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = True

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "channels",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    "rest_framework",
]

LOCAL_APPS = [
    "apps.access_control.apps.AccessControlConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.audit.apps.AuditConfig",
    "apps.catalog.apps.CatalogConfig",
    "apps.common.apps.CommonConfig",
    "apps.delivery.apps.DeliveryConfig",
    "apps.inventory.apps.InventoryConfig",
    "apps.notifications.apps.NotificationsConfig",
    "apps.orders.apps.OrdersConfig",
    "apps.organizations.apps.OrganizationsConfig",
    "apps.pos.apps.PosConfig",
    "apps.procurement.apps.ProcurementConfig",
    "apps.promotions.apps.PromotionsConfig",
    "apps.reports.apps.ReportsConfig",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "apps.common.middleware.RequestIDMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", default="royal_market"),
        "USER": env("POSTGRES_USER", default="royal_market"),
        "PASSWORD": env("POSTGRES_PASSWORD", default="royal_market_dev_password"),
        "HOST": env("POSTGRES_HOST", default="postgres"),
        "PORT": env.int("POSTGRES_PORT", default=5432),
        "CONN_MAX_AGE": env.int("DATABASE_CONN_MAX_AGE", default=60),
        "CONN_HEALTH_CHECKS": True,
    }
}

REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")
CHANNEL_REDIS_SOCKET_TIMEOUT_SECONDS = env.float(
    "CHANNEL_REDIS_SOCKET_TIMEOUT_SECONDS", default=10.0
)
CHANNEL_REDIS_CONNECT_TIMEOUT_SECONDS = env.float(
    "CHANNEL_REDIS_CONNECT_TIMEOUT_SECONDS", default=5.0
)
CHANNEL_REDIS_HEALTH_CHECK_INTERVAL_SECONDS = env.int(
    "CHANNEL_REDIS_HEALTH_CHECK_INTERVAL_SECONDS", default=30
)
if CHANNEL_REDIS_SOCKET_TIMEOUT_SECONDS <= 5:
    raise ImproperlyConfigured(
        "CHANNEL_REDIS_SOCKET_TIMEOUT_SECONDS must be greater than the 5-second "
        "channels-redis blocking receive timeout."
    )
REPORT_DASHBOARD_CACHE_TIMEOUT = env.int("REPORT_DASHBOARD_CACHE_TIMEOUT", default=60)
PROMOTIONS_CACHE_TIMEOUT = env.int("PROMOTIONS_CACHE_TIMEOUT", default=60)

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": env("CACHE_URL", default=REDIS_URL),
        "KEY_PREFIX": f"royalmarket:{APP_ENV}",
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "IGNORE_EXCEPTIONS": True,
        },
        "TIMEOUT": env.int("CACHE_DEFAULT_TIMEOUT", default=300),
    }
}

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [
                {
                    "address": env("CHANNEL_REDIS_URL", default=REDIS_URL),
                    # redis-py 8 defaults to the same five seconds used by
                    # channels-redis BZPOPMIN, which races the server response.
                    "socket_timeout": CHANNEL_REDIS_SOCKET_TIMEOUT_SECONDS,
                    "socket_connect_timeout": CHANNEL_REDIS_CONNECT_TIMEOUT_SECONDS,
                    "health_check_interval": CHANNEL_REDIS_HEALTH_CHECK_INTERVAL_SECONDS,
                }
            ],
            "prefix": f"royalmarket:{APP_ENV}:channels",
        },
    }
}

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=REDIS_URL)
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = env.int("CELERY_TASK_TIME_LIMIT", default=30 * 60)

FCM_ENABLED = env.bool("FCM_ENABLED", default=False)
FIREBASE_PROJECT_ID = env("FIREBASE_PROJECT_ID", default="")
STOREFRONT_PUBLIC_URL = env("STOREFRONT_PUBLIC_URL", default="http://localhost:5174").rstrip("/")
PUSH_REGISTRATION_STALE_DAYS = env.int("PUSH_REGISTRATION_STALE_DAYS", default=90)
CELERY_TASK_SOFT_TIME_LIMIT = env.int("CELERY_TASK_SOFT_TIME_LIMIT", default=25 * 60)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = env("TIME_ZONE", default="Asia/Damascus")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTH_USER_MODEL = "accounts.User"

OTP_PROVIDER = env("OTP_PROVIDER", default="stub")
OTP_STUB_CODE = env("OTP_STUB_CODE", default="123456")
OTP_TTL_SECONDS = env.int("OTP_TTL_SECONDS", default=300)
OTP_RESEND_COOLDOWN_SECONDS = env.int("OTP_RESEND_COOLDOWN_SECONDS", default=60)
OTP_MAX_VERIFY_ATTEMPTS = env.int("OTP_MAX_VERIFY_ATTEMPTS", default=5)
OTP_PHONE_RATE_LIMIT = env.int("OTP_PHONE_RATE_LIMIT", default=5)
OTP_IP_RATE_LIMIT = env.int("OTP_IP_RATE_LIMIT", default=20)
OTP_RATE_LIMIT_WINDOW_SECONDS = env.int("OTP_RATE_LIMIT_WINDOW_SECONDS", default=3600)
OTP_HASH_SECRET = env("OTP_HASH_SECRET", default=SECRET_KEY)
LOGIN_MAX_ATTEMPTS = env.int("LOGIN_MAX_ATTEMPTS", default=5)
LOGIN_RATE_LIMIT_WINDOW_SECONDS = env.int("LOGIN_RATE_LIMIT_WINDOW_SECONDS", default=900)

SMS_URL = env("SMS_URL", default="")
SMS_API_KEY = env("SMS_API_KEY", default="")
SMS_TIMEOUT_SECONDS = env.int("SMS_TIMEOUT_SECONDS", default=10)

LANGUAGE_CODE = env("DEFAULT_LANGUAGE", default="ar")
LANGUAGES = [
    ("ar", _("Arabic")),
    ("en", _("English")),
]
TIME_ZONE = env("TIME_ZONE", default="Asia/Damascus")
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGE_BACKEND = env("STORAGE_BACKEND", default="filesystem")
S3_BUCKET_NAME = env("S3_BUCKET_NAME", default="royal-market")
S3_PUBLIC_BASE_URL = env("S3_PUBLIC_BASE_URL", default="")
S3_ACCESS_KEY = env("S3_ACCESS_KEY", default="")
S3_SECRET_KEY = env("S3_SECRET_KEY", default="")
S3_ENDPOINT_URL = env("S3_ENDPOINT_URL", default=None)
S3_REGION = env("S3_REGION", default="us-east-1")

STORAGES = {
    "default": (
        {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": S3_BUCKET_NAME,
                "access_key": S3_ACCESS_KEY or None,
                "secret_key": S3_SECRET_KEY or None,
                "endpoint_url": S3_ENDPOINT_URL,
                "region_name": S3_REGION,
                "default_acl": None,
                "querystring_auth": False,
                "file_overwrite": True,
            },
        }
        if STORAGE_BACKEND == "s3"
        else {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {
                "location": MEDIA_ROOT,
                "base_url": MEDIA_URL,
            },
        }
    ),
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

PRODUCT_IMAGE_MAX_BYTES = env.int("PRODUCT_IMAGE_MAX_BYTES", default=10 * 1024 * 1024)
PRODUCT_IMAGE_MAX_PIXELS = env.int("PRODUCT_IMAGE_MAX_PIXELS", default=40_000_000)
PRODUCT_IMAGE_WEBP_QUALITY = env.int("PRODUCT_IMAGE_WEBP_QUALITY", default=82)
BANNER_IMAGE_MAX_BYTES = env.int("BANNER_IMAGE_MAX_BYTES", default=12 * 1024 * 1024)
BANNER_IMAGE_MAX_PIXELS = env.int("BANNER_IMAGE_MAX_PIXELS", default=50_000_000)
BANNER_IMAGE_WEBP_QUALITY = env.int("BANNER_IMAGE_WEBP_QUALITY", default=84)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPageNumberPagination",
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "PAGE_SIZE": 25,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "RoyalMarket API",
    "DESCRIPTION": "Backend API for RoyalMarket applications.",
    "ENUM_NAME_OVERRIDES": {
        "PreferredLanguageEnum": "apps.accounts.models.User.Language",
        "ProductImageStatusEnum": "apps.catalog.models.ProductImage.Status",
        "ProductCurrencyEnum": "apps.catalog.models.ProductVariant.Currency",
        "StockCountStatusEnum": "apps.inventory.models.StockCountSession.Status",
        "StockCountScopeEnum": "apps.inventory.models.StockCountSession.Scope",
        "PurchaseInvoiceStatusEnum": "apps.procurement.models.PurchaseInvoice.Status",
        "OrderStatusEnum": "apps.orders.models.Order.Status",
        "SalesInvoiceStatusEnum": "apps.orders.models.Invoice.Status",
        "PromotionDiscountTypeEnum": "apps.promotions.models.DiscountType",
        "CouponDiscountTypeEnum": "apps.promotions.models.CouponDiscountType",
        "DiscountScopeEnum": "apps.promotions.models.DiscountScope",
        "OrderDiscountSourceEnum": "apps.promotions.models.OrderDiscount.Source",
        "ReturnConditionEnum": "apps.orders.models.OrderReturnLine.Condition",
    },
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
}

_shared_log_processors: list[Processor] = [
    structlog.contextvars.merge_contextvars,
    structlog.stdlib.add_log_level,
    structlog.stdlib.add_logger_name,
    structlog.processors.TimeStamper(fmt="iso", utc=True),
]

structlog.configure(
    processors=[
        *_shared_log_processors,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "structlog.stdlib.ProcessorFormatter",
            "foreign_pre_chain": _shared_log_processors,
            "processors": [
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.JSONRenderer(),
            ],
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        }
    },
    "root": {
        "handlers": ["console"],
        "level": env("LOG_LEVEL", default="INFO"),
    },
}
