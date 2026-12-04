"""Django system checks: catch bad configuration at startup, not at 3am."""
from django.conf import settings
from django.core.checks import Error, Warning, register

from .conf import DEFAULTS


@register()
def check_settings(app_configs, **kwargs):
    user = getattr(settings, "PHONE_INBOX", {})
    problems = []
    if not isinstance(user, dict) or not user.get("SECRET"):
        problems.append(Error(
            "PHONE_INBOX['SECRET'] is not set.",
            hint="Add PHONE_INBOX = {'SECRET': '<same secret as on the phone>'} to settings.",
            id="phone_inbox.E001",
        ))
        return problems
    for key in set(user) - set(DEFAULTS):
        problems.append(Warning(f"Unknown PHONE_INBOX key: {key!r}.", id="phone_inbox.W001"))
    status = user.get("DUPLICATE_STATUS", DEFAULTS["DUPLICATE_STATUS"])
    if not (isinstance(status, int) and 200 <= status < 300):
        problems.append(Warning(
            "PHONE_INBOX['DUPLICATE_STATUS'] should be 2xx, otherwise the phone retries duplicates.",
            id="phone_inbox.W002",
        ))
    return problems
