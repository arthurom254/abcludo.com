"""Deposits confirmed by the M-Pesa SMS callback, withdrawals held in their own account and completed by the
outgoing SMS, the terms endpoint. SMS text follows the real messages (see SENT / RECEIVED below)."""
import itertools
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import Client, SimpleTestCase, TransactionTestCase, override_settings
from django.utils import timezone

from phone_inbox.models import Message

from . import services
from .models import Account, BuyRequest, Entry, MpesaSendMoneyCallback, WithdrawRequest
from .parsing import NAIROBI, NotAReceiptError, parse_mpesa
from .tests import in_threads

User = get_user_model()

# real messages, copied from the phone
SENT = ("UG8H4ANW88 Confirmed. Ksh40.00 sent to DENNIS  SALAM 0794148620 on 8/7/26 at 9:06 AM. New M-PESA balance is Ksh253.87. "
        "Transaction cost, Ksh0.00.  Amount you can transact within the day is 499,910.00. Download My OneApp on https://saf.cx/lPKcC")
RECEIVED = ("UG3D09QUMO Confirmed.You have received Ksh60.00 from lewnida  nyadimo 0742***882 on 3/7/26 at 10:01 AM  "
            "New M-PESA balance is Ksh403.87. Download My OneApp on https://saf.cx/lPKcC")

_codes = itertools.count(1)


def code():
    return f"TST{next(_codes):07d}"


def stamp(when=None):
    d = (when or timezone.now()).astimezone(NAIROBI)
    return f"on {d.day}/{d.month}/{d:%y} at {d.hour % 12 or 12}:{d:%M} {d:%p}"


def received(txn, amount, phone="0742***882", name="lewnida  nyadimo", when=None):
    return (f"{txn} Confirmed.You have received Ksh{amount:.2f} from {name} {phone} {stamp(when)}  "
            f"New M-PESA balance is Ksh{amount + 343.87:.2f}. Download My OneApp on https://saf.cx/lPKcC")


def sent(txn, amount, phone, name="DENNIS  SALAM", when=None):
    return (f"{txn} Confirmed. Ksh{amount:.2f} sent to {name} {phone} {stamp(when)}. New M-PESA balance is Ksh253.87. "
            "Transaction cost, Ksh0.00.  Amount you can transact within the day is 499,910.00. Download My OneApp on https://saf.cx/lPKcC")


def sms(text, sender="MPESA"):
    return Message.objects.create(sender=sender, body=text)  # the post_save signal parses it, like the phone's webhook does


class ParsingTests(SimpleTestCase):
    def test_real_sent_message(self):
        data, grok = parse_mpesa(SENT)
        self.assertFalse(grok)  # the regex read it, no LLM call
        self.assertEqual((data["direction"], data["transaction_id"], data["amount"], data["balance"], data["name"], data["phone_number"]),
                         ("out", "UG8H4ANW88", Decimal("40.00"), Decimal("253.87"), "DENNIS SALAM", "0794148620"))
        self.assertEqual(data["transaction_at"].isoformat(), "2026-07-08T09:06:00+03:00")  # 8/7/26 is d/m/yy

    def test_real_received_message_with_masked_number(self):
        data, grok = parse_mpesa(RECEIVED)
        self.assertFalse(grok)
        self.assertEqual((data["direction"], data["transaction_id"], data["amount"], data["name"], data["phone_number"]),
                         ("in", "UG3D09QUMO", Decimal("60.00"), "lewnida nyadimo", "0742***882"))

    def test_sending_everything_we_have_left_is_still_valid(self):
        data, _ = parse_mpesa(SENT.replace("Ksh253.87", "Ksh0.00"))  # only received money has to fit inside the new balance
        self.assertEqual(data["balance"], Decimal("0.00"))

    def test_paybill_and_other_messages_are_ignored_without_asking_the_llm(self):
        for text in ("UG1234ABCD Confirmed. Ksh500.00 sent to KPLC PREPAID for account 12345 on 8/7/26 at 9:06 AM. New M-PESA balance is Ksh10.00.",
                     "UG1234ABCE Confirmed. Ksh500.00 paid to SHOP. on 8/7/26 at 9:06 AM.", "Your M-PESA balance is Ksh10.00"):
            with self.assertRaises(NotAReceiptError):
                parse_mpesa(text)


@override_settings(COIN_PRICE_KES=10, WITHDRAW={"MIN": 10, "MAX": 500, "DAILY_MAX": 600, "MAX_PENDING": 2, "FEE_PERCENT": 5, "FEE_MIN": 1})
class Base(TransactionTestCase):
    def setUp(self):
        self.ann = User.objects.create_user("254742123882", "secret1", nickname="Ann")  # masks to 0742***882
        self.bob = User.objects.create_user("254742999881", "secret1", nickname="Bob")  # masks to 0742***881
        self.client = Client()
        self.client.force_login(self.ann)

    def fund(self, user, coins):
        services.post(f"seed:{user.pk}:{next(_codes)}", "signup", {"mint": -coins, f"user:{user.pk}": coins})

    def bal(self, user):
        return services.balance(f"user:{user.pk}")

    def held(self, user):
        return services.balance(f"withdraw:{user.pk}")

    def api(self, path, data=None, client=None):
        client = client or self.client
        if data is None:
            return client.get(f"/api/{path}")
        return client.post(f"/api/{path}", data, content_type="application/json")

    def buy(self, coins, user=None):
        return services.request_buy(user or self.ann, coins)

    def assertBooksBalance(self):
        for account in Account.objects.all():
            posted = Entry.objects.filter(account=account, tx__status="posted").aggregate(s=Sum("amount"))["s"] or 0
            self.assertEqual(account.balance, posted, account.code)
        self.assertEqual(Account.objects.aggregate(s=Sum("balance"))["s"], 0)


class DepositByCodeTests(Base):
    def test_code_after_the_sms_credits_the_coins_at_once(self):
        req, txn = self.buy(6), code()
        sms(received(txn, 60))  # 6 coins at Ksh10
        r = self.api("buy/confirm", {"id": req.pk, "transactionId": txn.lower()})  # case does not matter
        self.assertEqual((r.status_code, r.json()["request"]["status"], r.json()["request"]["transactionId"]), (200, "completed", txn))
        self.assertEqual(self.bal(self.ann), 6)
        req.refresh_from_db()
        self.assertEqual(req.callback.transaction_id, txn)
        self.assertBooksBalance()

    def test_code_before_the_sms_waits_then_credits_when_the_sms_arrives(self):
        req, txn = self.buy(6), code()
        r = self.api("buy/confirm", {"id": req.pk, "transactionId": txn})
        self.assertEqual((r.status_code, r.json()["request"]["status"]), (200, "pending"))
        self.assertEqual(self.bal(self.ann), 0)
        sms(received(txn, 60))
        self.assertEqual(self.bal(self.ann), 6)
        req.refresh_from_db()
        self.assertEqual(req.status, "completed")

    def test_someone_elses_code_is_refused(self):
        req, txn = self.buy(6, self.bob), code()
        sms(received(txn, 60))  # paid from 0742***882, which is Ann's number
        self.client.force_login(self.bob)
        r = self.api("buy/confirm", {"id": req.pk, "transactionId": txn})
        self.assertEqual(r.status_code, 400)
        self.assertIn("registered phone number", r.json()["error"])
        self.assertEqual((self.bal(self.bob), BuyRequest.objects.get().status), (0, "pending"))

    def test_typing_a_code_first_does_not_steal_it(self):
        """Bob types Ann's code before the SMS arrives. When it arrives only Ann's request can take it."""
        theirs, mine, txn = self.buy(6, self.bob), self.buy(6), code()  # Bob's request is the older one: it is tried first
        services.confirm_buy(self.bob, theirs.pk, txn)
        services.confirm_buy(self.ann, mine.pk, txn)
        sms(received(txn, 60))
        self.assertEqual((self.bal(self.ann), self.bal(self.bob)), (6, 0))
        theirs.refresh_from_db()
        self.assertEqual(theirs.status, "pending")

    def test_a_payment_credits_once_even_across_two_requests(self):
        a, b, txn = self.buy(6), self.buy(6), code()
        sms(received(txn, 60))
        self.assertEqual(self.api("buy/confirm", {"id": a.pk, "transactionId": txn}).status_code, 200)
        r = self.api("buy/confirm", {"id": b.pk, "transactionId": txn})
        self.assertEqual((r.status_code, r.json()["error"]), (400, "That code has already been used."))
        self.assertEqual(self.bal(self.ann), 6)

    def test_wrong_amount_is_refused_and_nothing_is_credited(self):
        req, txn = self.buy(6), code()
        sms(received(txn, 50))
        r = self.api("buy/confirm", {"id": req.pk, "transactionId": txn})
        self.assertEqual((r.status_code, r.json()["error"]), (400, "That payment was Ksh 50 but this request is for Ksh 60."))
        self.assertEqual(self.bal(self.ann), 0)

    def test_money_we_sent_is_not_a_deposit(self):
        req, txn = self.buy(4), code()
        sms(sent(txn, 40, "0742123882"))  # even if it was sent to Ann's own number
        self.assertEqual(self.api("buy/confirm", {"id": req.pk, "transactionId": txn}).status_code, 400)
        self.assertEqual(self.bal(self.ann), 0)

    def test_bad_input_and_access(self):
        req = self.buy(6)
        for bad in (None, "", "SHORT", "has space!!", "TOOLONGCODE1"):
            self.assertEqual(self.api("buy/confirm", {"id": req.pk, "transactionId": bad}).status_code, 400, bad)
        self.assertEqual(self.api("buy/confirm", {"id": 9999, "transactionId": code()}).status_code, 400)
        self.assertEqual(self.api("buy/confirm", {"id": "1; drop", "transactionId": code()}).status_code, 400)
        self.assertEqual(self.api("buy/confirm", {"id": req.pk, "transactionId": code()}, client=Client()).status_code, 401)
        self.assertEqual(Client(enforce_csrf_checks=True).post("/api/buy/confirm", {}, content_type="application/json").status_code, 403)
        self.assertEqual(self.api("buy").json()["requests"][0]["priceKes"], 60)

    def test_race_one_payment_credits_once(self):
        reqs = [self.buy(6) for _ in range(3)]  # the pending cap is 3
        txn = code()
        sms(received(txn, 60))
        results = in_threads(3, lambda i: services.confirm_buy(self.ann, reqs[i].pk, txn))
        self.assertEqual(sum(isinstance(r, BuyRequest) for r in results), 1, results)
        self.assertEqual(self.bal(self.ann), 6)
        self.assertBooksBalance()


class WithdrawTests(Base):
    def setUp(self):
        super().setUp()
        self.fund(self.ann, 100)

    def test_request_moves_the_coins_into_the_awaiting_account(self):
        r = self.api("withdraw", {"coins": 50})
        self.assertEqual(r.status_code, 201)
        w = WithdrawRequest.objects.get()
        self.assertEqual((w.coins, w.fee, w.payout_kes, w.status, w.phone), (50, 3, 470, "pending", "254742123882"))  # 5% of 50 = 2.5 -> 3
        self.assertEqual((self.bal(self.ann), self.held(self.ann)), (50, 50))
        body = r.json()
        self.assertEqual((body["available"], body["awaiting"], body["requests"][0]["payoutKes"]), (50, 50, 470))
        self.assertEqual(self.api("me").json()["user"]["awaiting"], 50)
        self.assertBooksBalance()

    def test_awaiting_coins_cannot_be_used_or_withdrawn_again(self):
        services.request_withdraw(self.ann, 60)
        with self.assertRaises(services.InsufficientFunds):  # a stake of 41 > the 40 left
            services.post("stake:x", "stake", {f"user:{self.ann.pk}": -41, "escrow:x": 41})
        with self.assertRaises(services.WithdrawRefused):
            services.request_withdraw(self.ann, 41)
        self.assertEqual((self.bal(self.ann), self.held(self.ann)), (40, 60))

    def test_limits_come_from_settings(self):
        self.fund(self.ann, 2000)
        for coins, text in ((None, "Enter how many"), (0, "Enter how many"), (-5, "Enter how many"), (True, "Enter how many"), ("20", "Enter how many"), (2.5, "Enter how many"),
                            (9, "minimum withdrawal is 10"), (501, "most you can withdraw at once is 500")):
            with self.assertRaisesMessage(services.WithdrawRefused, text):
                services.request_withdraw(self.ann, coins)
        self.assertEqual(WithdrawRequest.objects.count(), 0)
        with override_settings(WITHDRAW={**self.settings_withdraw(), "MIN": 50, "MAX": 60}):
            with self.assertRaisesMessage(services.WithdrawRefused, "minimum withdrawal is 50"):
                services.request_withdraw(self.ann, 49)
            services.request_withdraw(self.ann, 50)

    @staticmethod
    def settings_withdraw():
        from django.conf import settings
        return dict(settings.WITHDRAW)

    def test_pending_cap_and_daily_limit(self):
        self.fund(self.ann, 2000)
        services.request_withdraw(self.ann, 400)
        services.request_withdraw(self.ann, 100)
        with self.assertRaisesMessage(services.WithdrawRefused, "already have 2 withdrawals awaiting"):
            services.request_withdraw(self.ann, 10)
        w = WithdrawRequest.objects.order_by("id").first()
        services.decide_withdraw(w.pk, True)  # paid: still counts toward today's 600, 500 used
        with self.assertRaisesMessage(services.WithdrawRefused, "can request 100 more"):
            services.request_withdraw(self.ann, 101)
        services.request_withdraw(self.ann, 100)

    def test_a_returned_withdrawal_does_not_use_up_the_daily_limit(self):
        self.fund(self.ann, 1000)
        w = services.request_withdraw(self.ann, 500)
        services.decide_withdraw(w.pk, False)
        services.request_withdraw(self.ann, 500)

    def test_fee_is_rounded_up_with_a_floor(self):
        self.assertEqual([services.withdraw_fee(c) for c in (10, 20, 21, 100)], [1, 1, 2, 5])
        with override_settings(WITHDRAW={**self.settings_withdraw(), "FEE_PERCENT": 2.5, "FEE_MIN": 0}):
            self.assertEqual([services.withdraw_fee(c) for c in (10, 40, 41)], [1, 1, 2])  # 0.25 -> 1, 1.0 -> 1, 1.025 -> 2

    def test_a_fee_that_eats_the_whole_amount_is_refused(self):
        with override_settings(WITHDRAW={**self.settings_withdraw(), "MIN": 1, "FEE_MIN": 10}):
            with self.assertRaisesMessage(services.WithdrawRefused, "too small to cover"):
                services.request_withdraw(self.ann, 10)

    def test_the_sent_sms_completes_the_withdrawal_and_pays_out(self):
        w = services.request_withdraw(self.ann, 50)  # pays 47 coins = Ksh470, fee 3
        txn = code()
        sms(sent(txn, 470, "0742123882"))
        w.refresh_from_db()
        self.assertEqual((w.status, w.callback.transaction_id, w.callback.direction), ("completed", txn, "out"))
        self.assertEqual((self.bal(self.ann), self.held(self.ann)), (50, 0))
        self.assertEqual((services.balance("mint"), services.balance("house")), (-100 + 47, 3))  # 47 coins left the platform, 3 are the fee
        self.assertBooksBalance()

    def test_complete_withdrawal_only_matches_the_right_phone_user_and_amount(self):
        w = services.request_withdraw(self.ann, 50)
        service_phone = "0742123882"
        cases = {
            "another player's phone": sent(code(), 470, "0742999881"),
            "unregistered phone": sent(code(), 470, "0700000000"),
            "masked phone": sent(code(), 470, "0742***882"),
            "wrong amount": sent(code(), 460, service_phone),
            "cents": sent(code(), 470.5, service_phone),
            "older than the request": sent(code(), 470, service_phone, when=timezone.now() - timedelta(days=1)),
            "money received, not sent": received(code(), 470, "0742***882"),
        }
        for label, text in cases.items():
            sms(text)
            w.refresh_from_db()
            self.assertEqual((w.status, w.callback_id), ("pending", None), label)
        self.assertEqual(self.held(self.ann), 50)
        # and the real one still works afterwards
        sms(sent(code(), 470, service_phone))
        w.refresh_from_db()
        self.assertEqual(w.status, "completed")

    def test_one_sms_completes_one_withdrawal(self):
        self.fund(self.ann, 100)
        a, b = services.request_withdraw(self.ann, 50), services.request_withdraw(self.ann, 50)
        cb_txn = code()
        sms(sent(cb_txn, 470, "0742123882"))
        a.refresh_from_db(), b.refresh_from_db()
        self.assertEqual((a.status, b.status), ("completed", "pending"))  # oldest first
        cb = MpesaSendMoneyCallback.objects.get(transaction_id=cb_txn)
        self.assertIsNone(services.complete_withdrawal(cb))  # replaying the callback changes nothing
        self.assertEqual(self.held(self.ann), 50)
        sms(sent(code(), 470, "0742123882"))
        b.refresh_from_db()
        self.assertEqual(b.status, "completed")

    def test_complete_withdrawal_for_a_chosen_request(self):
        self.fund(self.ann, 100)
        a, b = services.request_withdraw(self.ann, 50), services.request_withdraw(self.ann, 50)
        cb = MpesaSendMoneyCallback.objects.create(
            message=sms("unrelated"), transaction_id=code(), direction="out", amount=Decimal("470.00"), balance=Decimal("1"),
            name="X", phone_number="0742123882", transaction_at=timezone.now())
        self.assertEqual(services.complete_withdrawal(cb, request=b).pk, b.pk)
        a.refresh_from_db()
        self.assertEqual(a.status, "pending")

    def test_return_gives_every_coin_back_and_no_fee(self):
        w = services.request_withdraw(self.ann, 50)
        self.assertTrue(services.decide_withdraw(w.pk, False))
        self.assertFalse(services.decide_withdraw(w.pk, True))  # decided: cannot be paid afterwards
        self.assertEqual((self.bal(self.ann), self.held(self.ann), services.balance("house")), (100, 0, 0))
        self.assertBooksBalance()

    def test_a_decided_withdrawal_ignores_a_late_sms(self):
        w = services.request_withdraw(self.ann, 50)
        services.decide_withdraw(w.pk, False)
        sms(sent(code(), 470, "0742123882"))
        w.refresh_from_db()
        self.assertEqual((w.status, services.balance("mint")), ("rejected", -100))

    def test_race_approve_and_return_decide_once(self):
        w = services.request_withdraw(self.ann, 50)
        results = in_threads(8, lambda i: services.decide_withdraw(w.pk, i % 2 == 0))
        self.assertEqual(sum(r is True for r in results), 1, results)
        self.assertEqual(self.held(self.ann), 0)
        self.assertIn(self.bal(self.ann), (100, 50))  # 100 if it was returned, 50 if it was paid
        self.assertBooksBalance()

    def test_race_the_same_coins_cannot_be_withdrawn_twice(self):
        self.fund(self.ann, 400)  # 500 coins in all
        with override_settings(WITHDRAW={**self.settings_withdraw(), "DAILY_MAX": 10**6, "MAX_PENDING": 10}):  # only the funds guard is left
            results = in_threads(5, lambda i: services.request_withdraw(self.ann, 500))
        self.assertEqual(sum(isinstance(r, WithdrawRequest) for r in results), 1, results)
        self.assertEqual((self.bal(self.ann), self.held(self.ann)), (0, 500))
        self.assertBooksBalance()

    def test_endpoint_errors_auth_and_isolation(self):
        self.assertEqual(self.api("withdraw", {"coins": 5}).status_code, 400)
        self.assertEqual(self.api("withdraw", {"coins": 500}).json()["error"], "You don't have that many coins.")
        self.assertEqual(self.api("withdraw", {"coins": 20}, client=Client()).status_code, 401)
        self.assertEqual(Client().get("/api/withdraw").status_code, 401)
        self.assertEqual(Client(enforce_csrf_checks=True).post("/api/withdraw", {}, content_type="application/json").status_code, 403)
        self.api("withdraw", {"coins": 20})
        bob = Client()
        bob.force_login(self.bob)
        self.assertEqual(bob.get("/api/withdraw").json()["requests"], [])

    def test_admin_actions(self):
        w1, w2 = services.request_withdraw(self.ann, 20), services.request_withdraw(self.ann, 20)
        # a normal player cannot reach the admin
        self.assertEqual(self.client.post("/admin/ledger/withdrawrequest/", {"action": "paid", "_selected_action": [w1.pk]}).status_code, 302)
        boss = Client()
        boss.force_login(User.objects.create_user("254700000009", "secret1", nickname="Root", is_staff=True, is_superuser=True))
        boss.post("/admin/ledger/withdrawrequest/", {"action": "paid", "_selected_action": [w1.pk]})
        boss.post("/admin/ledger/withdrawrequest/", {"action": "return_coins", "_selected_action": [w2.pk]})
        w1.refresh_from_db(), w2.refresh_from_db()
        self.assertEqual((w1.status, w2.status), ("completed", "rejected"))
        self.assertEqual((self.bal(self.ann), self.held(self.ann)), (80, 0))
        self.assertEqual(boss.get("/admin/ledger/withdrawrequest/").status_code, 200)
        self.assertEqual(boss.get("/admin/ledger/mpesasendmoneycallback/").status_code, 200)


class TermsTests(Base):
    def test_terms_are_public_and_straight_from_settings(self):
        d = Client().get("/api/terms").json()
        self.assertEqual(d["withdraw"], {"min": 10, "max": 500, "dailyMax": 600, "maxPending": 2, "feePercent": 5.0, "feeMin": 1})
        self.assertEqual(d["coinPriceKes"], 10)
        with override_settings(COIN_PRICE_KES=1, WITHDRAW={"MIN": 25, "MAX": 90, "DAILY_MAX": 100, "MAX_PENDING": 1, "FEE_PERCENT": 2.5, "FEE_MIN": 2}):
            d = Client().get("/api/terms").json()
            self.assertEqual((d["withdraw"]["min"], d["withdraw"]["feePercent"], d["withdraw"]["feeMin"], d["coinPriceKes"]), (25, 2.5, 2, 1))
