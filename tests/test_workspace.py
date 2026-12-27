import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from nukemcp.history import History
from nukemcp.providers import Catalog, complete, methods, stream_text
from nukemcp.session import Grant
from nukemcp import vault


class WorkspaceTests(unittest.TestCase):
    def test_store(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "db"
            item = dict(provider="gemini", model="demo", title="Matte", gizmo="Key", version="v1",
                        messages=[dict(role="assistant", content="draft private sk-abcd")], token="private")
            History(path).save(item, ["private"])
            store = History(path)
            found, = store.find("DRAFT", "gemini", "key")
            self.assertEqual(found["version"], "v1")
            self.assertNotIn("private", str(found))
            self.assertNotIn("abcd", str(found))
            self.assertFalse(store.find(provider="openai"))
            store.delete(found["id"])
            self.assertFalse(store.find())

    def test_expiration_and_rotation(self):
        renew = Mock(return_value=dict(access_token="new", refresh_token="b"))
        grant = Grant(dict(access_token="old", expires_in=0, refresh_token="a"), renew)
        self.assertEqual(grant.current(), "new")
        self.assertEqual(grant.current(), "new")
        renew.assert_called_once_with("a")
        grant.expiry = 0
        renew.side_effect = RuntimeError("revoked")
        with self.assertRaisesRegex(RuntimeError, "Reconnect"):
            grant.current()
        renew.assert_called_with("b")
        self.assertIsNone(grant.refresh)

    def test_level(self):
        models = Catalog([], [dict(id="m", capabilities=dict(effort=dict(low=dict(supported=True))))])
        self.assertEqual(models.capabilities("m")["effort"], ["low"])
        self.assertFalse(models.levels("other"))
        with self.assertRaises(ValueError):
            complete("openai", "m", [], effort="low", catalog=models)
        with patch("nukemcp.providers.HTTPSConnection") as conn:
            reply = conn.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b'{"content":[]}'
            complete("anthropic", "m", [{"content":"system"}], "key", effort="low", catalog=models)
            self.assertIn('"effort": "low"', conn.return_value.request.call_args.args[2])

    def test_stream(self):
        parts = []
        lines = [b'data: {"choices":[{"delta":{"content":"hello"}}]}', b'data: [DONE]']
        self.assertEqual(stream_text("openai", lines, parts.append), "hello")
        self.assertEqual(parts, ["hello"])
        with self.assertRaises(RuntimeError):
            stream_text("openai", lines[:1], parts.append)

    def test_methods_and_storage(self):
        self.assertNotIn("anthropic", methods("oauth"))
        with patch.object(vault, "credential", side_effect=[None, None]) as backend:
            token = vault.bridge_token(1234, create=True)
            self.assertEqual(len(token), 64)
            backend.assert_called_with("bridge-1234", "save", token)

    def test_reject_bad_callback(self):
        from nukemcp.account import Callback
        for query in ("state=wrong&code=c", "state=ok&code=c&code=d", "state=ok&code="):
            handler = Mock(path="/auth/callback?" + query)
            handler.headers.get_all.return_value = ["127.0.0.1:90"]
            handler.server.state = "ok"
            handler.server.server_port = 90
            Callback.do_GET(handler)
            handler.send_error.assert_called_once_with(400)
