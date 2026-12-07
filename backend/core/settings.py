# ~/backend/backend/core/settings.py
import os
from pathlib import Path
from datetime import timedelta
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv, find_dotenv
import dj_database_url

# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────
def get_env_var(name: str, default: str | None = None, required: bool = False) -> str:
    val = os.getenv(name, default)
    if required and not val:
        raise ImproperlyConfigured(f"Missing required environment variable: {name}")
    return val  # type: ignore


def get_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.lower() in ("1", "true", "t", "yes", "y", "on")


def _derive_redis_db(url: str, db_index: int) -> str:
    """
    If url ends with /0, produce /<db_index>. If url has no explicit db path,
    append /<db_index>. Preserves querystring if present.
    """
    if not url:
        return url

    if "?" in url:
        base, qs = url.split("?", 1)
        qs = "?" + qs
    else:
        base, qs = url, ""

    parsed = urlparse(base)
    path = parsed.path or ""

    if path in ("", "/"):
        new_base = base.rstrip("/") + f"/{db_index}"
        return new_base + qs

    parts = path.split("/")
    last = parts[-1] if parts else ""
    if last.isdigit():
        parts[-1] = str(db_index)
        new_path = "/".join(parts)
        new_base = base[: len(base) - len(path)] + new_path
        return new_base + qs

    new_base = base.rstrip("/") + f"/{db_index}"
    return new_base + qs


# ──────────────────────────────────────────────────────────────────────────────
# Paths & .env
# ──────────────────────────────────────────────────────────────────────────────
# This file lives at: ~/repo/backend/core/settings.py
# So:
#   BASE_DIR = ~/repo/backend
#   REPO_DIR = ~/repo
BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent
FRONTEND_DIR = REPO_DIR / "frontend"
FRONTEND_DIST_DIR = FRONTEND_DIR / "dist"
PWA_BUILD_DIR = FRONTEND_DIST_DIR

explicit_env_candidates = [
    BASE_DIR / ".env",
    REPO_DIR / ".env",
]
for env_path in explicit_env_candidates:
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=True)
        break
else:
    discovered = find_dotenv(filename=".env", usecwd=True)
    if discovered:
        load_dotenv(discovered, override=True)

# .env.local is local-development only. By the time we reach this check, the
# main .env has already been loaded into os.environ, so DEBUG and
# LOAD_LOCAL_ENV are readable.  On PythonAnywhere (DEBUG not set / DEBUG=False),
# this block is skipped entirely — .env.local can never override production.
_load_local_env = os.getenv("DEBUG", "false").lower() in (
    "1", "true", "t", "yes", "y", "on"
) or os.getenv("LOAD_LOCAL_ENV", "false").lower() in (
    "1", "true", "t", "yes", "y", "on"
)
if _load_local_env:
    for env_path in (BASE_DIR / ".env.local", REPO_DIR / ".env.local"):
        if env_path.exists():
            load_dotenv(dotenv_path=env_path, override=True)


# ──────────────────────────────────────────────────────────────────────────────
# Security & Debug
# ──────────────────────────────────────────────────────────────────────────────
SECRET_KEY = get_env_var("SECRET_KEY", required=True)
DEBUG = get_bool("DEBUG", default=False)

ALLOWED_HOSTS = [
    h.strip()
    for h in get_env_var(
        "ALLOWED_HOSTS",
        "localhost,127.0.0.1,myhomebro.com,www.myhomebro.com"
    ).split(",")
    if h.strip()
]

FRONTEND_URL = get_env_var("FRONTEND_URL", "http://localhost:3000").rstrip("/")
# Authoritative origin for all externally delivered application links. Production
# must set this explicitly; web workers and management commands load the same .env.
SITE_URL_CONFIGURED = bool(os.environ.get("SITE_URL", "").strip())
SITE_URL = get_env_var("SITE_URL", "http://127.0.0.1:8000").rstrip("/")
GOOGLE_SITE_VERIFICATION = get_env_var("GOOGLE_SITE_VERIFICATION", "").strip()
# Development override only. Do not enable in production.
CONTRACTOR_WEBSITE_DEVELOPMENT_OVERRIDE = get_bool(
    "CONTRACTOR_WEBSITE_DEVELOPMENT_OVERRIDE",
    default=True,
)

# Google Maps / Places keys are used by both frontend address autocomplete and
# backend contractor discovery geocoding. Keep values out of logs and expose only
# through settings so services do not need to read os.environ directly.
GOOGLE_MAPS_API_KEY = get_env_var("GOOGLE_MAPS_API_KEY", "").strip()
GOOGLE_PLACES_API_KEY = get_env_var("GOOGLE_PLACES_API_KEY", GOOGLE_MAPS_API_KEY).strip()
VITE_GOOGLE_MAPS_API_KEY = get_env_var(
    "VITE_GOOGLE_MAPS_API_KEY",
    GOOGLE_MAPS_API_KEY or GOOGLE_PLACES_API_KEY,
).strip()
AMAZON_AFFILIATE_TAG = get_env_var("AMAZON_AFFILIATE_TAG", "").strip()

CSRF_TRUSTED_ORIGINS = [
    u.strip()
    for u in (
        [SITE_URL, FRONTEND_URL] +
        [
            u.strip()
            for u in get_env_var(
                "CSRF_TRUSTED_ORIGINS",
                "https://myhomebro.com,https://www.myhomebro.com"
            ).split(",")
        ]
    )
    if u.strip().startswith("http")
]

if not DEBUG:
    for u in ("https://myhomebro.com", "https://www.myhomebro.com"):
        if u not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(u)

X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
# Stripe Connect embedded authentication uses a Stripe-owned popup. Stripe
# documents that COOP same-origin breaks this flow; unsafe-none is the browser
# default and leaves the rest of SecurityMiddleware's headers unchanged.
SECURE_CROSS_ORIGIN_OPENER_POLICY = "unsafe-none"


# ──────────────────────────────────────────────────────────────────────────────
# Installed Apps & Middleware
# ──────────────────────────────────────────────────────────────────────────────
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "whitenoise.runserver_nostatic",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_extensions",
    "django_filters",
    "django_celery_beat",
    "django_celery_results",

    "core.apps.CoreConfig",
    "accounts",
    "payments",
    "receipts.apps.ReceiptsConfig",
    "adminpanel",
    "projects.apps.ProjectsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"
WSGI_APPLICATION = "core.wsgi.application"
ASGI_APPLICATION = "core.asgi.application"

AUTH_USER_MODEL = "accounts.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ──────────────────────────────────────────────────────────────────────────────
# Database
# ──────────────────────────────────────────────────────────────────────────────
_sqlite_candidates = [
    REPO_DIR / "db.sqlite3",
    BASE_DIR / "db.sqlite3",
]
_sqlite_file = next((p for p in _sqlite_candidates if p.exists()), _sqlite_candidates[0])
SQLITE_ABS_PATH = str(_sqlite_file.resolve())

DEFAULT_DB_URL = f"sqlite:///{SQLITE_ABS_PATH}"
DEPLOYMENT_ENVIRONMENT = get_env_var(
    "DEPLOYMENT_ENVIRONMENT",
    get_env_var("ENVIRONMENT", "development" if DEBUG else "production"),
).strip().lower()
DATABASE_ENGINE_INTENT = get_env_var("DATABASE_ENGINE", "sqlite").strip().lower()
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_ENGINE_INTENT in {"postgres", "postgresql"} and not DATABASE_URL:
    raise ImproperlyConfigured(
        "DATABASE_URL is required when DATABASE_ENGINE requests PostgreSQL."
    )
if not DATABASE_URL:
    DATABASE_URL = DEFAULT_DB_URL

DB_SSL_REQUIRE = get_bool(
    "DB_SSL_REQUIRE",
    default=DATABASE_URL.startswith(("postgres://", "postgresql://")),
)
DB_CONNECT_TIMEOUT = int(get_env_var("DB_CONNECT_TIMEOUT", "10"))
DB_CONN_MAX_AGE = int(get_env_var("DB_CONN_MAX_AGE", "600"))
DB_HEALTH_CHECKS = get_bool("DB_HEALTHCHECKS", default=True)

DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=DB_CONN_MAX_AGE,
        conn_health_checks=DB_HEALTH_CHECKS,
        ssl_require=DB_SSL_REQUIRE,
    )
}
if DATABASES["default"].get("ENGINE") == "django.db.backends.postgresql":
    DATABASES["default"].setdefault("OPTIONS", {})
    DATABASES["default"]["OPTIONS"].setdefault(
        "connect_timeout",
        max(1, min(DB_CONNECT_TIMEOUT, 60)),
    )

# SQLite production hardening.
# OPTIONS["timeout"] tells Django's sqlite3.connect() to wait up to N seconds
# for a busy lock before raising OperationalError — the primary fix for
# "database is locked" under concurrent web requests on PythonAnywhere.
# Lightweight connection PRAGMAs are applied in core/apps.py via the
# connection_created signal (init_command is MySQL-only). journal_mode is
# reported by startup logging/db_health_check, but is not changed at startup.
if DATABASES["default"].get("ENGINE") == "django.db.backends.sqlite3":
    DATABASES["default"].setdefault("OPTIONS", {})
    DATABASES["default"]["OPTIONS"]["timeout"] = 20


# ──────────────────────────────────────────────────────────────────────────────
# Templates
# ──────────────────────────────────────────────────────────────────────────────
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            REPO_DIR / "templates",
            BASE_DIR / "templates",
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "accounts.backends.EmailBackend",
]


# ──────────────────────────────────────────────────────────────────────────────
# Static & Media
# ──────────────────────────────────────────────────────────────────────────────
STATIC_URL = "/static/"
STATIC_ROOT = REPO_DIR / "staticfiles"

STATICFILES_DIRS = []

if FRONTEND_DIST_DIR.exists():
    STATICFILES_DIRS.append(FRONTEND_DIST_DIR)

_app_static = BASE_DIR / "static"
if _app_static.exists():
    STATICFILES_DIRS.append(_app_static)

STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
}

WHITENOISE_MANIFEST_STRICT = False
WHITENOISE_AUTOREFRESH = DEBUG

MEDIA_URL = "/media/"
MEDIA_ROOT = REPO_DIR / "media"


# ──────────────────────────────────────────────────────────────────────────────
# Stripe (optional; guarded)
# ──────────────────────────────────────────────────────────────────────────────
STRIPE_ENABLED = get_bool("STRIPE_ENABLED", default=False)
STRIPE_SECRET_KEY = get_env_var("STRIPE_SECRET_KEY", required=False)
STRIPE_PUBLIC_KEY = get_env_var("STRIPE_PUBLIC_KEY", required=False)
STRIPE_WEBHOOK_SECRET = get_env_var("STRIPE_WEBHOOK_SECRET", required=False)
WEBSITE_SERVICE_STRIPE_LIVE_ENABLED = get_bool("WEBSITE_SERVICE_STRIPE_LIVE_ENABLED", default=False)
WEBSITE_QUOTE_CART_ENABLED = get_bool("WEBSITE_QUOTE_CART_ENABLED", default=False)
WEBSITE_QUOTE_CART_PRODUCTION_ENABLED = get_bool("WEBSITE_QUOTE_CART_PRODUCTION_ENABLED", default=False)
WEBSITE_REQUEST_STAFF_EMAIL = get_env_var("WEBSITE_REQUEST_STAFF_EMAIL", "").strip()
WEBSITE_REQUEST_OWNER_SMS_ENABLED = get_bool("WEBSITE_REQUEST_OWNER_SMS_ENABLED", default=False)
WEBSITE_REQUEST_OWNER_SMS_PRODUCTION_ENABLED = get_bool("WEBSITE_REQUEST_OWNER_SMS_PRODUCTION_ENABLED", default=False)
WEBSITE_REQUEST_OWNER_SMS_TO = get_env_var("WEBSITE_REQUEST_OWNER_SMS_TO", "").strip()
STRIPE_CONNECT_WEBHOOK_SECRET = get_env_var("STRIPE_CONNECT_WEBHOOK_SECRET", required=False)

if STRIPE_ENABLED and STRIPE_SECRET_KEY:
    import stripe
    stripe.api_key = STRIPE_SECRET_KEY


# ──────────────────────────────────────────────────────────────────────────────
# DRF / JWT
# ──────────────────────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": ("django_filters.rest_framework.DjangoFilterBackend",),
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(get_env_var("ACCESS_TOKEN_LIFETIME", "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(get_env_var("REFRESH_TOKEN_LIFETIME", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "AUTH_HEADER_TYPES": ("Bearer",),
    "UPDATE_LAST_LOGIN": False,
}


# ──────────────────────────────────────────────────────────────────────────────
# CORS
# ──────────────────────────────────────────────────────────────────────────────
_default_cors = (
    f"{FRONTEND_URL},"
    "http://127.0.0.1:3000,http://localhost:3000,"
    "http://127.0.0.1:5173,http://localhost:5173"
)

CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in get_env_var("CORS_ALLOWED_ORIGINS", _default_cors).split(",")
    if o.strip()
]

if not DEBUG:
    for u in ("https://myhomebro.com", "https://www.myhomebro.com"):
        if u not in CORS_ALLOWED_ORIGINS:
            CORS_ALLOWED_ORIGINS.append(u)

CORS_ALLOW_CREDENTIALS = True

from corsheaders.defaults import default_headers as _cors_default_headers  # type: ignore
CORS_ALLOW_HEADERS = list(_cors_default_headers) + ["authorization", "content-disposition"]
CORS_EXPOSE_HEADERS = ["Content-Disposition"]


# ──────────────────────────────────────────────────────────────────────────────
# Upload limits
# ──────────────────────────────────────────────────────────────────────────────
DATA_UPLOAD_MAX_MEMORY_SIZE = int(get_env_var("DATA_UPLOAD_MAX_MEMORY_SIZE", str(50 * 1024 * 1024)))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(get_env_var("FILE_UPLOAD_MAX_MEMORY_SIZE", str(10 * 1024 * 1024)))


# ──────────────────────────────────────────────────────────────────────────────
# Celery
# ──────────────────────────────────────────────────────────────────────────────
REDIS_URL = get_env_var("REDIS_URL", "").strip()
CACHE_URL = get_env_var("CACHE_URL", "").strip()
CACHE_TABLE_NAME = get_env_var("CACHE_TABLE_NAME", "myhomebro_cache").strip() or "myhomebro_cache"

if CACHE_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": CACHE_URL,
            "KEY_PREFIX": "myhomebro-cache",
        }
    }
elif DEPLOYMENT_ENVIRONMENT in {"production", "staging"}:
    # PythonAnywhere does not provide Redis on every plan. A database cache is
    # still shared by all web workers, so public-link throttles and idempotency
    # guards remain authoritative instead of becoming process-local.
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": CACHE_TABLE_NAME,
            "KEY_PREFIX": "myhomebro-cache",
            "TIMEOUT": 300,
            "OPTIONS": {"MAX_ENTRIES": 10000, "CULL_FREQUENCY": 3},
        }
    }

CELERY_BROKER_URL = (
    get_env_var("CELERY_BROKER_URL", "").strip()
    or REDIS_URL
).strip()

_explicit_result = get_env_var("CELERY_RESULT_BACKEND", "").strip()
if _explicit_result:
    CELERY_RESULT_BACKEND = _explicit_result
elif CELERY_BROKER_URL.startswith(("redis://", "rediss://")):
    CELERY_RESULT_BACKEND = _derive_redis_db(CELERY_BROKER_URL, 1)
else:
    CELERY_RESULT_BACKEND = None

CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = get_env_var("CELERY_TIMEZONE", "America/Chicago")
CELERY_TASK_ALWAYS_EAGER = get_bool("CELERY_TASK_ALWAYS_EAGER", default=False)
CELERY_TASK_EAGER_PROPAGATES = get_bool("CELERY_TASK_EAGER_PROPAGATES", default=True)
CELERY_TASK_DEFAULT_QUEUE = get_env_var("CELERY_DEFAULT_QUEUE", "default").strip() or "default"
PDF_QUEUE_NAME = get_env_var("PDF_QUEUE_NAME", "pdf").strip() or "pdf"
PDF_ASYNC_ENABLED = get_bool("PDF_ASYNC_ENABLED", default=False)
PDF_SYNC_FALLBACK_ENABLED = get_bool("PDF_SYNC_FALLBACK_ENABLED", default=False)
CELERY_NOTIFICATIONS_ENABLED = get_bool("CELERY_NOTIFICATIONS_ENABLED", default=False)
ADMIN_SIGNUP_SMS_ENABLED = get_bool("ADMIN_SIGNUP_SMS_ENABLED", default=False)
# Owner-only destination; never accept a notification recipient from signup input.
ADMIN_SIGNUP_SMS_TO = get_env_var("ADMIN_SIGNUP_SMS_TO", "").strip()
CELERY_SCHEDULED_JOBS_ENABLED = get_bool("CELERY_SCHEDULED_JOBS_ENABLED", default=False)
CONTINGENCY_AUTO_REFUND_GRACE_DAYS = int(get_env_var("CONTINGENCY_AUTO_REFUND_GRACE_DAYS", "5"))
MARKETPLACE_FIRST_REMINDER_DAYS = int(get_env_var("MARKETPLACE_FIRST_REMINDER_DAYS", "2"))
MARKETPLACE_FINAL_REMINDER_DAYS = int(get_env_var("MARKETPLACE_FINAL_REMINDER_DAYS", "5"))
MARKETPLACE_AUTO_ARCHIVE_DAYS = int(get_env_var("MARKETPLACE_AUTO_ARCHIVE_DAYS", "14"))
MARKETPLACE_ARCHIVE_RETENTION_DAYS = int(get_env_var("MARKETPLACE_ARCHIVE_RETENTION_DAYS", "90"))
CELERY_BROKER_CONNECTION_TIMEOUT = int(get_env_var("CELERY_BROKER_CONNECTION_TIMEOUT", "5"))
CELERY_RESULT_BACKEND_TRANSPORT_OPTIONS = {
    "socket_connect_timeout": CELERY_BROKER_CONNECTION_TIMEOUT,
    "socket_timeout": CELERY_BROKER_CONNECTION_TIMEOUT,
}
CELERY_BROKER_TRANSPORT_OPTIONS = {
    "socket_connect_timeout": CELERY_BROKER_CONNECTION_TIMEOUT,
    "socket_timeout": CELERY_BROKER_CONNECTION_TIMEOUT,
    "visibility_timeout": int(get_env_var("CELERY_VISIBILITY_TIMEOUT", "900")),
}
CELERY_TASK_SOFT_TIME_LIMIT = int(get_env_var("CELERY_TASK_SOFT_TIME_LIMIT", "120"))
CELERY_TASK_TIME_LIMIT = int(get_env_var("CELERY_TASK_TIME_LIMIT", "150"))
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_ROUTES = {
    "generate_full_agreement_pdf": {"queue": PDF_QUEUE_NAME},
    "projects.tasks.pdf_readiness_probe": {"queue": PDF_QUEUE_NAME},
}

CELERY_BEAT_SCHEDULE = {}
if CELERY_SCHEDULED_JOBS_ENABLED:
    from celery.schedules import crontab
    CELERY_BEAT_SCHEDULE = {
        "auto-release-undisputed-invoices-daily": {
            "task": "auto_release_undisputed_invoices",
            "schedule": crontab(hour=0, minute=0),
        },
        "auto-refund-unused-contingency-daily": {
            "task": "auto_refund_unused_contingency",
            "schedule": crontab(hour=1, minute=0),
        },
    }


# ──────────────────────────────────────────────────────────────────────────────
# Twilio (optional)
# ──────────────────────────────────────────────────────────────────────────────
TWILIO_ACCOUNT_SID = get_env_var("TWILIO_ACCOUNT_SID", required=False)
TWILIO_AUTH_TOKEN = get_env_var("TWILIO_AUTH_TOKEN", required=False)
TWILIO_MESSAGING_SERVICE_SID = get_env_var("TWILIO_MESSAGING_SERVICE_SID", required=False)
TWILIO_PHONE_NUMBER = get_env_var(
    "TWILIO_PHONE_NUMBER",
    get_env_var("TWILIO_FROM_NUMBER", required=False),
)
TWILIO_FROM_NUMBER = get_env_var(
    "TWILIO_FROM_NUMBER",
    get_env_var("TWILIO_PHONE_NUMBER", required=False),
)
# Invitation SMS is ready by default only in production when the full Twilio
# credential set is present. Operators can still explicitly disable it with
# TWILIO_INVITES_ENABLED=false, while development remains safely off.
TWILIO_INVITES_ENABLED = get_bool(
    "TWILIO_INVITES_ENABLED",
    default=bool(
        DEPLOYMENT_ENVIRONMENT == "production"
        and TWILIO_ACCOUNT_SID
        and TWILIO_AUTH_TOKEN
        and (TWILIO_MESSAGING_SERVICE_SID or TWILIO_PHONE_NUMBER or TWILIO_FROM_NUMBER)
    ),
)
MARKETPLACE_JOIN_INVITE_SMS_ENABLED = get_bool("MARKETPLACE_JOIN_INVITE_SMS_ENABLED", default=False)
MARKETPLACE_JOIN_INVITE_EXPIRY_DAYS = int(get_env_var("MARKETPLACE_JOIN_INVITE_EXPIRY_DAYS", "30"))


# ──────────────────────────────────────────────────────────────────────────────
# Email / Postmark
# ──────────────────────────────────────────────────────────────────────────────
if DEBUG:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    POSTMARK_SERVER_TOKEN = get_env_var("POSTMARK_SERVER_TOKEN", "")
else:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = "smtp.postmarkapp.com"
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True

    POSTMARK_SERVER_TOKEN = get_env_var("POSTMARK_SERVER_TOKEN", required=True)
    EMAIL_HOST_USER = POSTMARK_SERVER_TOKEN
    EMAIL_HOST_PASSWORD = POSTMARK_SERVER_TOKEN

DEFAULT_FROM_EMAIL = get_env_var(
    "DEFAULT_FROM_EMAIL",
    "MyHomeBro <no-reply@myhomebro.com>"
)

SERVER_EMAIL = get_env_var(
    "SERVER_EMAIL",
    "no-reply@myhomebro.com"
)

SUPPORT_EMAIL = get_env_var(
    "SUPPORT_EMAIL",
    "support@myhomebro.com"
)

INFO_EMAIL = get_env_var(
    "INFO_EMAIL",
    "info@myhomebro.com"
)
SUPPORT_INBOUND_SYNC_ENABLED = get_bool("SUPPORT_INBOUND_SYNC_ENABLED", default=False)
SUPPORT_GMAIL_SYNC_LOOKBACK_DAYS = int(get_env_var("SUPPORT_GMAIL_SYNC_LOOKBACK_DAYS", "14"))
SUPPORT_GMAIL_IMAP_HOST = get_env_var("SUPPORT_GMAIL_IMAP_HOST", "imap.gmail.com")
SUPPORT_GMAIL_IMAP_PORT = int(get_env_var("SUPPORT_GMAIL_IMAP_PORT", "993"))
SUPPORT_GMAIL_FOLDER = get_env_var("SUPPORT_GMAIL_FOLDER", "INBOX")
SUPPORT_GMAIL_USERNAME = get_env_var("SUPPORT_GMAIL_USERNAME", "")
SUPPORT_GMAIL_PASSWORD = get_env_var("SUPPORT_GMAIL_PASSWORD", "")
SUPPORT_GMAIL_USE_SSL = get_bool("SUPPORT_GMAIL_USE_SSL", default=True)
PUBLIC_LOGO_URL = get_env_var("PUBLIC_LOGO_URL", "") or None

POSTMARK_MESSAGE_STREAM = get_env_var("POSTMARK_MESSAGE_STREAM", "outbound")

POSTMARK_AGREEMENT_INVITE_TEMPLATE = get_env_var(
    "POSTMARK_AGREEMENT_INVITE_TEMPLATE",
    "agreement-invite",
)

POSTMARK_ESCROW_FUNDING_TEMPLATE = get_env_var(
    "POSTMARK_ESCROW_FUNDING_TEMPLATE",
    "escrow-funding",
)

POSTMARK_SIGNED_AGREEMENT_TEMPLATE = get_env_var(
    "POSTMARK_SIGNED_AGREEMENT_TEMPLATE",
    "signed-agreement",
)


# ──────────────────────────────────────────────────────────────────────────────
# Production Security
# ──────────────────────────────────────────────────────────────────────────────
SECURE_SSL_REDIRECT = get_bool("SECURE_SSL_REDIRECT", default=not DEBUG)
SESSION_COOKIE_SECURE = get_bool("SESSION_COOKIE_SECURE", default=not DEBUG)
CSRF_COOKIE_SECURE = get_bool("CSRF_COOKIE_SECURE", default=not DEBUG)
SESSION_COOKIE_SAMESITE = get_env_var("SESSION_COOKIE_SAMESITE", "Lax")
CSRF_COOKIE_SAMESITE = get_env_var("CSRF_COOKIE_SAMESITE", "Lax")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Begin with a deliberately short production HSTS window. This protects repeat
# visits from HTTPS downgrade attacks while keeping the first rollout quickly
# reversible. Increase only after HTTPS is verified for every intended host.
SECURE_HSTS_SECONDS = int(get_env_var("SECURE_HSTS_SECONDS", "0" if DEBUG else "300"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = get_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False)
SECURE_HSTS_PRELOAD = get_bool("SECURE_HSTS_PRELOAD", default=False)

ACCOUNTS_REQUIRE_EMAIL_VERIFICATION = get_bool("ACCOUNTS_REQUIRE_EMAIL_VERIFICATION", default=False)

# Capture foundation is deployed dark and enabled deliberately after migration
# and preflight. The Inbox has its own release switch.
CAPTURE_FOUNDATION_ENABLED = get_bool("CAPTURE_FOUNDATION_ENABLED", default=False)
CAPTURE_REVIEW_ENABLED = get_bool("CAPTURE_REVIEW_ENABLED", default=False)
CAPTURE_APPLICATION_ENABLED = get_bool("CAPTURE_APPLICATION_ENABLED", default=False)
CAPTURE_INBOX_ENABLED = get_bool("CAPTURE_INBOX_ENABLED", default=False)
CAPTURE_MAX_PHOTO_SIZE_MB = int(get_env_var("CAPTURE_MAX_PHOTO_SIZE_MB", "10") or 10)
CAPTURE_MAX_DOCUMENT_SIZE_MB = int(get_env_var("CAPTURE_MAX_DOCUMENT_SIZE_MB", "15") or 15)
CAPTURE_PROJECT_MAX_FILES = int(get_env_var("CAPTURE_PROJECT_MAX_FILES", "10") or 10)
CAPTURE_EQUIPMENT_ENABLED = get_env_var("CAPTURE_EQUIPMENT_ENABLED", "false").lower() == "true"
CAPTURE_WARRANTY_ENABLED = get_env_var("CAPTURE_WARRANTY_ENABLED", "false").lower() == "true"
CAPTURE_MEASUREMENT_ENABLED = get_env_var("CAPTURE_MEASUREMENT_ENABLED", "false").lower() == "true"
CAPTURE_FIELD_FINDINGS_ENABLED = get_bool("CAPTURE_FIELD_FINDINGS_ENABLED", default=False)
CAPTURE_CHANGE_REQUEST_ENABLED = get_bool("CAPTURE_CHANGE_REQUEST_ENABLED", default=False)
CAPTURE_PROFILE_REGISTRY_ENABLED = get_bool("CAPTURE_PROFILE_REGISTRY_ENABLED", default=False)
CAPTURE_CONVERSATIONAL_ENABLED = get_bool("CAPTURE_CONVERSATIONAL_ENABLED", default=False)
CAPTURE_CONVERSATIONAL_PROVIDER_ENABLED = get_bool(
    "CAPTURE_CONVERSATIONAL_PROVIDER_ENABLED", default=False
)
TAKEOFF_ENABLED = get_env_var("TAKEOFF_ENABLED", "false").lower() == "true"
MEASUREMENT_PDF_ENABLED = get_bool("MEASUREMENT_PDF_ENABLED", default=False)
MEASUREMENT_PDF_MAX_BYTES = int(get_env_var("MEASUREMENT_PDF_MAX_BYTES", str(25 * 1024 * 1024)))
MEASUREMENT_PDF_MAX_PAGES = int(get_env_var("MEASUREMENT_PDF_MAX_PAGES", "200"))
MEASUREMENT_PDF_MAX_ANNOTATIONS_PER_PAGE = int(get_env_var("MEASUREMENT_PDF_MAX_ANNOTATIONS_PER_PAGE", "500"))
MEASUREMENT_PDF_MAX_POLYGON_VERTICES = int(get_env_var("MEASUREMENT_PDF_MAX_POLYGON_VERTICES", "200"))
MEASUREMENT_PDF_MAX_CALIBRATIONS_PER_PAGE = int(get_env_var("MEASUREMENT_PDF_MAX_CALIBRATIONS_PER_PAGE", "20"))
MEASUREMENT_PHOTO_ASSISTED_ENABLED = get_bool("MEASUREMENT_PHOTO_ASSISTED_ENABLED", default=False)
MEASUREMENT_PHOTO_MAX_BYTES = int(get_env_var("MEASUREMENT_PHOTO_MAX_BYTES", str(20 * 1024 * 1024)))
MEASUREMENT_PHOTO_MAX_WIDTH = int(get_env_var("MEASUREMENT_PHOTO_MAX_WIDTH", "12000"))
MEASUREMENT_PHOTO_MAX_HEIGHT = int(get_env_var("MEASUREMENT_PHOTO_MAX_HEIGHT", "12000"))
MEASUREMENT_PHOTO_MAX_PIXELS = int(get_env_var("MEASUREMENT_PHOTO_MAX_PIXELS", "60000000"))
MEASUREMENT_PHOTO_MIN_REFERENCE_PIXELS = int(get_env_var("MEASUREMENT_PHOTO_MIN_REFERENCE_PIXELS", "40"))
MEASUREMENT_PHOTO_MAX_ANNOTATIONS = int(get_env_var("MEASUREMENT_PHOTO_MAX_ANNOTATIONS", "500"))
MEASUREMENT_PHOTO_MAX_CALIBRATIONS = int(get_env_var("MEASUREMENT_PHOTO_MAX_CALIBRATIONS", "20"))
MEASUREMENT_PHOTO_REPEAT_VARIANCE_THRESHOLD = get_env_var("MEASUREMENT_PHOTO_REPEAT_VARIANCE_THRESHOLD", "0.05")
TAKEOFF_ESTIMATE_HANDOFF_ENABLED = get_env_var("TAKEOFF_ESTIMATE_HANDOFF_ENABLED", "false").lower() == "true"
TAKEOFF_PRICE_STALE_DAYS = int(get_env_var("TAKEOFF_PRICE_STALE_DAYS", "90"))
CAPTURE_QR_ENABLED = get_bool("CAPTURE_QR_ENABLED", default=False)
CAPTURE_QR_PUBLIC_ENABLED = get_bool("CAPTURE_QR_PUBLIC_ENABLED", default=False)
PWA_ENABLED = get_bool("PWA_ENABLED", default=False)
ESTIMATE_APPOINTMENT_AUTH_MAX_AGE = int(get_env_var("ESTIMATE_APPOINTMENT_AUTH_MAX_AGE", "172800") or 172800)
ESTIMATE_APPOINTMENT_HOLD_HOURS = int(get_env_var("ESTIMATE_APPOINTMENT_HOLD_HOURS", "24") or 24)
ESTIMATE_APPOINTMENT_SLOT_MINUTES = int(get_env_var("ESTIMATE_APPOINTMENT_SLOT_MINUTES", "15") or 15)
ESTIMATE_APPOINTMENT_MIN_LEAD_MINUTES = int(get_env_var("ESTIMATE_APPOINTMENT_MIN_LEAD_MINUTES", "0") or 0)
ESTIMATE_APPOINTMENT_CONFIRMATION_MAX_AGE = int(get_env_var("ESTIMATE_APPOINTMENT_CONFIRMATION_MAX_AGE", "604800") or 604800)
ESTIMATE_APPOINTMENT_CONFIRMATION_RESEND_COOLDOWN_MINUTES = int(get_env_var("ESTIMATE_APPOINTMENT_CONFIRMATION_RESEND_COOLDOWN_MINUTES", "5") or 5)
ESTIMATE_APPOINTMENT_REMINDER_OFFSETS_MINUTES = [
    int(value.strip()) for value in get_env_var("ESTIMATE_APPOINTMENT_REMINDER_OFFSETS_MINUTES", "1440,120").split(",") if value.strip()
]
CAPTURE_QR_MAX_PHOTOS = int(get_env_var("CAPTURE_QR_MAX_PHOTOS", "3") or 3)
CAPTURE_QR_MAX_PHOTO_SIZE_MB = int(get_env_var("CAPTURE_QR_MAX_PHOTO_SIZE_MB", "8") or 8)
CAPTURE_QR_MIN_COMPLETION_SECONDS = int(get_env_var("CAPTURE_QR_MIN_COMPLETION_SECONDS", "2") or 2)

# Dispute qualification policy. These are operational controls rather than
# embedded workflow constants so production can adjust them without a deploy.
DISPUTE_QUALIFICATION_BUSINESS_DAYS = int(get_env_var("DISPUTE_QUALIFICATION_BUSINESS_DAYS", "4") or 4)
DISPUTE_CONTRACTOR_RESPONSE_BUSINESS_DAYS = int(get_env_var("DISPUTE_CONTRACTOR_RESPONSE_BUSINESS_DAYS", "4") or 4)
DISPUTE_RESPONSE_GRACE_BUSINESS_DAYS = int(get_env_var("DISPUTE_RESPONSE_GRACE_BUSINESS_DAYS", "1") or 1)
INVOICE_AUTO_RELEASE_HOURS = int(get_env_var("INVOICE_AUTO_RELEASE_HOURS", "72") or 72)
# Keep actual Stripe movement off until production credentials and operating
# procedures have been explicitly validated. The workflow through staff
# confirmation remains available while this is false.
DISPUTE_ESCROW_ALLOCATION_EXECUTION_ENABLED = get_bool("DISPUTE_ESCROW_ALLOCATION_EXECUTION_ENABLED", default=False)

REST_FRAMEWORK.setdefault("DEFAULT_THROTTLE_RATES", {}).update({
    "account_registration": get_env_var("ACCOUNT_REGISTRATION_RATE", "20/hour"),
    "verification_email": get_env_var("ACCOUNT_VERIFICATION_EMAIL_RATE", "10/hour"),
    "verification_email_address": get_env_var("ACCOUNT_VERIFICATION_EMAIL_ADDRESS_RATE", "5/hour"),
    "verification_sms": get_env_var("ACCOUNT_VERIFICATION_SMS_RATE", "10/hour"),
    "capture_qr_public": get_env_var("CAPTURE_QR_PUBLIC_RATE", "30/hour"),
    "capture_qr_token": get_env_var("CAPTURE_QR_TOKEN_RATE", "15/hour"),
    "capture_conversational": get_env_var("CAPTURE_CONVERSATIONAL_RATE", "60/hour"),
    "proposal_review_short_link": get_env_var("PROPOSAL_REVIEW_SHORT_LINK_RATE", "60/hour"),
    "appointment_short_link": get_env_var("APPOINTMENT_SHORT_LINK_RATE", "60/hour"),
    "public_referral_link": get_env_var("PUBLIC_REFERRAL_LINK_RATE", "120/hour"),
    "public_campaign_link": get_env_var("PUBLIC_CAMPAIGN_LINK_RATE", "120/hour"),
    "public_attribution_event": get_env_var("PUBLIC_ATTRIBUTION_EVENT_RATE", "240/hour"),
    "public_estimate_appointment": get_env_var("PUBLIC_ESTIMATE_APPOINTMENT_RATE", "20/hour"),
    "public_estimate_appointment_confirmation": get_env_var("PUBLIC_ESTIMATE_APPOINTMENT_CONFIRMATION_RATE", "30/hour"),
})

ACCOUNT_VERIFICATION_TOKEN_MAX_AGE = int(get_env_var("ACCOUNT_VERIFICATION_TOKEN_MAX_AGE", "86400"))
ACCOUNT_EMAIL_RESEND_COOLDOWN_SECONDS = int(get_env_var("ACCOUNT_EMAIL_RESEND_COOLDOWN_SECONDS", "60"))
ACCOUNT_OTP_TTL_SECONDS = int(get_env_var("ACCOUNT_OTP_TTL_SECONDS", "600"))
ACCOUNT_OTP_RESEND_COOLDOWN_SECONDS = int(get_env_var("ACCOUNT_OTP_RESEND_COOLDOWN_SECONDS", "60"))
ACCOUNT_OTP_MAX_SENDS_PER_HOUR = int(get_env_var("ACCOUNT_OTP_MAX_SENDS_PER_HOUR", "5"))
ACCOUNT_OTP_MAX_SENDS_PER_PHONE_HOUR = int(get_env_var("ACCOUNT_OTP_MAX_SENDS_PER_PHONE_HOUR", "5"))
ACCOUNT_OTP_MAX_SENDS_PER_IP_HOUR = int(get_env_var("ACCOUNT_OTP_MAX_SENDS_PER_IP_HOUR", "10"))
ACCOUNT_OTP_MAX_SENDS_PER_SESSION_HOUR = int(get_env_var("ACCOUNT_OTP_MAX_SENDS_PER_SESSION_HOUR", "5"))
ACCOUNT_OTP_MAX_ATTEMPTS = int(get_env_var("ACCOUNT_OTP_MAX_ATTEMPTS", "5"))
ACCOUNT_VERIFICATION_SMS_BACKEND = get_env_var("ACCOUNT_VERIFICATION_SMS_BACKEND", "disabled").strip().lower()
ACCOUNT_DISPOSABLE_EMAIL_DOMAINS = tuple(
    domain.strip().lower()
    for domain in get_env_var("ACCOUNT_DISPOSABLE_EMAIL_DOMAINS", "").split(",")
    if domain.strip()
)
TURNSTILE_SITE_KEY = get_env_var("TURNSTILE_SITE_KEY", required=False)
TURNSTILE_SECRET_KEY = get_env_var("TURNSTILE_SECRET_KEY", required=False)
TURNSTILE_REQUIRED = get_bool("TURNSTILE_REQUIRED", default=not DEBUG)
TURNSTILE_TEST_BYPASS = get_bool("TURNSTILE_TEST_BYPASS", default=False)


# ──────────────────────────────────────────────────────────────────────────────
# Logging
# ──────────────────────────────────────────────────────────────────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": True},
        "accounts": {"handlers": ["console"], "level": "INFO", "propagate": True},
        "projects": {"handlers": ["console"], "level": "INFO", "propagate": True},
        "payments": {"handlers": ["console"], "level": "INFO", "propagate": True},
    },
}


# ============================================================================
# AI FEATURE FLAGS (MyHomeBro)
# ============================================================================
AI_ENABLED = get_bool("AI_ENABLED", default=True)
AI_DISPUTE_RECOMMENDATIONS_ENABLED = get_bool("AI_DISPUTE_RECOMMENDATIONS_ENABLED", default=True)
AI_DISPUTES_ENABLED = get_bool("AI_DISPUTES_ENABLED", default=True)
AI_INSIGHTS_ENABLED = get_bool("AI_INSIGHTS_ENABLED", default=True)
AI_SCOPE_ASSIST_ENABLED = get_bool("AI_SCOPE_ASSIST_ENABLED", default=True)
CONTRACTOR_WEBSITE_AI_ASSIST_ENABLED = get_bool("CONTRACTOR_WEBSITE_AI_ASSIST_ENABLED", default=True)
OPENAI_WEBSITE_BUILDER_MODEL = get_env_var("OPENAI_WEBSITE_BUILDER_MODEL", "gpt-4.1-mini")

OPENAI_DISPUTE_SUMMARY_MODEL = get_env_var("OPENAI_DISPUTE_SUMMARY_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = get_env_var("OPENAI_API_KEY", required=False)
AI_OPENAI_API_KEY = get_env_var("AI_OPENAI_API_KEY", default=OPENAI_API_KEY, required=False)
HOME_SYSTEM_EXTRACTION_PROVIDER = get_env_var("HOME_SYSTEM_EXTRACTION_PROVIDER", "stub").strip().lower()
HOME_SYSTEM_EXTRACTION_MODEL = get_env_var(
    "HOME_SYSTEM_EXTRACTION_MODEL",
    get_env_var("AI_OPENAI_MODEL_HOME_SYSTEM_EXTRACTION", get_env_var("AI_OPENAI_MODEL", "gpt-4.1-mini")),
)
SMART_CAPTURE_PROVIDER = get_env_var("SMART_CAPTURE_PROVIDER", "deterministic").strip().lower()
OPENAI_SMART_CAPTURE_MODEL = get_env_var("OPENAI_SMART_CAPTURE_MODEL", "gpt-4.1-mini")
SMART_CAPTURE_TIMEOUT_SECONDS = int(get_env_var("SMART_CAPTURE_TIMEOUT_SECONDS", "30") or 30)
SMART_CAPTURE_MAX_IMAGE_SIZE_MB = int(get_env_var("SMART_CAPTURE_MAX_IMAGE_SIZE_MB", "10") or 10)
SMART_CAPTURE_LOG_USAGE = get_bool("SMART_CAPTURE_LOG_USAGE", default=True)
SMART_CAPTURE_OPENAI_ENABLED = get_bool("SMART_CAPTURE_OPENAI_ENABLED", default=True)
SMART_CAPTURE_MONTHLY_FREE_LIMIT = int(get_env_var("SMART_CAPTURE_MONTHLY_FREE_LIMIT", "5") or 5)
SMART_CAPTURE_DAILY_PLATFORM_LIMIT = int(get_env_var("SMART_CAPTURE_DAILY_PLATFORM_LIMIT", "100") or 100)
SMART_CAPTURE_RECEIPT_PRICE = get_env_var("SMART_CAPTURE_RECEIPT_PRICE", "0.05")
SMART_CAPTURE_EQUIPMENT_PRICE = get_env_var("SMART_CAPTURE_EQUIPMENT_PRICE", "0.05")
SMART_CAPTURE_PRODUCT_LABEL_PRICE = get_env_var("SMART_CAPTURE_PRODUCT_LABEL_PRICE", "0.05")
