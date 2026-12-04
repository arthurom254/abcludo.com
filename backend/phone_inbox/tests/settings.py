SECRET_KEY = "test"
INSTALLED_APPS = ["phone_inbox"]
ROOT_URLCONF = "tests.urls"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
PHONE_INBOX = {"SECRET": "test-secret"}
