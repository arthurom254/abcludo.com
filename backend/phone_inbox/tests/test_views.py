import json

from django.core.checks import run_checks
from django.test import TestCase, override_settings

from phone_inbox.models import Heartbeat, Message
from phone_inbox.security import sign
from phone_inbox.signals import message_received

SECRET = "test-secret"
# These tests exercise the app on its own: they must not depend on where the project mounts it
# (/api/phone/254/) or on the project's real secret / heartbeat settings.
isolated = override_settings(ROOT_URLCONF="phone_inbox.tests.urls", PHONE_INBOX={"SECRET": SECRET})
SMS = {"from": "CRASHGAME", "text": "Round 5 crashed at 2.31x",
       "sentStamp": "1760000000000", "receivedStamp": 1760000001000, "sim": "sim1"}


class ClientMixin:
    def send(self, payload, *, path="/phone/", secret=SECRET, signature=None, raw=None):
        body = raw if raw is not None else json.dumps(payload).encode()
        headers = {} if secret is None else {"X-Signature": signature or sign(secret, body)}
        return self.client.post(path, data=body, content_type="application/json", headers=headers)


@isolated
class ReceiveTests(ClientMixin, TestCase):
    def test_created_on_base_and_sms_paths(self):
        for path, sms in (("/phone/", SMS), ("/phone/sms/", {**SMS, "text": "other"})):
            res = self.send(sms, path=path)
            self.assertEqual((res.status_code, res.json()["status"]), (201, "created"))
        self.assertEqual(Message.objects.count(), 2)

    def test_fields_are_stored(self):
        self.send(SMS)
        msg = Message.objects.get()
        self.assertEqual((msg.sender, msg.body, msg.sim), ("CRASHGAME", SMS["text"], "sim1"))
        self.assertEqual(msg.received_at.timestamp(), 1760000001)
        self.assertEqual(msg.sent_at.timestamp(), 1760000000)

    def test_duplicate_returns_200_by_default(self):
        self.send(SMS)
        res = self.send({**SMS, "receivedStamp": 5})
        self.assertEqual((res.status_code, res.json()["status"]), (200, "duplicate"))
        self.assertEqual(Message.objects.count(), 1)

    @override_settings(PHONE_INBOX={"SECRET": SECRET, "DUPLICATE_STATUS": 409})
    def test_duplicate_status_is_configurable(self):
        self.send(SMS)
        self.assertEqual(self.send(SMS).status_code, 409)

    def test_same_text_other_sender_is_not_duplicate(self):
        self.send(SMS)
        self.assertEqual(self.send({**SMS, "from": "OTHER"}).status_code, 201)

    def test_bad_signature_is_401_and_nothing_stored(self):
        for kwargs in ({"secret": None}, {"signature": "deadbeef"}, {"secret": "wrong"}):
            self.assertEqual(self.send(SMS, **kwargs).status_code, 401)
        self.assertEqual(Message.objects.count(), 0)

    def test_signature_covers_exact_body(self):
        body = json.dumps(SMS).encode()
        tampered = body.replace(b"crashed", b"CRASHED")
        res = self.send(None, raw=tampered, signature=sign(SECRET, body))
        self.assertEqual(res.status_code, 401)

    def test_invalid_payloads_are_400(self):
        for raw in (b"not json", b"[]", b'{"from":"A"}', b'{"text":"x"}',
                    json.dumps({"from": "A" * 65, "text": "x"}).encode()):
            self.assertEqual(self.send(None, raw=raw).status_code, 400, raw)

    def test_unreplaced_placeholder_stamps_are_tolerated(self):
        res = self.send({**SMS, "sentStamp": "%sentStamp%", "receivedStamp": None})
        self.assertEqual(res.status_code, 201)
        self.assertIsNone(Message.objects.get().sent_at)

    def test_get_is_405(self):
        self.assertEqual(self.client.get("/phone/").status_code, 405)

    @override_settings(PHONE_INBOX={"SECRET": SECRET, "MAX_BODY_BYTES": 50})
    def test_too_large_is_413(self):
        self.assertEqual(self.send(SMS).status_code, 413)

    def test_unknown_path_is_404(self):
        self.assertEqual(self.send(SMS, path="/phone/nope/").status_code, 404)

    def test_unicode_message(self):
        self.assertEqual(self.send({**SMS, "text": "Ushindi 🎉 \"quoted\"\nline2"}).status_code, 201)


@isolated
class SignalTests(ClientMixin, TestCase):
    def test_signal_fires_once_for_new_message_only(self):
        seen = []
        receiver = lambda sender, message, **kw: seen.append(message.body)  # noqa: E731
        message_received.connect(receiver)
        self.addCleanup(message_received.disconnect, receiver)
        with self.captureOnCommitCallbacks(execute=True):
            self.send(SMS)
            self.send(SMS)
        self.assertEqual(seen, [SMS["text"]])

    def test_failing_receiver_does_not_break_response(self):
        def boom(**kwargs):
            raise RuntimeError("automation bug")
        message_received.connect(boom)
        self.addCleanup(message_received.disconnect, boom)
        with self.assertLogs("phone_inbox", "ERROR"), self.captureOnCommitCallbacks(execute=True):
            res = self.send(SMS)
        self.assertEqual(res.status_code, 201)


@isolated
class HeartbeatTests(ClientMixin, TestCase):
    def test_signed_heartbeat_updates_single_row(self):
        for _ in range(2):
            res = self.send({"battery": 80}, path="/phone/heartbeat/")
            self.assertEqual(res.status_code, 200)
        self.assertEqual(Heartbeat.objects.count(), 1)
        self.assertIn("battery", Heartbeat.objects.get().payload)

    def test_unsigned_heartbeat_rejected_by_default(self):
        self.assertEqual(self.send({}, path="/phone/heartbeat/", secret=None).status_code, 401)
        self.assertEqual(Heartbeat.objects.count(), 0)

    @override_settings(PHONE_INBOX={"SECRET": SECRET, "HEARTBEAT_REQUIRES_SIGNATURE": False})
    def test_unsigned_heartbeat_allowed_when_configured(self):
        self.assertEqual(self.send({}, path="/phone/heartbeat/", secret=None).status_code, 200)

    def test_empty_body_heartbeat_with_valid_signature(self):
        res = self.send(None, path="/phone/heartbeat/", raw=b"")
        self.assertEqual(res.status_code, 200)


@isolated
class CheckTests(TestCase):
    def ids(self):
        return {c.id for c in run_checks()}

    @override_settings(PHONE_INBOX={})
    def test_missing_secret_is_an_error(self):
        self.assertIn("phone_inbox.E001", self.ids())

    @override_settings(PHONE_INBOX={"SECRET": "x", "DUPLICATE_STATUS": 409, "TYPO": 1})
    def test_warnings(self):
        self.assertTrue({"phone_inbox.W001", "phone_inbox.W002"} <= self.ids())

    def test_valid_config_is_clean(self):
        self.assertFalse({i for i in self.ids() if i.startswith("phone_inbox")})
