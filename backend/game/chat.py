import re
import secrets
import time


class Chat:
    """Per-room chat, reactions and typing. Only humans use it, so bots never talk."""

    def __init__(self, log=None):
        self.log, self.seen = log or [], {}

    def allow(self, kind, idx, gap):
        now = time.monotonic()
        ok = now - self.seen.get((kind, idx), -99) >= gap
        if ok:
            self.seen[(kind, idx)] = now
        return ok

    def message(self, idx, text, to):
        text = " ".join(str(text).split())[:120]
        if not text or not self.allow("chat", idx, 0.7):
            return None
        message = {"id": secrets.token_hex(3), "from": idx, "to": to, "text": text, "ts": int(time.time())}
        self.log = (self.log + [message])[-40:]
        return message

    def reaction(self, idx, code):
        return code if re.fullmatch(r"[0-9a-f]{2,8}(-[0-9a-f]{2,8}){0,6}", str(code)) and self.allow("react", idx, 1.0) else None

    def visible(self, idx):
        return [m for m in self.log if m["to"] is None or idx in m["to"] or m["from"] == idx]
