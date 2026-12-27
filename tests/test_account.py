import base64
import json
import threading
import time
import unittest
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen
from unittest.mock import patch

from nukemcp import account


def encode(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


class AccountTests(unittest.TestCase):
    def test_browser_callback(self):
        def visit(url):
            query = parse_qs(urlsplit(url).query)
            self.assertEqual(query["client_id"], ["dynamic_agent_client"])
            self.assertEqual(query["code_challenge_method"], ["S256"])
            callback = query["redirect_uri"][0] + "?" + urlencode(dict(
                state=query["state"][0], code="demo", client_id="issued"))
            def browser():
                with urlopen(callback, timeout=3) as response:
                    response.read()
            threading.Thread(target=browser, daemon=True).start()

        with patch.object(account, "identity", return_value="alice"), patch.object(
                account, "request", return_value=dict(id_token="demo", access_token="access",
                                                     scope=account.SCOPE)) as api:
            deadline = time.monotonic() + 8
            registration, token = account.authorize("host", {}, visit, lambda: time.monotonic() > deadline)
            self.assertEqual(token.current(), "access")
            self.assertEqual(registration["client"], "issued")
            self.assertEqual(api.call_args.kwargs["form"]["client_id"], "issued")

    def test_exchange_error(self):
        with patch.object(account, "HTTPSConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 400
            response.read.return_value = b'{"error":"invalid_grant","error_description":"private"}'
            with self.assertRaisesRegex(RuntimeError, "token exchange / HTTP 400 invalid_grant") as exc:
                account.request(account.AUTH, "/api/accounts/oauth/token", form={"code":"private"})
            self.assertNotIn("private", str(exc.exception))

    def test_cancel(self):
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            account.authorize("host", {}, lambda url: None, lambda: True)

    def test_signed_identity(self):
        try:
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.asymmetric import rsa, padding
        except ImportError:
            self.skipTest("Optional cryptography test fixture")
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        head = encode(json.dumps(dict(kid="test", alg="RS256")).encode())
        body = encode(json.dumps(dict(iss="https://auth.openai.com", aud="client", exp=time.time()+60,
                                      sub="alice", nonce="nonce")).encode())
        signed = head + "." + body
        signature = key.sign(signed.encode(), padding.PKCS1v15(), hashes.SHA256())
        jwk = dict(kid="test", kty="RSA", e="AQAB",
                   n=encode(key.public_key().public_numbers().n.to_bytes(256, "big")))
        with patch.object(account, "request", return_value={"keys":[jwk]}):
            token = signed + "." + encode(signature)
            self.assertEqual(account.identity(token, "client", "nonce"), "alice")
            with self.assertRaises(RuntimeError):
                account.identity(token, "client", "different")

    def test_stream(self):
        data = {"type": "response.completed", "response": {
            "output": [{"content": [{"type": "output_text", "text": "Hello"}]}],
            "usage": {"total_tokens": 24}}}
        with patch.object(account, "HTTPSConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 200
            response.__iter__.return_value = [b"data: " + json.dumps(data).encode()]
            result = account.answer("demo", "model", [{"content": "Nuke"}, {"content":"Hi"}])
            self.assertEqual(result, ("Hello", 24))
            payload = json.loads(conn.return_value.request.call_args.args[2])
            self.assertTrue(payload["stream"])
            self.assertFalse(payload["store"])
