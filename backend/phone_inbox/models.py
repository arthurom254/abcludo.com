from django.db import models
from django.utils import timezone

from phone_inbox.security import make_digest


class Message(models.Model):
    """One SMS. `digest` = sha256(sender + message) and is unique."""

    digest = models.CharField(max_length=64, unique=True, editable=False)
    sender = models.CharField(max_length=64, db_index=True)
    body = models.TextField()
    sim = models.CharField(max_length=32, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.sender}: {self.body[:40]}"

    def save(self, *args, **kwargs):
        if  not self.digest:
            self.digest = make_digest(self.sender, self.body)
        return super().save(*args, **kwargs)


class Heartbeat(models.Model):
    """Single row (pk=1) holding the phone's most recent heartbeat."""

    last_seen = models.DateTimeField(default=timezone.now)
    payload = models.TextField(blank=True)

    def __str__(self) -> str:
        return f"Last heartbeat {self.last_seen:%Y-%m-%d %H:%M:%S}"
