from pathlib import Path
import os
import sys
from dotenv import load_dotenv
from datetime import timedelta
from celery.schedules import crontab
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

load_dotenv()
# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.1/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'django-insecure-rhzytm^%11%-^noecnpzmruy7_s_6*z&#hzyh+q0@nwb7j6(-v')
SHOW_SWAGGER = int(os.getenv('DJANGO_SHOW_SWAGGER', 1))

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = int(os.getenv('DEBUG', 1))

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '127.0.0.1').split(",")
# CSRF_TRUSTED_ORIGINS = os.getenv("CSRF_TRUSTED_ORIGINS").split(",")

# Application definition

INSTALLED_APPS = [
    "daphne",                           # ASGI runserver (WebSocket of the AI assistant); before staticfiles
    "unfold",                           # ← обязательно первым после daphne
    "unfold.contrib.filters",          # опционально — кастомные фильтры
    "unfold.contrib.forms",            # опционально — красивые формы
    "unfold.contrib.inlines",          # опционально — инлайны

    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.postgres',          # OpClass in the functional index of migration service 0131

    # apps
    "apps.authorization",
    "apps.service",
    "apps.base",

    # packages
    "rest_framework",
    "drf_spectacular",
    "django_filters",
    "corsheaders",
    "channels",                         # WebSocket of the AI assistant (apps/service/assistant/consumers.py)
    "rest_framework_simplejwt",
    "modeltranslation",
    'ckeditor',
    'ckeditor_uploader',  # For image/file upload suppert
    "apps.payment",

]

MIDDLEWARE = [
    #custom middleware
    "middleware.request_log.RequestLogMiddleware",

    'django.middleware.security.SecurityMiddleware',
    # ETag on GET responses (+ Last-Modified of the views that set it) -> 304 for If-None-Match / If-Modified-Since
    'django.middleware.http.ConditionalGetMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    # the request language for modeltranslation; RequestLanguageMiddleware keeps the default one
    # active outside the client API (see middleware/language.py)
    'django.middleware.locale.LocaleMiddleware',
    'middleware.language.RequestLanguageMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',

    #custom middleware
    "middleware.auth_blocker.IsAuthenticatedMiddleware",
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# HTTPS behind nginx (prod: HTTPS_ONLY=1; nginx must send `X-Forwarded-Proto $scheme`): HSTS + secure cookies.
# nosniff, Referrer-Policy same-origin, X-Frame-Options DENY and COOP are Django defaults.
if int(os.getenv("HTTPS_ONLY", 0)):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", 31536000))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'x-api-key',
    'content-type',
    'Authorization',
    'x-device-id',
    'x-platform',  # utils/platform.py; a header missing here = the browser blocks every request that sends it
]

WSGI_APPLICATION = 'config.wsgi.application'
# the WebSocket of the AI assistant (Django Channels, daphne); plain HTTP stays on gunicorn (WSGI)
ASGI_APPLICATION = 'config.asgi.application'
# Channel layer = how an HTTP request (gunicorn) reaches the sockets (daphne): the admin chat socket
# (apps/base/consumers.py) gets the read events through it. The Redis of the cache, another db; a dead Redis
# only loses the live event (apps/base/chat.broadcast logs it), the read state itself is in the db.
# Not "default": a consumer without its own alias (the AI assistant) stays without a layer, so Redis can't break it.
CHANNEL_LAYER_URL = os.getenv("CHANNEL_LAYER_URL", "redis://127.0.0.1:6379/3")
CHANNEL_LAYERS = {
    "admin_chat": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [{"address": CHANNEL_LAYER_URL, "socket_connect_timeout": 2, "socket_timeout": 2}],
            "expiry": 30,  # an event no socket took in 30 s is dropped (the panel reloads the chat anyway)
        },
    },
}

# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.sqlite3',
#         'NAME': BASE_DIR / 'db.sqlite3',
#     }
# }

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME', 'default'),
        'USER': os.getenv('DB_USER', 'default'),
        'PASSWORD': os.getenv('DB_PASSWORD', 'default'),
        'HOST': os.getenv('DB_HOST', 'localhost'),
        'PORT': os.getenv('DB_PORT', 5432),
    }
}

CONN_MAX_AGE = 60

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'apps.authorization.custom_jwt.CustomJwtAuthentication',
    ),
    'EXCEPTION_HANDLER': 'exceptions.handler.custom_exception_handler',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    # 'DEFAULT_THROTTLE_CLASSES': [
    #     'rest_framework.throttling.AnonRateThrottle',
    #     'rest_framework.throttling.UserRateThrottle',
    # ],
    # 'DEFAULT_THROTTLE_RATES': {
    #     'anon': '240/minute',
    #     'user': '360/minute',
    # },
}

# Logging configuration
# https://docs.djangoproject.com/en/5.1/topics/logging/
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOG_LEVEL = os.getenv("LOG_LEVEL", "DEBUG" if DEBUG else "INFO").upper()
LOG_JSON = int(os.getenv("LOG_JSON", 0))
LOG_REQUEST = int(os.getenv("LOG_REQUEST", 1))
LOG_MAX_BYTES = int(os.getenv("LOG_MAX_BYTES", 20 * 1024 * 1024))
LOG_BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", 5))
LOG_ERROR_MAX_BYTES = int(os.getenv("LOG_ERROR_MAX_BYTES", 10 * 1024 * 1024))
LOG_ERROR_BACKUP_COUNT = int(os.getenv("LOG_ERROR_BACKUP_COUNT", 180))

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'filters': {
        'sensitive_data': {
            '()': 'utils.logger.SensitiveDataFilter',
        },
        'request_context': {
            '()': 'utils.logger.RequestContextFilter',
        },
    },
    'formatters': {
        'verbose': {
            '()': 'utils.logger.VerboseFormatter',
            'format': '[%(asctime)s] %(levelname)s %(name)s:%(lineno)d %(message)s '
                      '[req=%(request_id)s user=%(user_id)s]',
        },
        'json': {
            '()': 'utils.logger.JsonFormatter',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'level': LOG_LEVEL,
            'filters': ['sensitive_data', 'request_context'],
            'formatter': 'json' if LOG_JSON else 'verbose',
        },
        'app_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'INFO',
            'filename': str(LOG_DIR / 'app.log'),
            'maxBytes': LOG_MAX_BYTES,
            'backupCount': LOG_BACKUP_COUNT,
            'filters': ['sensitive_data', 'request_context'],
            'formatter': 'json',
            'encoding': 'utf-8',
        },
        'error_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': 'ERROR',
            'filename': str(LOG_DIR / 'error.log'),
            'maxBytes': LOG_ERROR_MAX_BYTES,
            'backupCount': LOG_ERROR_BACKUP_COUNT,
            'filters': ['sensitive_data', 'request_context'],
            'formatter': 'json',
            'encoding': 'utf-8',
        },
    },
    'root': {
        'handlers': ['console', 'app_file', 'error_file'],
        'level': LOG_LEVEL,
    },
    'loggers': {
        'urllib3': {
            'level': 'WARNING',
        },
        # their DEBUG is the internals of every task and broker message
        'celery': {
            'level': 'INFO',
        },
        'kombu': {
            'level': 'INFO',
        },
        'django.request': {
            'handlers': [],
            'level': 'ERROR',
            'propagate': True,
        },
    },
}

JWT_USE = True
ACCESS_TOKEN_LIFETIME = timedelta(days=int(os.getenv('ACCESS_TOKEN_LIFETIME_DAYS', 1)))
REFRESH_TOKEN_LIFETIME = timedelta(days=int(os.getenv('REFRESH_TOKEN_LIFETIME_DAYS', 2)))

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': ACCESS_TOKEN_LIFETIME,
    'REFRESH_TOKEN_LIFETIME': REFRESH_TOKEN_LIFETIME,
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
}

# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/


# Redis cache configuration (django-redis)
# Ensure you install: pip install django-redis
# Configure env vars: REDIS_URL or REDIS_HOST/REDIS_PORT/REDIS_DB (and REDIS_PASSWORD if used)
# REDIS_URL = os.getenv("REDIS_URL")
# if not REDIS_URL:
#     REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
#     REDIS_PORT = os.getenv("REDIS_PORT", "6379")
#     REDIS_DB = os.getenv("REDIS_DB", "0")
#     REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")
#     if REDIS_PASSWORD:
#         REDIS_URL = f"redis://:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"
#     else:
#         REDIS_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv("CACHE_REDIS_URL") or "redis://127.0.0.1:6379/1",
        "OPTIONS": {
            # Use DefaultClient for connection pooling
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            # "PASSWORD": os.getenv("REDIS_PASSWORD", None),
        },
        # "KEY_PREFIX": os.getenv("CACHE_KEY_PREFIX", "buildex"),
    }
}

# Default TTL for cache.get / cache.set usage in seconds
CACHE_TTL = int(os.getenv("CACHE_TTL", 60 * 5))  # default 5 minutes

# Optional: use cache-based sessions (uncomment if desired)
# SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
# SESSION_CACHE_ALIAS = 'default'

LANGUAGE_CODE = 'ru-ru'

get_text = lambda x: x

LANGUAGES = [
    ('uz', get_text('Uzbek')),
    ('ru', get_text('Russian')),
]

MODELTRANSLATION_DEFAULT_LANGUAGE = 'ru'
MODELTRANSLATION_LANGUAGES = ('uz', 'ru')

TIME_ZONE = 'Asia/Tashkent'

USE_I18N = True

USE_TZ = False

# public address of this backend (https://api.example.uz): absolute media links built outside a request
# (the image of a notification push)
BACKEND_URL = os.getenv("BACKEND_URL", "")
# public address of the site: product links of the Google / Yandex feeds (merchant_feed.py)
SITE_URL = os.getenv("SITE_URL", "https://buildex.uz")

# Celery: `celery -A config worker` + `celery -A config beat` (config/celery.py, tasks in apps/*/tasks.py)
# 0 = no worker: background work runs in threads of the web process (see utils/background.py)
CELERY_ENABLED = int(os.getenv("CELERY_ENABLED", 0))
# the Redis of the cache, another db
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://127.0.0.1:6379/2")
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# a web request must not hang on a dead broker: one quick retry, then the thread fallback
CELERY_BROKER_TRANSPORT_OPTIONS = {"socket_connect_timeout": 3}
CELERY_TASK_PUBLISH_RETRY_POLICY = {"max_retries": 1, "interval_start": 0, "interval_step": 0.2}
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
# keep the LOGGING above (logs/app.log, logs/error.log) in the worker and beat
CELERY_WORKER_HIJACK_ROOT_LOGGER = False
# the schedule is in TIME_ZONE; the same jobs by hand: the management commands of the same names
CELERY_BEAT_SCHEDULE = {
    "retry-order-events": {
        "task": "apps.service.tasks.retry_order_events",
        "schedule": crontab(),  # every minute
    },
    "push-due-notifications": {
        "task": "apps.base.tasks.push_due_notifications",
        "schedule": crontab(),
    },
    "recalculate-badges": {
        "task": "apps.service.tasks.recalculate_badges",
        "schedule": crontab(minute="*/15"),
    },
    "import-characteristics": {
        "task": "apps.service.tasks.import_characteristics",
        "schedule": crontab(minute=20),  # every hour
    },
    "refresh-filter-pages": {
        "task": "apps.service.tasks.refresh_filter_pages",
        "schedule": crontab(minute=40),  # every hour, after import_characteristics
    },
    "build-merchant-feeds": {
        "task": "apps.service.tasks.build_merchant_feeds",
        "schedule": crontab(hour="*/6", minute=50),  # 4 times a day, after the hourly jobs
    },
    "build-catalog-export": {
        "task": "apps.service.tasks.build_catalog_export",
        "schedule": crontab(hour=5, minute=10),  # once a day, before the working day
    },
    "expire-pickup-orders": {
        "task": "apps.service.tasks.expire_pickup_orders",
        "schedule": crontab(minute="*/10"),
    },
    "clean-feed-log": {
        "task": "apps.service.tasks.clean_feed_log",
        "schedule": crontab(hour=4, minute=30),
    },
    "clean-image-search-log": {
        "task": "apps.service.tasks.clean_image_search_log",
        "schedule": crontab(hour=4, minute=40),
    },
    "build-product-funnel": {
        "task": "apps.service.tasks.build_product_funnel",
        "schedule": crontab(hour=0, minute=30),
    },
}

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.1/howto/static-files/

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'
# files served only through a view (nginx serves MEDIA_ROOT to anybody): the catalog export of the CRM
PRIVATE_ROOT = BASE_DIR / 'private'
# the secret part of the catalog export link (feeds/catalog.xlsx?token=<token>, catalog_export.py); empty = no link
CATALOG_EXPORT_TOKEN = os.getenv("CATALOG_EXPORT_TOKEN", "")

# CKEditor upload path
CKEDITOR_UPLOAD_PATH = "uploads/"
# CKEDITOR_IMAGE_BACKEND = "pillow"
# CKEDITOR_ALLOW_NONIMAGE_FILES = True

# Default primary key field type
# https://docs.djangoproject.com/en/5.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# `manage.py test` runs with the developer's .env: without the tokens nothing reaches the real group / customers
_RUNNING_TESTS = "test" in sys.argv[1:2]
TELEGRAM_BOT_TOKEN = "" if _RUNNING_TESTS else os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "")
_telegram_topic_id = os.getenv("TELEGRAM_TOPIC_ID") or os.getenv("TELEGRAM_ORDER_TOPIC_ID")
try:
    TELEGRAM_TOPIC_ID = int(_telegram_topic_id) if _telegram_topic_id else None
except (TypeError, ValueError):
    TELEGRAM_TOPIC_ID = None
TELEGRAM_API_URL = (
    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage?chat_id={TELEGRAM_CHANNEL_ID}"
    + (f"&message_thread_id={TELEGRAM_TOPIC_ID}" if TELEGRAM_TOPIC_ID else "")
    + "&text="
)

# Support chat: customer messages go to the orders group (TELEGRAM_CHANNEL_ID), own topic
try:
    TELEGRAM_CHAT_TOPIC_ID = int(os.getenv("TELEGRAM_CHAT_TOPIC_ID") or 0) or None
except (TypeError, ValueError):
    TELEGRAM_CHAT_TOPIC_ID = None

# Product reviews / questions from customers: same group, own topics
TELEGRAM_COMMENT_TOPIC_ID = 91
TELEGRAM_QUESTION_TOPIC_ID = 93

# Telegram bot for OTP fallback (SMS didn't arrive -> code via bot)
# same bot as order notifications unless a separate one is configured
TELEGRAM_OTP_BOT_TOKEN = "" if _RUNNING_TESTS else os.getenv("TELEGRAM_OTP_BOT_TOKEN") or TELEGRAM_BOT_TOKEN
TELEGRAM_OTP_BOT_USERNAME = os.getenv("TELEGRAM_OTP_BOT_USERNAME", "")
TELEGRAM_OTP_WEBHOOK_SECRET = os.getenv("TELEGRAM_OTP_WEBHOOK_SECRET", "")
TELEGRAM_LINK_TOKEN_TTL_MINUTES = int(os.getenv("TELEGRAM_LINK_TOKEN_TTL_MINUTES", "10"))

# OTP code lifetime (SMS and Telegram)
OTP_LIFETIME_SECONDS = int(os.getenv("OTP_LIFETIME_SECONDS") or 60)

# store review (Google Play / App Store) test accounts: these numbers get no SMS, their OTP is always
# REVIEW_OTP_CODE (5 digits) and lives REVIEW_OTP_LIFETIME_SECONDS; empty = off (apps/authorization/review.py)
REVIEW_PHONE_NUMBERS = [n.strip() for n in os.getenv("REVIEW_PHONE_NUMBERS", "").split(",") if n.strip()]
REVIEW_OTP_CODE = os.getenv("REVIEW_OTP_CODE", "").strip()
REVIEW_OTP_LIFETIME_SECONDS = int(os.getenv("REVIEW_OTP_LIFETIME_SECONDS") or 600)

SPECTACULAR_SETTINGS = {
    # client schema defaults; admin overrides TITLE/DESCRIPTION/SCHEMA_PATH_PREFIX in config/urls/swagger.py
    "TITLE": "Dommaster APIv1",
    "DESCRIPTION": "API for project Dommaster (mobile / web clients)",
    "VERSION": "v1",
    "CONTACT": {"email": "hikmatullaevabbos24@gmail.com"},
    "LICENSE": {"name": "BSD License"},
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_SETTINGS": {"persistAuthorization": True, "deepLinking": True},
    # `status` exists on other serializers with other choices; without a name it gets a hashed one
    "ENUM_NAME_OVERRIDES": {
        "StaffStatusEnum": "apps.authorization.models.StaffProfile.Status",
        "CustomerPlatformEnum": "apps.authorization.models.Customer.Platform",
        "CustomerRoleEnum": "apps.authorization.models.Customer.Role",
        # used by more than one serializer
        "BannerPlacementEnum": "apps.base.models.Banner.PLACEMENT_CHOICES",
        "BannerStatusEnum": "apps.base.models.Banner.STATUS_CHOICES",
        "HomeBlockStatusEnum": "apps.service.models.HomeBlock.STATUS_CHOICES",
        "HomeBlockTypeEnum": "apps.service.models.HomeBlock.TYPE_CHOICES",
        "ProductModerationStatusEnum": "apps.service.models.ProductModeration.STATUS_CHOICES",
        "ModerationCheckEnum": "apps.service.moderation.CHECKS",
        "FilterPageLevelEnum": "apps.service.models.FilterPage.LEVELS",
    },
}

CKEDITOR_CONFIGS = {
    'default': {
        'toolbar': 'Full',
        'height': 400,
        'width': '100%',
        'tabSpaces': 4,

        # Enable content embedding (YouTube, Vimeo, etc.)
        'extraPlugins': ','.join([
            'uploadimage',  # allow image uploads
            # 'uploadfile',       # allow file uploads
            'embed',  # for oEmbed videos
            'autoembed',  # automatically embed URLs
            'image2',  # enhanced image plugin
            'codesnippet',  # code blocks with syntax highlighting
            'autogrow',  # auto-resize editor
            'clipboard',  # copy/paste features
            'justify',  # text alignment
            'colorbutton',  # text color
            'font',  # font options
            # 'video',            # optional video plugin
        ]),

        'toolbar_Full': [
            {'name': 'document', 'items': ['Source', '-', 'Preview', 'Print']},
            {'name': 'clipboard', 'items': ['Cut', 'Copy', 'Paste', 'PasteText', 'PasteFromWord', '-', 'Undo', 'Redo']},
            {'name': 'editing', 'items': ['Find', 'Replace', '-', 'SelectAll']},
            {'name': 'styles', 'items': ['Format', 'Font', 'FontSize']},
            {'name': 'basicstyles', 'items': ['Bold', 'Italic', 'Underline', 'Strike', '-', 'RemoveFormat']},
            {'name': 'colors', 'items': ['TextColor', 'BGColor']},
            {'name': 'paragraph',
             'items': ['NumberedList', 'BulletedList', '-', 'Outdent', 'Indent', '-', 'Blockquote', '-', 'JustifyLeft',
                       'JustifyCenter', 'JustifyRight', 'JustifyBlock']},
            {'name': 'links', 'items': ['Link', 'Unlink', 'Anchor']},
            {'name': 'insert',
             'items': ['Image', 'UploadImage', 'Table', 'HorizontalRule', 'Smiley', 'SpecialChar', 'Embed',
                       'CodeSnippet']},
            {'name': 'tools', 'items': ['Maximize', 'ShowBlocks']},
        ],

        'codeSnippet_theme': 'monokai_sublime',
        'autoGrow_minHeight': 200,
        'autoGrow_maxHeight': 800,
        'autoGrow_bottomSpace': 50,

        # Optional: limit allowed content to avoid security issues
        'allowedContent': True,
        'removePlugins': 'stylesheetparser',
        'forcePasteAsPlainText': False,
        'embed_provider': '//ckeditor.iframe.ly/api/oembed?url={url}&callback={callback}',
    }
}

# click_settings
CLICK_SERVICE_ID = int(os.getenv('CLICK_SERVICE_ID', 1))
CLICK_MERCHANT_ID = int(os.getenv('CLICK_MERCHANT_ID', 1))
CLICK_SECRET_KEY = os.getenv('CLICK_SECRET_KEY', "")
CLICK_ACCOUNT_MODEL = os.getenv('CLICK_ACCOUNT_MODEL', "")
CLICK_AMOUNT_FIELD = os.getenv('CLICK_AMOUNT_FIELD', "")

# payme_settings
PAYME_ID = os.getenv('PAYME_ID', 1)
PAYME_KEY = os.getenv('PAYME_KEY', "")

#Uzum Bank
SERVICE_ID_UZUM=int(os.getenv('SERVICE_ID_UZUM', 1))
SERVICE_UZUM_KEY=os.getenv('SERVICE_UZUM_KEY', "")
SERVICE_UZUM_PASSWORD=os.getenv('SERVICE_UZUM_PASSWORD', "")

#web redirected url
REDIRECTED_URL=os.getenv('REDIRECTED_URL', "")




UNFOLD = {
    "SITE_TITLE": "Buildex",
    "SITE_HEADER": "Buildex Admin",
    "SITE_SUBHEADER": "Buildex management system",
    "SITE_URL": "/",
    "SITE_SYMBOL": "speed",  # Material symbol name
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "ENVIRONMENT": os.environ.get("DJANGO_ENV", "development"),
    "SHOW_LANGUAGES": True, # Requires the i18n URL mentioned above

    # ─── Colors (Tailwind-based) ──────────────────────────────────
    "COLORS": {
        "primary": {
            "50": "240 249 255",
            "100": "224 242 254",
            "200": "186 230 253",
            "300": "125 211 252",
            "400": "56 189 248",
            "500": "14 165 233",
            "600": "2 132 199",
            "700": "3 105 161",
            "800": "7 89 133",
            "900": "12 74 110",
            "950": "8 47 73",
        },
    },

    # ─── Sidebar Navigation ──────────────────────────────────────
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "title": _("Core Management"),
                "items": [
                    {
                        "title": _("Dashboard"),
                        "icon": "dashboard",
                        "link": reverse_lazy("admin:index"),
                    },
                    {
                        "title": _("Users"),
                        "icon": "person",
                        "link": reverse_lazy("admin:auth_user_changelist"),
                    },
                ],
            },
            {
                "title": _("Business Logic"),
                "collapsible": True,
                "items": [
                    {
                        "title": _("Listings"),
                        "icon": "apartment",
                        # "link": reverse_lazy("admin:properties_listing_changelist"),
                    },
                ],
            },
        ],
    },

    # ─── User Profile Menu (Top Right) ────────────────────────────
    "USER_MENU": [
        {
            "title": _("View Website"),
            "icon": "open_in_new",
            "link": "/",
        },
        {
            "title": _("Support"),
            "icon": "help",
            "link": "https://example.com/support",
        },
    ],

    # ─── Top Header Links ─────────────────────────────────────────
    "TABS": [
        {
            "models": [
                "auth.user",
                "auth.group",
            ],
            "items": [
                {
                    "title": _("Access Control"),
                    "link": reverse_lazy("admin:auth_user_changelist"),
                },
            ],
        },
    ],
}

# AI shopping assistant (Gemini, apps/service/assistant/)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
ASSISTANT_ENABLED = int(os.getenv("ASSISTANT_ENABLED", 0))
# search by a picture (assistant/image-search/); also needs ASSISTANT_ENABLED and the budget
ASSISTANT_IMAGE_SEARCH_ENABLED = int(os.getenv("ASSISTANT_IMAGE_SEARCH_ENABLED", 0))
# the vision prompt file apps/service/assistant/image_prompts/<version>.md (the model is GEMINI_MODEL)
ASSISTANT_IMAGE_PROMPT_VERSION = os.getenv("ASSISTANT_IMAGE_PROMPT_VERSION", "v1")
# searches by a picture per day: a customer / guest (device id, cart token, IP), and a guest's IP (a new device id
# does not reset it); counted only for a picture that reaches the model; no per-minute limit (PM 30.11)
ASSISTANT_IMAGE_DAILY_LIMIT = int(os.getenv("ASSISTANT_IMAGE_DAILY_LIMIT", 20))
ASSISTANT_IMAGE_IP_DAILY_LIMIT = int(os.getenv("ASSISTANT_IMAGE_IP_DAILY_LIMIT", 20))  # PM 01.12
# the image search log rows (AssistantImageSearch) are kept this many days (PM 01.12), clean_image_search_log
ASSISTANT_IMAGE_LOG_DAYS = int(os.getenv("ASSISTANT_IMAGE_LOG_DAYS", 180))
# seconds for the whole answer (the vision call + the answer text); the chat's Gemini timeout is 30 s
ASSISTANT_IMAGE_TIMEOUT_SECONDS = int(os.getenv("ASSISTANT_IMAGE_TIMEOUT_SECONDS", 30))
# messages per day: a guest (device id / cart token / IP) and a logged in customer
ASSISTANT_DAILY_LIMIT_GUEST = int(os.getenv("ASSISTANT_DAILY_LIMIT_GUEST", 20))
ASSISTANT_DAILY_LIMIT_CUSTOMER = int(os.getenv("ASSISTANT_DAILY_LIMIT_CUSTOMER", 60))
# messages per minute of one guest / customer; guests also per IP (a new device id does not reset it)
ASSISTANT_MINUTE_LIMIT = int(os.getenv("ASSISTANT_MINUTE_LIMIT", 6))
ASSISTANT_IP_MINUTE_LIMIT = int(os.getenv("ASSISTANT_IP_MINUTE_LIMIT", 20))
ASSISTANT_IP_DAILY_LIMIT = int(os.getenv("ASSISTANT_IP_DAILY_LIMIT", 200))
GEMINI_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", 0.3))
GEMINI_MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", 1024))
# USD per 1M tokens of GEMINI_MODEL (thinking tokens are output); set them to the model's price list
GEMINI_INPUT_PRICE_USD = float(os.getenv("GEMINI_INPUT_PRICE_USD", 0.10))
GEMINI_OUTPUT_PRICE_USD = float(os.getenv("GEMINI_OUTPUT_PRICE_USD", 0.40))
# spend of the calendar month / day (USD): warning -> staff Telegram group; budget -> the assistant stops
# until the next month / day (0 = no limit)
ASSISTANT_BUDGET_WARNING_USD = float(os.getenv("ASSISTANT_BUDGET_WARNING_USD", 50))
ASSISTANT_MONTHLY_BUDGET_USD = float(os.getenv("ASSISTANT_MONTHLY_BUDGET_USD", 60))
ASSISTANT_DAILY_BUDGET_USD = float(os.getenv("ASSISTANT_DAILY_BUDGET_USD", 2))