import hashlib
import hmac
import json


def sign(secret: str, body: bytes) -> str:
    """Hex HMAC-SHA-256 of the raw request body."""
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def signature_is_valid(header: str | None, body: bytes, secret: str) -> bool:
    """Constant-time check of the `X-Signature` header (hex, optional `sha256=`)."""
    if not header or not secret:
        return False
    supplied = header.strip().lower().removeprefix("sha256=")
    return hmac.compare_digest(supplied.encode(), sign(secret, body).encode())


def make_digest(sender: str, body: str) -> str:
    """Dedup hash of sender + message (JSON-encoded so fields can't blur)."""
    raw = json.dumps([sender, body], ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()
