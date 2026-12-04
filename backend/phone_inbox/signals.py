from django.dispatch import Signal

#: Sent once for every NEW (non-duplicate) SMS, after the DB commit.
#: Receivers get `sender=Message` and `message=<Message instance>`.
#: Exceptions in receivers are logged and never fail the request.
message_received = Signal()
