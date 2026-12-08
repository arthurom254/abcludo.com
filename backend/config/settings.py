import os
import sys
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv()
SECRET_KEY = os.environ.get("SECRET_KEY", "*f7i!NldwuVdk+Na=7&e4fed8a812a0479ce0483c06bb7e04c46d650d337241482a048921a64b3160ad21v6CG8$Ux^&$Qz-Mj=j+")
DEBUG = os.environ.get("DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "*").split(",")
REDIS_URL = os.environ.get("REDIS_URL", "")
# the Vite dev server proxies /api, so its origin must be trusted for CSRF (set your real origin in production)
CSRF_TRUSTED_ORIGINS = os.environ.get("CSRF_TRUSTED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8002,http://localhost:4173,http://127.0.0.1:4173").split(",")

INSTALLED_APPS = [
    "daphne", "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "channels", "accounts", "ledger", "game","phone_inbox"
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
    "DIRS": [BASE_DIR / "templates"],  # index.html, written by `npm run build` in frontend/
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages"]},
}]
ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"
AUTH_USER_MODEL = "accounts.User"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"
STATICFILES_DIRS = [d for d in [BASE_DIR / "frontend_build"] if d.is_dir()]
WHITENOISE_USE_FINDERS = DEBUG
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"



IS_TESTING = "test" in sys.argv

if IS_TESTING:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "test.sqlite3",
            "OPTIONS": {"timeout": 30},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", ""),
            "USER": os.environ.get("DB_USER", ""),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }


CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CHANNEL_LAYERS = {"default": (
    {"BACKEND": "channels_redis.core.RedisChannelLayer", "CONFIG": {"hosts": [REDIS_URL]}}
    if REDIS_URL else {"BACKEND": "channels.layers.InMemoryChannelLayer"}
)}
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 6}}]
if "test" in sys.argv:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast hashing, tests only

SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG

# --- coins (ledger app) ---
SIGNUP_COINS = int(os.environ.get("SIGNUP_COINS", 0))  # free coins on register
COIN_PRICE_KES = 1  # price of one coin
BUY_LIMITS = {"min": 1, "max": 10000, "max_pending": 3}
# Withdrawals. Every number the terms page and the profile form show comes from here (coins unless the name says KES).
WITHDRAW = {
    "MIN": 40,           # least coins in one withdrawal
    "MAX": 5000,         # most coins in one withdrawal
    "DAILY_MAX": 10000,  # most coins a player can request in any rolling 24 hours (paid, awaiting, not returned ones)
    "MAX_PENDING": 2,    # requests that may be awaiting payment at once
    "FEE_PERCENT": 5,    # platform fee, % of the coins withdrawn, rounded up to a whole coin
    "FEE_MIN": 1,        # ...but never less than this many coins
}

# --- game app ---
LUDO = {
    "STAKES": [20, 50, 100], "MAX_STAKE": 1000, "RAKE_PERCENT": 0,
    "QUICK_SECONDS": 300,      # default length of a quick match (played time, paused time does not count)
    "QUICK_OVERTIME": 30,       # seconds added each time a quick match ends level
    "QUICK_MINUTES": [3, 5, 10], "MAX_QUICK_MINUTES": 30,  # public choices / the most a private room may pick
    "TURN_SECONDS": 15,        # time to roll or pick a piece before the server plays for you
    "DISCONNECT_GRACE": 6,     # seconds before a bot covers a dropped player
    "ABANDON": 600,            # nobody connected this long: cancel and refund (until then the game just waits)
    "DICE_HOLD": 1.8, "CUT_HOLD": 2.6, "PASS_HOLD": 1.0, "START_COUNT": 3, "OVER_KEEP": 45,
}
PHONE_INBOX = {
    "SECRET": os.environ.get("PHONE_INBOX_SECRET", "y_FDSKhi6yJFlpRaltZUy_wH3MfwIWLC9C5rGDlr9e8"),  # required, same secret as on the phone
    # optional (defaults shown):
    # "DUPLICATE_STATUS": 200,                 # keep 2xx; non-2xx makes the phone retry
    # "MAX_BODY_BYTES": 65536,
    "HEARTBEAT_REQUIRES_SIGNATURE": False,
}



# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Africa/Nairobi'

USE_I18N = True

USE_TZ = True
