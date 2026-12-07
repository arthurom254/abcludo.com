import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from phone_inbox.models import Message
from .models import MpesaSendMoneyCallback
from .parsing import NotAReceiptError, ValidationError, parse_mpesa

logger = logging.getLogger(__name__)

MPESA_SENDERS = {"MPESA", "M-PESA"}


def _process(message_id: int) -> None:
    message = Message.objects.get(pk=message_id)
    try:
        data, is_grok = parse_mpesa(message.body)
    except NotAReceiptError:
        return  # not an incoming transaction, ignore
    except ValidationError as e:
        logger.warning("M-PESA message %s failed validation: %s", message_id, e)
        return
    except Exception:
        logger.exception("M-PESA message %s: parser/API error", message_id)
        return

    MpesaSendMoneyCallback.objects.get_or_create(
        transaction_id=data["transaction_id"],
        defaults={
            "message": message,
            "amount": data["amount"],
            "balance": data["balance"],
            "name": data["name"],
            "phone_number": data["phone_number"],
            "transaction_at": data["transaction_at"] or message.sent_at,
            "is_grok": is_grok,
        },
    )


@receiver(post_save, sender=Message)
def create_mpesa_callback(sender, instance: Message, created: bool, **kwargs):
    if not created or instance.sender.strip().upper() not in MPESA_SENDERS:
        return
    transaction.on_commit(lambda: _process(instance.pk))