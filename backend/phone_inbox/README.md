# django-phone-inbox

A pluggable Django app that receives SMS forwarded by an Android phone
([SMS to URL Forwarder](https://f-droid.org/en/packages/tech.bogomolov.incomingsmsgateway)),
verifies an HMAC-SHA-256 signature, de-duplicates, stores, and fires a signal you can hook
automation onto. It also handles the phone's heartbeat.

## Install

Copy the `phone_inbox/` folder into your project (or `pip install ./django-phone-inbox`).

```python
# settings.py
INSTALLED_APPS = [..., "phone_inbox"]

PHONE_INBOX = {
    "SECRET": os.environ["PHONE_INBOX_SECRET"],  # required, same secret as on the phone
    # optional (defaults shown):
    # "DUPLICATE_STATUS": 200,                 # keep 2xx; non-2xx makes the phone retry
    # "MAX_BODY_BYTES": 65536,
    # "HEARTBEAT_REQUIRES_SIGNATURE": True,
}

# urls.py
urlpatterns = [..., path("phone/", include("phone_inbox.urls"))]
```

Then `python manage.py migrate`. A missing `SECRET` fails `manage.py check` at startup.

## Phone setup

Base URL: `https://your.domain/phone/` (keep the trailing slash).

| Phone field | Value |
|---|---|
| Rule URL | `https://your.domain/phone/` (also works at `.../phone/sms/`) |
| Sender | `CRASHGAME` |
| Signing secret | same as `PHONE_INBOX["SECRET"]` |
| Heartbeat URL | `https://your.domain/phone/heartbeat/` |

Leave the payload template at its default.

## Contract

Signature: `X-Signature` = hex `HMAC-SHA256(secret, raw request body)` (an optional `sha256=` prefix is accepted).

| Status | When |
|---|---|
| 201 `created` | new SMS stored |
| 200 `duplicate` | same sender + message already stored (`DUPLICATE_STATUS`) |
| 400 `invalid_payload` | not JSON, or missing `from`/`text` |
| 401 `invalid_signature` | missing/wrong `X-Signature` (nothing is stored) |
| 404 | unknown path under the prefix |
| 405 | not a POST |
| 413 `too_large` | body over `MAX_BODY_BYTES` |

The duplicate hash is SHA-256 of sender + message, so an identical text from the same sender is
stored once, even if it genuinely arrives twice. Replay of a captured request is harmless for the
same reason.

## Automation

```python
from django.dispatch import receiver
from phone_inbox.signals import message_received

@receiver(message_received)
def on_sms(sender, message, **kwargs):
    if message.sender == "CRASHGAME":
        ...  # runs once per new SMS, after the DB commit; errors are logged, never raised
```

Keep receivers fast; hand slow work to Celery/RQ.

## Monitoring the phone

```python
from datetime import timedelta
from django.utils import timezone
from phone_inbox.models import Heartbeat

hb = Heartbeat.objects.filter(pk=1).first()
phone_is_up = hb and timezone.now() - hb.last_seen < timedelta(minutes=15)
```

## Test manually

```bash
BODY='{"from":"CRASHGAME","text":"hello"}'
SIG=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac "$SECRET" -hex | awk '{print $NF}')
curl -i -X POST https://your.domain/phone/ -H "X-Signature: $SIG" \
     -H 'Content-Type: application/json' -d "$BODY"
```

## Develop

`python runtests.py`
