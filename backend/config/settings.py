"""Django settings for the Arabic Learning Academy API.

All secrets and environment-specific values come from environment variables
(see backend/.env.example). Nothing secret is committed to the repository.
"""
from datetime import timedelta
from pathlib import Path
import os
import sys

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")        # repository-root .env (shared template)
load_dotenv(BASE_DIR / ".env", override=True)  # optional backend-only overrides


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [v.strip() for v in os.getenv(name, default).split(",") if v.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-insecure-key-change-me"
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DEBUG is off.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    "core",
    "accounts",
    "courses",
    "textbooks",
    "vocabulary",
    "saudi_arabic",
    "culture",
    "audio",
    "youtube",
    "examinations",
    "subscriptions",
    "notifications",
    "progress",
    "ai_teacher",
    "arabic_tts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.http.ConditionalGetMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=int(os.getenv("DB_CONN_MAX_AGE", "60")),
    )
}
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    # SQLite (development / tiny installs): concurrent writers wait instead of failing with "database is
    # locked" (seen in the load test). Production uses PostgreSQL.
    DATABASES["default"].setdefault("OPTIONS", {}).update({
        "timeout": 20, "transaction_mode": "IMMEDIATE",
        "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
    })

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "accounts.permissions_backend.RolePermissionBackend",  # admin permissions follow the user's roles
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.getenv("DJANGO_TIME_ZONE", "Asia/Riyadh")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.getenv("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))
# Media storage. "local" (default): files under MEDIA_ROOT, audio served by Nginx at /media/audio/.
# "s3": any S3-compatible object store (AWS S3, Cloudflare R2, DigitalOcean Spaces, MinIO) via django-storages.
#   default = private files (learners' book pages, profile photos): signed, expiring URLs, served via the API
#   audio   = public pronunciation audio, optionally behind a CDN domain (S3_AUDIO_DOMAIN)
MEDIA_STORAGE = os.getenv("MEDIA_STORAGE", "local")
if MEDIA_STORAGE == "s3":
    _s3 = {
        "bucket_name": os.environ["S3_BUCKET"],
        "endpoint_url": os.getenv("S3_ENDPOINT_URL") or None,
        "region_name": os.getenv("S3_REGION") or None,
        "access_key": os.getenv("S3_ACCESS_KEY_ID"),
        "secret_key": os.getenv("S3_SECRET_ACCESS_KEY"),
        "file_overwrite": False,
    }
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage",
                    "OPTIONS": {**_s3, "location": "private", "default_acl": "private", "querystring_auth": True,
                                "querystring_expire": 600}},
        "audio": {"BACKEND": "storages.backends.s3.S3Storage",
                  "OPTIONS": {**_s3, "location": "public", "querystring_auth": False,
                              "custom_domain": os.getenv("S3_AUDIO_DOMAIN") or None,
                              "object_parameters": {"CacheControl": "public, max-age=604800"}}},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "audio": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- REST / JWT
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("THROTTLE_ANON", "30/minute"),
        "user": os.getenv("THROTTLE_USER", "600/minute"),
        "auth": os.getenv("THROTTLE_AUTH", "10/minute"),
        "guest": os.getenv("THROTTLE_GUEST", "20/hour"),
        "ai": os.getenv("THROTTLE_AI", "20/minute"),
        "youtube": os.getenv("THROTTLE_YOUTUBE", "30/minute"),
        "otp": os.getenv("THROTTLE_OTP", "5/minute"),
        "export": os.getenv("THROTTLE_EXPORT", "5/hour"),
        "public": os.getenv("THROTTLE_PUBLIC", "300/minute"),
        "stt": os.getenv("THROTTLE_STT", "20/minute"),
        "tts": os.getenv("THROTTLE_TTS", "60/hour"),
    },
    "EXCEPTION_HANDLER": "core.exceptions.api_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Behind Nginx -> Next.js, REMOTE_ADDR is 127.0.0.1. Nginx appends the real client IP to
    # X-Forwarded-For; NUM_PROXIES=1 makes throttling use it. Keep 0 when Django is reached directly.
    "NUM_PROXIES": int(os.getenv("DRF_NUM_PROXIES", "0")),
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("JWT_ACCESS_MINUTES", "30"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
CORS_ALLOW_CREDENTIALS = False

# ---------------------------------------------------------------- Cache
# Redis in production: throttling and caches must be shared by every gunicorn worker. Without REDIS_URL
# each process keeps its own in-memory cache (fine for development and tests only).
REDIS_URL = os.getenv("REDIS_URL", "")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL,
                          "KEY_PREFIX": "ala", "TIMEOUT": 300}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
if not DEBUG and not REDIS_URL:
    import logging as _logging
    _logging.getLogger(__name__).warning("REDIS_URL is not set: rate limits are per worker process.")

# ---------------------------------------------------------------- OpenAPI
SPECTACULAR_SETTINGS = {
    "TITLE": "Arabic Learning Academy API",
    "DESCRIPTION": (
        "Versioned REST API shared by the website and the Android app. Errors always look like "
        '{"error": {"code", "message", "message_bn", "fields"}}. Send Accept-Language (bn/en/ar) or ?lang= '
        "for localized titles and explanations; Bengali is the fallback."
    ),
    "VERSION": "1.0.0",
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "SERVE_INCLUDE_SCHEMA": False,
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "core.schema.responses_always_have_all_fields",
    ],
    # Schema and Swagger UI are public in development, staff-only in production.
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"] if DEBUG else ["rest_framework.permissions.IsAdminUser"],
    "ENUM_NAME_OVERRIDES": {
        "LevelEnum": "core.models.Level",
        "TTSDialectEnum": "arabic_tts.models.Dialect",
        "TTSAudioStatusEnum": "arabic_tts.models.TTSAudio.Status",
        "RegisterEnum": "core.models.Register",
        "PublishStatusEnum": "core.models.PublishStatus",
        "ExerciseKindEnum": "examinations.models.Exercise.Kind",
        "QuestionKindEnum": "examinations.models.Question.Kind",
        "ExamKindEnum": "examinations.models.Exam.Kind",
        "CulturalTopicKindEnum": "culture.models.CulturalTopic.Kind",
        "VocabularyGenderEnum": "vocabulary.models.Vocabulary.Gender",
        "LessonProgressStatusEnum": "progress.models.LearningProgress.Status",
        "CulturalTopicCategoryEnum": "culture.models.CulturalTopic.Category",
        "VideoCategoryEnum": "youtube.models.VideoResource.Category",
        "ContentLanguageEnum": "core.translation.CONTENT_LANGUAGES",
        "LessonBlockKindEnum": "courses.models.LessonBlock.Kind",
    },
}

# ---------------------------------------------------------------- AI / external services
AI_PROVIDER = os.getenv("AI_PROVIDER", "anthropic" if os.getenv("ANTHROPIC_API_KEY") else "mock")
if AI_PROVIDER == "anthropic" and not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")):
    import logging
    logging.getLogger(__name__).warning("AI_PROVIDER=anthropic but no ANTHROPIC_API_KEY; using the mock teacher.")
    AI_PROVIDER = "mock"  # /api/ai/status/ reports is_live=false and the UI shows a warning
AI_MODEL = os.getenv("AI_MODEL", "claude-opus-5-5")
AI_EFFORT = os.getenv("AI_EFFORT", "medium")
AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "16000"))
AI_HISTORY_MESSAGES = int(os.getenv("AI_HISTORY_MESSAGES", "40"))
AI_SERVER_FALLBACKS = env_bool("AI_SERVER_FALLBACKS", True)
# If the primary model is overloaded or down, retry once on this model ("" = no fallback).
AI_FALLBACK_MODEL = os.getenv("AI_FALLBACK_MODEL", "claude-sonnet-5-5")
# Quotas per learner per day, by tier (premium = premium_student or content roles), and a monthly site budget.
AI_DAILY_MESSAGES = {"free": int(os.getenv("AI_DAILY_MESSAGES_FREE", "30")),
                     "premium": int(os.getenv("AI_DAILY_MESSAGES_PREMIUM", "200"))}
AI_DAILY_COST_USD = {"free": float(os.getenv("AI_DAILY_COST_USD_FREE", "0.50")),
                     "premium": float(os.getenv("AI_DAILY_COST_USD_PREMIUM", "3.00"))}
AI_MONTHLY_BUDGET_USD = float(os.getenv("AI_MONTHLY_BUDGET_USD", "50"))  # 0 = no cap
# USD per million tokens (Anthropic list prices, Nov 2026). Cache writes are assumed at 1.25x input
# (5-minute cache). Override with AI_PRICES_JSON when prices change; the invoice is authoritative.
AI_PRICES = {
    "claude-opus-5-5": {"input": 4, "output": 20, "cache_read": 0.20, "cache_write": 5},
    "claude-sonnet-5-5": {"input": 2, "output": 10, "cache_read": 0.10, "cache_write": 2.5},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125},
}
if os.getenv("AI_PRICES_JSON"):
    import json as _json
    AI_PRICES.update(_json.loads(os.environ["AI_PRICES_JSON"]))
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")

# Email (verification codes, password reset). Console backend in development.
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend" if DEBUG
                          else "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Arabic Academy <no-reply@localhost>")

# SMS for phone verification / OTP: "console" (development only) until a real provider is configured.
SMS_PROVIDER = os.getenv("SMS_PROVIDER", "console" if DEBUG else "disabled")

# Google Sign-In: comma-separated OAuth client IDs (web + Android). Empty = Google login disabled.
GOOGLE_CLIENT_IDS = env_list("GOOGLE_CLIENT_IDS", "")

# Accounts scheduled for deletion are purged after this many days (manage.py purge_deleted_accounts).
ACCOUNT_DELETION_GRACE_DAYS = int(os.getenv("ACCOUNT_DELETION_GRACE_DAYS", "30"))

# Text-to-speech (generated once by `manage.py generate_audio`, stored as AudioResource files).
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_PLAN = os.getenv("ELEVENLABS_PLAN", "free").strip().lower()
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")
ELEVENLABS_MODEL_ID = os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")

# ---------------------------------------------------------------- Security (production)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    # Health checks from the server itself (deploy script, uptime probes on 127.0.0.1) use plain HTTP.
    SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/"]
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"

LOG_DIR = Path(os.getenv("DJANGO_LOG_DIR", BASE_DIR / "logs"))
if len(sys.argv) > 1 and sys.argv[1] == "test":  # test runs must not fill the real error log
    import tempfile
    LOG_DIR = Path(tempfile.gettempdir()) / "arabic-academy-test-logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"verbose": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
        "errors_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "errors.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "level": "WARNING",
            "formatter": "verbose",
            "encoding": "utf-8",
        },
    },
    "root": {"handlers": ["console", "errors_file"], "level": "INFO"},
    "loggers": {
        "django.request": {"handlers": ["console", "errors_file", "mail_admins"], "level": "WARNING", "propagate": False},
    },
}
LOGGING["handlers"]["mail_admins"] = {"class": "django.utils.log.AdminEmailHandler", "level": "ERROR",
                                      "filters": ["require_debug_false"]}
LOGGING["filters"] = {"require_debug_false": {"()": "django.utils.log.RequireDebugFalse"},
                      "skip_expected_503": {"()": "core.logging_filters.SkipExpected503"}}
for _handler in ("errors_file", "mail_admins"):
    LOGGING["handlers"][_handler]["filters"] = LOGGING["handlers"][_handler].get("filters", []) + ["skip_expected_503"]
# Server errors and ops_check failures are e-mailed here (comma-separated), once e-mail is configured.
ADMINS = [(e.strip(), e.strip()) for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()]

# Public website (no-login pages)
PUBLIC_API_MAX_AGE = int(os.getenv("PUBLIC_API_MAX_AGE", "300"))  # Cache-Control max-age for /api/v1/public/
# When content is published/changed, Django asks Next.js to refresh its cached pages (optional).
WEB_REVALIDATE_URL = os.getenv("WEB_REVALIDATE_URL", "")  # e.g. http://127.0.0.1:3000/api/revalidate
WEB_REVALIDATE_SECRET = os.getenv("WEB_REVALIDATE_SECRET", "")

# Audio engine
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "elevenlabs")
TTS_AUTO_ENQUEUE = env_bool("TTS_AUTO_ENQUEUE", True)  # queue TTS for new/changed words and phrases (not run)
# Server speech-to-text, tried in order when the browser cannot recognise speech. Empty = browser only.
STT_PROVIDERS = [p.strip() for p in os.getenv("STT_PROVIDERS", "").split(",") if p.strip()]  # e.g. "elevenlabs"
ELEVENLABS_STT_MODEL = os.getenv("ELEVENLABS_STT_MODEL", "scribe_v1")
STT_MAX_UPLOAD_MB = int(os.getenv("STT_MAX_UPLOAD_MB", "5"))

# Free self-hosted Arabic TTS (arabic_tts app, CPU only). Models: `manage.py tts_download_models`;
# speech is made by the `manage.py tts_worker` process, never inside a web request.
TTS_MODEL_DIR = Path(os.getenv("TTS_MODEL_DIR", BASE_DIR / "tts_models"))
TTS_THREADS = int(os.getenv("TTS_THREADS", "1"))            # 1 is fastest on the 2-vCPU server
TTS_DEFAULT_MODEL = os.getenv("TTS_DEFAULT_MODEL", "tiny_voca")
TTS_MAX_CHARS = int(os.getenv("TTS_MAX_CHARS", "500"))      # per request
TTS_URL_MAX_AGE = int(os.getenv("TTS_URL_MAX_AGE", "86400"))  # signed audio links, seconds
TTS_KEEP_DAYS = int(os.getenv("TTS_KEEP_DAYS", "60"))       # unused generated audio is deleted after this
# Serve /media/audio/ from Django (when Nginx cannot read the media folder itself).
SERVE_AUDIO_MEDIA = env_bool("SERVE_AUDIO_MEDIA", False)

# Android app
APP_MIN_VERSION = os.getenv("APP_MIN_VERSION", "1.0.0")      # older apps must update
APP_LATEST_VERSION = os.getenv("APP_LATEST_VERSION", "1.0.0")
APP_STORE_URL = os.getenv("APP_STORE_URL", "")
EXPO_ACCESS_TOKEN = os.getenv("EXPO_ACCESS_TOKEN", "")      # only for Expo "enhanced push security"

# Subscriptions (off until the owner decides on plans, prices and payment providers)
SUBSCRIPTIONS_ENABLED = env_bool("SUBSCRIPTIONS_ENABLED", False)
# Guest access: visitors get an anonymous account (no e-mail / password) with one click or automatically on
# the website (GUEST_MODE=1 in web.env). Turn off once normal sign-in (e-mail delivery) is ready.
GUEST_ACCESS_ENABLED = env_bool("GUEST_ACCESS_ENABLED", False)
GOOGLE_PLAY_PACKAGE = os.getenv("GOOGLE_PLAY_PACKAGE", "com.arabicacademy.app")
GOOGLE_PLAY_SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_PLAY_SERVICE_ACCOUNT_FILE", "")
GOOGLE_PLAY_RTDN_TOKEN = os.getenv("GOOGLE_PLAY_RTDN_TOKEN", "")  # secret in the Pub/Sub push URL
