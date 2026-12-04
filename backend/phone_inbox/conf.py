"""Settings access. Configure with a `PHONE_INBOX` dict in your settings."""
from django.conf import settings

DEFAULTS = {
    # Shared HMAC secret. Required; must match the secret set on the phone.
    "SECRET": "",
    # HTTP status for an already-stored message. Keep it 2xx: the phone app
    # retries on any non-2xx reply, so 409 would trigger a retry storm.
    "DUPLICATE_STATUS": 200,
    # Requests larger than this are rejected with 413.
    "MAX_BODY_BYTES": 64 * 1024,
    # Set False if your phone app sends heartbeats without a signature.
    "HEARTBEAT_REQUIRES_SIGNATURE": True,
}


def get(name: str):
    """Return one setting, falling back to its default."""
    return {**DEFAULTS, **getattr(settings, "PHONE_INBOX", {})}[name]
