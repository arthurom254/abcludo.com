"""Two endpoints. Real HTTP status codes:

    201  SMS stored
    200  duplicate (configurable, keep 2xx so the phone stops retrying) / heartbeat ok
    400  body is not a usable SMS
    401  missing or invalid X-Signature
    405  wrong method
    413  body too large
"""
import logging

from django.db import IntegrityError, transaction
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import conf
from .models import Heartbeat, Message
from .payload import parse_payload
from .security import make_digest, signature_is_valid
from .signals import message_received

logger = logging.getLogger(__name__)


def reply(status: str, code: int, **extra) -> JsonResponse:
    return JsonResponse({"status": status, **extra}, status=code)


def rejection(request: HttpRequest, *, require_signature: bool = True) -> JsonResponse | None:
    """Size + signature gate. Returns an error response, or None to proceed."""
    declared = int(request.META.get("CONTENT_LENGTH") or 0)
    if declared > conf.get("MAX_BODY_BYTES"):
        return reply("too_large", 413)
    body = request.body
    if len(body) > conf.get("MAX_BODY_BYTES"):
        return reply("too_large", 413)
    if require_signature and not signature_is_valid(
        request.headers.get("X-Signature"), body, conf.get("SECRET")
    ):
        return reply("invalid_signature", 401)
    return None


def notify(message: Message) -> None:
    """Fire the `message_received` signal; log (never raise) receiver errors."""
    for receiver, result in message_received.send_robust(sender=Message, message=message):
        if isinstance(result, Exception):
            logger.error("phone_inbox receiver %r failed", receiver, exc_info=result)


@csrf_exempt
@require_POST
def receive(request: HttpRequest) -> JsonResponse:
    if (rejected := rejection(request)) is not None:
        return rejected
    fields = parse_payload(request.body)
    if fields is None:
        return reply("invalid_payload", 400)
    try:
        with transaction.atomic():
            message = Message.objects.create(
                digest=make_digest(fields["sender"], fields["body"]), **fields
            )
    except IntegrityError:
        return reply("duplicate", conf.get("DUPLICATE_STATUS"))
    transaction.on_commit(lambda: notify(message))
    return reply("created", 201, id=message.pk)


@csrf_exempt
@require_POST
def heartbeat(request: HttpRequest) -> JsonResponse:
    rejected = rejection(request, require_signature=conf.get("HEARTBEAT_REQUIRES_SIGNATURE"))
    if rejected is not None:
        return rejected
    Heartbeat.objects.update_or_create(
        pk=1,
        defaults={
            "last_seen": timezone.now(),
            "payload": request.body[:2000].decode(errors="replace"),
        },
    )
    return reply("ok", 200)
