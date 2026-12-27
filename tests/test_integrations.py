from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    from nukemcp.integrations import CLIENTS, manage, parse
except ImportError:
    manage = None


@unittest.skipUnless(manage, "Install server extra")
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "config"

    def test_clients(self):
        for client in CLIENTS:
            with self.subTest(client=client):
                p = self.path.with_name(client)
                original = (b'# comment\n[other]\na = 1\n[mcp_servers.other]\ncommand = "keep"\n'
                            if client == "codex" else b'{"theme": "dark", "mcpServers":{"other":{"command":"keep"}}}')
                p.write_bytes(original)
                self.assertTrue(manage(client, "install", p)["installed"])
                added = p.read_bytes()
                self.assertIn(b"keep", added)
                self.assertTrue(manage(client, "update", p, {"command":"new","args":[]})["installed"])
                manage(client, "rollback", p)
                self.assertEqual(p.read_bytes(), added)
                manage(client, "remove", p)
                self.assertEqual(parse(p.read_bytes(),client=="codex"),parse(original,client=="codex"))

    def test_missing_invalid_and_conflict(self):
        with patch("nukemcp.integrations.shutil.which", return_value=None):
            self.assertFalse(manage("gemini","status",self.path)["detected"])
        self.assertTrue(manage("gemini","install",self.path)["installed"])
        for raw in (b'{',b'{"mcpServers":{},"mcpServers":{}}',b'{"mcpServers":{"nukemcp":{"command":"other"}}}'):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                manage("gemini","install",self.path)
            self.assertEqual(raw,self.path.read_bytes())
        self.assertTrue(manage("gemini","repair",self.path)["installed"])
        self.path.write_bytes(b'{"changed":true}')
        with self.assertRaises(ValueError):
            manage("gemini","rollback",self.path)

