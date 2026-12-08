from django.conf import settings
from django.db import models
from django.db.models import Q


class Account(models.Model):
    """A bucket of coins. `balance` is a cache of the sum of its posted entries, kept in step atomically."""

    code = models.CharField(max_length=64, unique=True)  # user:<id>, escrow:<room>, house, mint
    allow_negative = models.BooleanField(default=False)  # only the mint and house accounts
    balance = models.BigIntegerField(default=0)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(balance__gte=0) | Q(allow_negative=True), name="no_overdraft")]

    def __str__(self):
        return f"{self.code}: {self.balance}"


class Transaction(models.Model):
    PENDING, POSTED, VOID = "pending", "posted", "void"
    ref = models.CharField(max_length=100, unique=True)  # idempotency key, a replay can never double-post
    kind = models.CharField(max_length=20, db_index=True)
    status = models.CharField(max_length=8, default=PENDING, db_index=True)
    memo = models.CharField(max_length=200, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(null=True, blank=True)


class Entry(models.Model):
    """One leg of a transaction. Positive credits the account, negative debits it. A transaction's legs sum to zero."""

    tx = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name="entries")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="entries")
    amount = models.BigIntegerField()

    class Meta:
        constraints = [models.CheckConstraint(condition=~Q(amount=0), name="entry_not_zero")]
        indexes = [models.Index(fields=["account", "id"])]


class BuyRequest(models.Model):
    PENDING, COMPLETED, REJECTED = "pending", "completed", "rejected"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="buy_requests")
    coins = models.PositiveIntegerField()
    price_kes = models.PositiveIntegerField()
    payment_ref = models.CharField(max_length=40, blank=True)  # e.g. the M-Pesa code the user paid with
    status = models.CharField(max_length=10, default=PENDING, db_index=True)
    tx = models.OneToOneField(Transaction, on_delete=models.PROTECT, related_name="buy_request")
    # the M-Pesa SMS that paid for it; one-to-one, so a payment can only ever credit one request
    callback = models.OneToOneField("MpesaSendMoneyCallback", null=True, blank=True, on_delete=models.PROTECT, related_name="buy_request")
    created = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    @property
    def transaction_id(self):
        return self.payment_ref


class WithdrawRequest(models.Model):
    """Coins held in the player's `withdraw:<id>` account while we pay them. PENDING = awaiting payment."""

    PENDING, COMPLETED, REJECTED = "pending", "completed", "rejected"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="withdraw_requests")
    coins = models.PositiveIntegerField()  # everything held, fee included
    fee = models.PositiveIntegerField(default=0)  # platform fee in coins, only taken when the payout is made
    payout_kes = models.PositiveIntegerField()  # what we send: (coins - fee) * price of a coin
    phone = models.CharField(max_length=12)  # the player's number when they asked; the payout goes here
    status = models.CharField(max_length=10, default=PENDING, db_index=True)
    hold_tx = models.OneToOneField(Transaction, on_delete=models.PROTECT, related_name="withdraw_request")
    # the outgoing "sent to" SMS that proved we paid; one-to-one so one SMS completes one withdrawal
    callback = models.OneToOneField("MpesaSendMoneyCallback", null=True, blank=True, on_delete=models.PROTECT, related_name="withdraw_request")
    created = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"withdraw #{self.pk}: {self.coins} coins ({self.status})"



class MpesaSendMoneyCallback(models.Model):
    """One parsed M-Pesa SMS. `phone_number` is always the OTHER party: who paid us (IN, often masked)
    or who we paid (OUT, shown in full)."""

    IN, OUT = "in", "out"
    message = models.OneToOneField(
        "phone_inbox.Message", on_delete=models.CASCADE, related_name="mpesa_callback"
    )
    direction = models.CharField(max_length=3, default=IN, choices=[(IN, "Received"), (OUT, "Sent")], db_index=True)
    transaction_id = models.CharField(max_length=10, unique=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    balance = models.DecimalField(max_digits=14, decimal_places=2)
    name = models.CharField(max_length=128)
    phone_number = models.CharField(max_length=20)
    transaction_at = models.DateTimeField(null=True, blank=True)
    is_grok = models.BooleanField(
        default=False, help_text="True (1) when the LLM fallback had to parse it"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.transaction_id}: {self.amount} {'from' if self.direction == self.IN else 'to'} {self.name}"
