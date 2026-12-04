from django.dispatch import receiver
from phone_inbox.signals import message_received

@receiver(message_received)
def on_sms(sender, message, **kwargs):
    if message.sender == "MPESA":
        print(message)