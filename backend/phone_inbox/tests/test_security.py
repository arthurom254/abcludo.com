import subprocess

from django.test import SimpleTestCase

from phone_inbox.security import make_digest, sign, signature_is_valid


class SecurityTests(SimpleTestCase):
    def test_sign_matches_openssl(self):
        body = '{"from":"CRASHGAME","text":"hi"}'
        out = subprocess.run(
            ["openssl", "dgst", "-sha256", "-hmac", "s3cret", "-hex"],
            input=body.encode(), capture_output=True, check=True,
        ).stdout.decode().split()[-1]
        self.assertEqual(sign("s3cret", body.encode()), out)

    def test_valid_and_invalid_signatures(self):
        sig = sign("k", b"body")
        self.assertTrue(signature_is_valid(sig, b"body", "k"))
        self.assertTrue(signature_is_valid(sig.upper(), b"body", "k"))
        self.assertTrue(signature_is_valid(f"sha256={sig}", b"body", "k"))
        for bad in (None, "", "zz", "é", sig[:-1]):
            self.assertFalse(signature_is_valid(bad, b"body", "k"))
        self.assertFalse(signature_is_valid(sig, b"other", "k"))
        self.assertFalse(signature_is_valid(sig, b"body", ""))

    def test_digest_is_unambiguous(self):
        self.assertNotEqual(make_digest("ab", "c"), make_digest("a", "bc"))
