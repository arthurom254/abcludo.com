import re
import uuid
from datetime import timedelta
from decimal import ROUND_CEILING, Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from accounts.phone import normalize, same_phone

from .models import Account, BuyRequest, Entry, MpesaSendMoneyCallback, Transaction, WithdrawRequest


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
        raise BuyRefused(f"You already have {limits['max_pending']} pending purchases")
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


# --------------------------------------------------------------------------- #
# Deposits: a player submits the M-Pesa code, the SMS callback becomes coins
# --------------------------------------------------------------------------- #
CODE_RE = re.compile(r"[A-Z0-9]{10}")


def _kes(amount):
    return f"{Decimal(amount):,.2f}".rstrip("0").rstrip(".")


def _buy_mismatch(req, cb):
    """Why this SMS cannot pay this request, or None when it can. The phone check comes first and is the one that
    stops a player using somebody else's code: the number in the SMS (usually masked, 0742***882) must be the
    submitting player's own number, masked the same way."""
    if cb.direction != MpesaSendMoneyCallback.IN or not same_phone(req.user.phone, cb.phone_number):
        return "That payment was not sent from your registered phone number."
    if BuyRequest.objects.filter(callback=cb).exists():
        return "That code has already been used."
    if cb.amount != Decimal(req.price_kes):
        return f"That payment was Ksh {_kes(cb.amount)} but this request is for Ksh {req.price_kes}. Create another payment for Ksh {_kes(cb.amount)} then use the code. "
    return None


@transaction.atomic
def _credit_buy(request_id, cb):
    """Pending -> completed and the coins land, once. False if the request was decided or the SMS already paid."""
    try:
        with transaction.atomic():
            done = BuyRequest.objects.filter(pk=request_id, status=BuyRequest.PENDING).update(
                status=BuyRequest.COMPLETED, callback=cb, payment_ref=cb.transaction_id, decided_at=timezone.now())
    except IntegrityError:  # the one-to-one link: this SMS is already attached to another request
        return False
    return bool(done) and settle(BuyRequest.objects.values_list("tx_id", flat=True).get(pk=request_id))


def confirm_buy(user, request_id, code):
    """The player typed the M-Pesa code of their payment.
    SMS already received -> checked (sender mask, amount, not used before) and the coins are credited now.
    SMS not here yet -> the code is kept on the request and `credit_buy_for_callback` finishes it when the SMS arrives."""
    code = str(code or "").strip().upper()
    if not CODE_RE.fullmatch(code):
        raise BuyRefused("Enter the 10-character code from your M-Pesa SMS.")
    with transaction.atomic():
        req = BuyRequest.objects.select_related("user").filter(pk=request_id if isinstance(request_id, int) else 0, user=user).first()
        if req is None:
            raise BuyRefused("We couldn't find that payment request.")
        if req.status != BuyRequest.PENDING:
            raise BuyRefused(f"That request is already {req.status}.")
        cb = MpesaSendMoneyCallback.objects.filter(transaction_id=code).first()
        if cb is None:
            BuyRequest.objects.filter(pk=req.pk, status=BuyRequest.PENDING).update(payment_ref=code)
        else:
            problem = _buy_mismatch(req, cb)
            if problem:
                raise BuyRefused(problem)
            if not _credit_buy(req.pk, cb):
                raise BuyRefused("That code has already been used.")
    return BuyRequest.objects.get(pk=req.pk)


def credit_buy_for_callback(cb):
    """A payment SMS just arrived: credit the request whose player already submitted its code, after the same
    checks. Every waiting request with that code is tried, so someone else typing your code first gains nothing."""
    if cb.direction != MpesaSendMoneyCallback.IN:
        return None
    for req in BuyRequest.objects.select_related("user").filter(payment_ref=cb.transaction_id, status=BuyRequest.PENDING).order_by("id"):
        if _buy_mismatch(req, cb) is None and _credit_buy(req.pk, cb):
            return req
    return None


# --------------------------------------------------------------------------- #
# Withdrawals: coins wait in withdraw:<user>, locked, until paid or returned
# --------------------------------------------------------------------------- #
class WithdrawRefused(Exception):
    pass


def withdraw_fee(coins):
    """Platform fee in whole coins: FEE_PERCENT of the amount rounded up, but at least FEE_MIN."""
    cfg = settings.WITHDRAW
    pct = (Decimal(str(cfg["FEE_PERCENT"])) * coins / 100).to_integral_value(ROUND_CEILING)
    return max(int(cfg["FEE_MIN"]), int(pct))


def awaiting(user_id):
    """Coins this player has waiting for payment. They cannot be staked or withdrawn again."""
    return balance(f"withdraw:{user_id}")


def terms():
    """Everything the terms page and the withdraw form show. Straight from settings, nothing is hard-coded elsewhere."""
    w, b = settings.WITHDRAW, settings.BUY_LIMITS
    return {
        "coinPriceKes": settings.COIN_PRICE_KES,
        "withdraw": {"min": w["MIN"], "max": w["MAX"], "dailyMax": w["DAILY_MAX"], "maxPending": w["MAX_PENDING"],
                     "feePercent": float(w["FEE_PERCENT"]), "feeMin": w["FEE_MIN"]},
        "buy": {"min": b["min"], "max": b["max"]},
    }


@transaction.atomic
def request_withdraw(user, coins):
    cfg = settings.WITHDRAW
    if not isinstance(coins, int) or isinstance(coins, bool) or coins <= 0:
        raise WithdrawRefused("Enter how many coins to withdraw.")
    if coins < cfg["MIN"]:
        raise WithdrawRefused(f"The minimum withdrawal is {cfg['MIN']} coins.")
    if coins > cfg["MAX"]:
        raise WithdrawRefused(f"The most you can withdraw at once is {cfg['MAX']} coins.")
    fee = withdraw_fee(coins)
    if fee >= coins:
        raise WithdrawRefused("That amount is too small to cover the withdrawal fee.")
    Account.objects.get_or_create(code=f"user:{user.pk}")
    list(Account.objects.select_for_update().filter(code=f"user:{user.pk}"))  # one player's requests at a time where rows lock
    if WithdrawRequest.objects.filter(user=user, status=WithdrawRequest.PENDING).count() >= cfg["MAX_PENDING"]:
        raise WithdrawRefused(f"You already have {cfg['MAX_PENDING']} withdrawals awaiting payment.")
    used = sum(WithdrawRequest.objects.filter(
        user=user, created__gte=timezone.now() - timedelta(hours=24), status__in=[WithdrawRequest.PENDING, WithdrawRequest.COMPLETED],
    ).values_list("coins", flat=True))
    if used + coins > cfg["DAILY_MAX"]:
        raise WithdrawRefused(f"The daily withdrawal limit is {cfg['DAILY_MAX']} coins. You can request {max(0, cfg['DAILY_MAX'] - used)} more in the next 24 hours.")
    try:  # the conditional UPDATE inside post() is the real guard: two racing requests cannot spend the same coin
        hold = post(f"withdraw:{uuid.uuid4().hex}:hold", "withdraw_hold", {f"user:{user.pk}": -coins, f"withdraw:{user.pk}": coins})
    except InsufficientFunds:
        raise WithdrawRefused("You don't have that many coins.") from None
    return WithdrawRequest.objects.create(
        user=user, coins=coins, fee=fee, payout_kes=(coins - fee) * settings.COIN_PRICE_KES, phone=user.phone, hold_tx=hold)


@transaction.atomic
def decide_withdraw(request_id, approve, callback=None):
    """Awaiting -> paid (the coins leave the platform, the fee goes to the house) or -> returned (the player gets
    every coin back). Only the first caller wins, so a double click, two admins or an SMS racing an admin act once."""
    new = WithdrawRequest.COMPLETED if approve else WithdrawRequest.REJECTED
    try:
        with transaction.atomic():
            done = WithdrawRequest.objects.filter(pk=request_id, status=WithdrawRequest.PENDING).update(
                status=new, decided_at=timezone.now(), **({"callback": callback} if callback else {}))
    except IntegrityError:  # that SMS already completed another withdrawal
        return False
    if not done:
        return False
    req = WithdrawRequest.objects.get(pk=request_id)
    held = f"withdraw:{req.user_id}"
    if approve:
        moves = {held: -req.coins, "mint": req.coins - req.fee}
        if req.fee:
            moves["house"] = req.fee
        post(f"withdraw:{req.pk}:paid", "withdraw_paid", moves)
    else:
        post(f"withdraw:{req.pk}:return", "withdraw_return", {held: -req.coins, f"user:{req.user_id}": req.coins})
    return True


def complete_withdrawal(callback, request=None):
    """Finish a withdrawal from the SMS that proves we paid it ("Ksh40.00 sent to DENNIS SALAM 0794148620 ...").
    The number in the SMS must be a registered player's, that player must have a withdrawal awaiting payment for exactly
    this amount, and the SMS must not be older than the request. The SMS is then linked to the request and the held
    coins are paid out. Returns the completed WithdrawRequest, or None when nothing matched (nothing is changed).
    Pass `request` to check one specific request instead of searching."""
    if callback.direction != MpesaSendMoneyCallback.OUT or WithdrawRequest.objects.filter(callback=callback).exists():
        return None
    phone = normalize(callback.phone_number)  # a masked number gives None: it can never complete a payout
    user = get_user_model().objects.filter(phone=phone).first() if phone else None
    if user is None:
        return None
    candidates = WithdrawRequest.objects.filter(user=user, phone=phone, status=WithdrawRequest.PENDING).order_by("id")
    if request is not None:
        candidates = candidates.filter(pk=request.pk)
    for req in candidates:
        if Decimal(req.payout_kes) != callback.amount:  # compared here: an integer column would quietly round 40.50 to 40
            continue
        if callback.transaction_at and callback.transaction_at < req.created.replace(second=0, microsecond=0):  # SMS times have no seconds
            continue
        if decide_withdraw(req.pk, True, callback):
            return WithdrawRequest.objects.get(pk=req.pk)
    return None


def apply_callback(cb):
    """Every new M-Pesa SMS goes through here: money in may credit a deposit, money out may complete a withdrawal."""
    return credit_buy_for_callback(cb) if cb.direction == MpesaSendMoneyCallback.IN else complete_withdrawal(cb)

