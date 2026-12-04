from django.apps import AppConfig


class PhoneInboxConfig(AppConfig):
    name = "phone_inbox"
    verbose_name = "Phone inbox"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from . import checks  # noqa: F401  (registers the system checks)
