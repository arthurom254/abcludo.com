"""Parsing of the phone app's JSON body."""
import json
from datetime import datetime, timezone

MAX_SENDER_LENGTH = 64


def to_datetime(value: object) -> datetime | None:
    """Epoch milliseconds (int or numeric string) -> aware datetime, else None."""
    try:
        return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def parse_payload(raw: bytes) -> dict | None:
    """Return cleaned fields, or None if the body is not a usable SMS.

    Accepts the SMS-to-URL Forwarder defaults (`from`, `text`, `sentStamp`,
    `receivedStamp`, `sim`) and also `sender` / `message`.
    """
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    sender = data.get("from") or data.get("sender")
    text = data.get("text") or data.get("message")
    if not (isinstance(sender, str) and 0 < len(sender) <= MAX_SENDER_LENGTH):
        return None
    if not (isinstance(text, str) and text):
        return None
    return {
        "sender": sender,
        "body": text,
        "sim": str(data.get("sim") or "")[:32],
        "sent_at": to_datetime(data.get("sentStamp")),
        "received_at": to_datetime(data.get("receivedStamp")),
    }
