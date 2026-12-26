import os
import unittest
import time
from unittest.mock import patch, Mock

try:
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from starlette.testclient import TestClient
    from nukemcp.http_transport import application
except ImportError:
    application = None


@unittest.skipUnless(application, "http extra required")
class HttpTests(unittest.TestCase):
    @patch.dict(os.environ, NUKEMCP_ISSUER="https://issuer.example.org",
                NUKEMCP_RESOURCE="https://nuke.example.org/mcp",
                NUKEMCP_JWKS="https://issuer.example.org/keys")
    def test_authenticated_http(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        claims = dict(exp=int(time.time())+300, aud="https://nuke.example.org/mcp",
                      iss="https://issuer.example.org", sub="test", client_id="test", scope="nuke.read")
        headers = {"Accept":"application/json, text/event-stream", "Origin":"https://nuke.example.org"}
        request = dict(jsonrpc="2.0", method="tools/list", params={}, id=1)
        with patch.object(jwt.PyJWKClient, "get_signing_key_from_jwt", return_value=Mock(key=key.public_key())), \
             TestClient(application(8765), base_url="https://nuke.example.org") as client:
            self.assertEqual(client.post("/mcp", json=request, headers=headers).status_code, 401)
            def send(**changes):
                token = jwt.encode(dict(claims, **changes), key, algorithm="RS256")
                return client.post("/mcp", json=request, headers=dict(headers, Authorization="Bearer " + token))
            self.assertEqual(send(aud="other").status_code, 401)
            self.assertEqual(send(exp=1).status_code, 401)
            self.assertEqual(send(scope="other").status_code, 403)
            ok = send()
            self.assertEqual(ok.status_code, 200, ok.text)
            names = {tool["name"] for tool in ok.json()["result"]["tools"]}
            self.assertIn("node_list", names)
            self.assertNotIn("node_create", names)
            headers["Origin"] = "https://untrusted.example.org"
            self.assertGreaterEqual(send().status_code, 400)

