import threading
import time

from django.contrib.auth import get_user_model
from django.db import connection, connections
from django.db.models import Sum
from django.test import Client, TransactionTestCase, override_settings

from . import services
from .models import Account, BuyRequest, Entry, Transaction

User = get_user_model()


def in_threads(n, fn):
    """Run fn(i) in n threads released together; returns the results (or the exception raised)."""
    out, gate = [None] * n, threading.Barrier(n)

    def work(i):
        try:
            gate.wait()
            out[i] = fn(i)
        except Exception as e:  # noqa: BLE001
            out[i] = e
        finally:
            connections.close_all()

    threads = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return out


class LedgerTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user("254700000001", "secret1", nickname="Ann")
        services.post("seed", "signup", {"mint": -10, f"user:{self.user.pk}": 10})
        self.code = f"user:{self.user.pk}"

    def test_postings_must_balance_and_have_no_zero_legs(self):
        for moves in ({}, {"mint": -5, self.code: 4}, {"mint": 0, self.code: 0}):
            with self.assertRaises(ValueError):
                services.post("bad", "x", moves)
        self.assertEqual(services.balance(self.code), 10)

    def test_replaying_a_reference_changes_nothing(self):
        for _ in range(3):
            services.post("once", "x", {self.code: -3, "house": 3})
        self.assertEqual((services.balance(self.code), services.balance("house")), (7, 3))
        self.assertEqual(Transaction.objects.filter(ref="once").count(), 1)

    def test_overdraft_is_refused_and_leaves_no_partial_change(self):
        with self.assertRaises(services.InsufficientFunds):
            services.post("big", "x", {self.code: -11, "house": 11})
        self.assertEqual((services.balance(self.code), services.balance("house")), (10, 0))
        self.assertFalse(Transaction.objects.filter(ref="big").exists())

    def test_pending_moves_nothing_until_settled_and_settles_once(self):
        tx = services.post("p", "buy", {"mint": -5, self.code: 5}, pending=True)
        self.assertEqual(services.balance(self.code), 10)
        self.assertTrue(services.settle(tx.pk))
        self.assertFalse(services.settle(tx.pk))
        self.assertEqual(services.balance(self.code), 15)

    def test_race_many_settles_of_one_transaction_credit_once(self):
        tx = services.post("race", "buy", {"mint": -7, self.code: 7}, pending=True)
        results = in_threads(8, lambda i: services.settle(tx.pk))
        self.assertEqual([r for r in results if r is True].__len__(), 1, results)
        self.assertEqual(services.balance(self.code), 17)

    def test_race_a_single_coin_cannot_fund_two_stakes(self):
        poor = User.objects.create_user("254700000002", "secret1", nickname="Bo")
        services.post("one", "signup", {"mint": -1, f"user:{poor.pk}": 1})
        results = in_threads(6, lambda i: services.post(f"stake:{i}", "stake", {f"user:{poor.pk}": -1, f"escrow:{i}": 1}))
        self.assertEqual(sum(isinstance(r, Transaction) for r in results), 1, results)
        self.assertEqual(services.balance(f"user:{poor.pk}"), 0)

    def test_race_approve_and_reject_together_decide_once(self):
        req = services.request_buy(self.user, 5)
        results = in_threads(8, lambda i: services.decide_buy(req.pk, i % 2 == 0))
        self.assertEqual(sum(r is True for r in results), 1, results)
        req.refresh_from_db()
        credited = services.balance(self.code) - 10
        self.assertEqual(credited, 5 if req.status == "completed" else 0)

    def test_books_always_reconcile(self):
        for i in range(60):
            services.post(f"t{i}", "x", {self.code: -(i % 2), "house": i % 2} if i % 2 else {"mint": -1, self.code: 1})
        for account in Account.objects.all():
            posted = Entry.objects.filter(account=account, tx__status="posted").aggregate(s=Sum("amount"))["s"] or 0
            self.assertEqual(account.balance, posted, account.code)
        self.assertEqual(Account.objects.aggregate(s=Sum("balance"))["s"], 0)  # coins are only ever moved, never made

    def test_performance_postings_and_balance_reads(self):
        start = time.perf_counter()
        for i in range(300):
            services.post(f"perf{i}", "x", {"mint": -1, self.code: 1})
        self.assertLess(time.perf_counter() - start, 8)
        with self.assertNumQueries(1):
            services.balance(self.code)
        self.assertEqual(services.balance(self.code), 310)


class BuyTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user("254700000001", "secret1", nickname="Ann")
        self.other = User.objects.create_user("254700000002", "secret1", nickname="Bo")
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)

    def post(self, data, client=None):
        client = client or self.client
        client.get("/api/me")
        return client.post("/api/buy", data, content_type="application/json", headers={"X-CSRFToken": client.cookies["csrftoken"].value})

    def test_a_purchase_starts_pending_and_credits_only_when_an_admin_completes_it(self):
        response = self.post({"coins": 20})
        self.assertEqual((response.status_code, response.json()["requests"][0]["status"]), (201, "pending"))
        self.assertEqual(services.balance(f"user:{self.user.pk}"), 0)
        req = BuyRequest.objects.get()
        self.assertTrue(services.decide_buy(req.pk, True))
        self.assertFalse(services.decide_buy(req.pk, True))
        self.assertEqual((services.balance(f"user:{self.user.pk}"), services.balance("mint")), (20, -20))

    def test_bad_amounts_are_refused(self):
        for coins in (0, -5, 10**9, "20", 2.5, True, None):
            self.assertEqual(self.post({"coins": coins}).status_code, 400, coins)
        self.assertEqual(BuyRequest.objects.count(), 0)

    def test_pending_requests_are_capped(self):
        codes = [self.post({"coins": 1}).status_code for _ in range(5)]
        self.assertEqual(codes, [201, 201, 201, 400, 400])

    def test_you_only_see_your_own_requests_and_anonymous_is_refused(self):
        self.post({"coins": 5})
        other = Client()
        other.force_login(self.other)
        self.assertEqual(other.get("/api/buy").json()["requests"], [])
        self.assertEqual(Client().get("/api/buy").status_code, 401)

    def test_csrf_is_enforced(self):
        self.assertEqual(self.client.post("/api/buy", {"coins": 5}, content_type="application/json").status_code, 403)

    def test_only_staff_can_use_the_admin_action(self):
        admin_url = "/admin/ledger/buyrequest/"
        self.assertEqual(self.client.get(admin_url).status_code, 302)  # a normal player is sent to the admin login
        staff = User.objects.create_user("254700000009", "secret1", nickname="Root", is_staff=True, is_superuser=True)
        self.post({"coins": 5})
        req = BuyRequest.objects.get()
        boss = Client()
        boss.force_login(staff)
        boss.post(admin_url, {"action": "complete", "_selected_action": [req.pk]})
        self.assertEqual(services.balance(f"user:{self.user.pk}"), 5)
