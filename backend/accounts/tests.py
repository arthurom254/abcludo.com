from django.test import Client, TestCase, override_settings

from ledger import services

from .models import User
from .phone import mask, normalize, same_phone


class PhoneTests(TestCase):
    def test_kenyan_formats_normalise(self):
        for raw in ("0712 345 678", "+254712345678", "254712345678", "0112345678"):
            self.assertRegex(normalize(raw), r"^254[17]\d{8}$")
        for raw in ("", None, "12345", "0212345678", "+1555123456"):
            self.assertIsNone(normalize(raw))

    def test_mask_is_the_way_mpesa_hides_a_number(self):
        for raw in ("0742123882", "+254 742 123 882", "254742123882", "0742***882"):
            self.assertEqual(mask(raw), "0742***882")
        self.assertEqual(mask("0112345678"), "0112***678")
        for raw in ("", None, "12345", "0212345678", "0742**882"):
            self.assertIsNone(mask(raw))

    def test_same_phone_compares_masked_numbers_by_mask_and_full_numbers_exactly(self):
        me = "254742123882"
        self.assertTrue(same_phone(me, "0742***882"))
        self.assertTrue(same_phone(me, "0742123882"))
        self.assertFalse(same_phone(me, "0742***881"))  # last three differ
        self.assertFalse(same_phone(me, "0743***882"))  # first four differ
        self.assertFalse(same_phone(me, "0742123883"))  # a full number must match all of it
        self.assertFalse(same_phone(me, None))
        self.assertFalse(same_phone(None, "0742***882"))


@override_settings(SIGNUP_COINS=10)
class AuthTests(TestCase):
    def call(self, path, data, client=None):
        client = client or Client(enforce_csrf_checks=True)
        client.get("/api/me")
        return client, client.post(path, data, content_type="application/json", headers={"X-CSRFToken": client.cookies["csrftoken"].value})

    def test_register_gives_free_coins_logs_in_and_keeps_the_cookie_session(self):
        client, r = self.call("/api/register", {"phone": "0712345678", "password": "secret1", "nickname": "Ann"})
        self.assertEqual((r.status_code, r.json()["user"]["coins"]), (201, 10))
        self.assertEqual(client.get("/api/me").json()["user"]["nickname"], "Ann")
        self.assertTrue(client.cookies["sessionid"]["httponly"])

    def test_duplicate_phone_and_weak_password_are_refused(self):
        self.call("/api/register", {"phone": "0712345678", "password": "secret1", "nickname": "Ann"})
        self.assertEqual(self.call("/api/register", {"phone": "+254712345678", "password": "secret1", "nickname": "X"})[1].status_code, 409)
        self.assertEqual(self.call("/api/register", {"phone": "0722222222", "password": "123", "nickname": "X"})[1].status_code, 400)

    def test_login_works_and_locks_after_repeated_failures(self):
        User.objects.create_user("254712345678", "secret1", nickname="Ann")
        self.assertEqual(self.call("/api/login", {"phone": "0712345678", "password": "secret1"})[1].status_code, 200)
        codes = [self.call("/api/login", {"phone": "0712345678", "password": "nope"})[1].status_code for _ in range(6)]
        self.assertEqual(codes, [401] * 5 + [429])
        self.assertEqual(self.call("/api/login", {"phone": "0712345678", "password": "secret1"})[1].status_code, 429)

    def test_csrf_is_enforced_on_login(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post("/api/login", {}, content_type="application/json").status_code, 403)

    @override_settings(SIGNUP_COINS=0)
    def test_no_bonus_when_configured_to_zero(self):
        self.assertEqual(self.call("/api/register", {"phone": "0712345678", "password": "secret1", "nickname": "Ann"})[1].json()["user"]["coins"], 0)
