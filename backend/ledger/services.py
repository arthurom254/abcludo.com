import uuid

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .models import Account, BuyRequest, Entry, Transaction


class InsufficientFunds(Exception):
    pass


class BuyRefused(Exception):
    pass


@transaction.atomic
def post(ref, kind, moves, memo="", pending=False):
    """Record a balanced transaction {account code: signed amount}. Idempotent on `ref`.
    Pending transactions record their legs but leave balances alone until `settle`."""
    if not moves or 0 in moves.values() or sum(moves.values()) != 0:
        raise ValueError("a transaction needs non-zero legs that sum to zero")
    try:
        with transaction.atomic():
            tx = Transaction.objects.create(ref=ref, kind=kind, memo=memo)
    except IntegrityError:
        return Transaction.objects.get(ref=ref)
    accounts = {}
    for code in sorted(moves):
        free = code in ("mint", "house")
        accounts[code], _ = Account.objects.get_or_create(code=code, defaults={"allow_negative": free})
    Entry.objects.bulk_create(Entry(tx=tx, account=accounts[c], amount=a) for c, a in moves.items())
    if not pending:
        settle(tx.pk)
    return tx


@transaction.atomic
def settle(tx_id):
    """Pending -> posted, applying every leg. False if someone else already settled or voided it."""
    if not Transaction.objects.filter(pk=tx_id, status=Transaction.PENDING).update(status=Transaction.POSTED, settled_at=timezone.now()):
        return False
    for entry in Entry.objects.filter(tx_id=tx_id).select_related("account").order_by("account_id"):
        rows = Account.objects.filter(pk=entry.account_id)
        if entry.amount < 0 and not entry.account.allow_negative:
            rows = rows.filter(balance__gte=-entry.amount)  # the overdraft check and the debit are one statement
        if not rows.update(balance=F("balance") + entry.amount):
            raise InsufficientFunds(entry.account.code)
    return True


def void(tx_id):
    return bool(Transaction.objects.filter(pk=tx_id, status=Transaction.PENDING).update(status=Transaction.VOID, settled_at=timezone.now()))


def balance(code):
    return Account.objects.filter(code=code).values_list("balance", flat=True).first() or 0


@transaction.atomic
def request_buy(user, coins, payment_ref=""):
    limits = settings.BUY_LIMITS
    if not isinstance(coins, int) or isinstance(coins, bool) or not limits["min"] <= coins <= limits["max"]:
        raise BuyRefused(f"Choose between {limits['min']} and {limits['max']} coins")
    Account.objects.get_or_create(code=f"user:{user.pk}")
    # serialises one user's requests on databases with row locks; the cap is a soft limit elsewhere
    list(Account.objects.select_for_update().filter(code=f"user:{user.pk}"))
    if BuyRequest.objects.filter(user=user, status=BuyRequest.PENDING).count() >= limits["max_pending"]:
        raise BuyRefused("You already have pending purchases, wait for them to be approved")
    tx = post(f"buy:{uuid.uuid4().hex}", "buy",
              {"mint": -coins, f"user:{user.pk}": coins}, pending=True)
    return BuyRequest.objects.create(user=user, coins=coins, price_kes=coins * settings.COIN_PRICE_KES, payment_ref=str(payment_ref)[:40], tx=tx)


@transaction.atomic
def decide_buy(request_id, approve):
    """Admin decision. Only the first caller wins, so a double click or two admins credit once."""
    new = BuyRequest.COMPLETED if approve else BuyRequest.REJECTED
    if not BuyRequest.objects.filter(pk=request_id, status=BuyRequest.PENDING).update(status=new, decided_at=timezone.now()):
        return False
    tx_id = BuyRequest.objects.values_list("tx_id", flat=True).get(pk=request_id)
    return settle(tx_id) if approve else void(tx_id)
