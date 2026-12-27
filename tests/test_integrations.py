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
                            if client == "codex" else b'{"mcp":{"servers":{"other":{"command":"keep"}}}}' if client == "opencode" else b'{"theme": "dark", "mcpServers":{"other":{"command":"keep"}}}')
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


    def test_opencode_project_jsonc(self):
        root = self.path.parent
        config = root / "opencode.jsonc"
        raw = b'{// note\n"mcp":{"servers":{"existing":{"type":"local","command":["other"],},},},}'
        config.write_bytes(raw)
        with patch("nukemcp.integrations.shutil.which", return_value="opencode.exe"):
            state = manage("opencode", "install", project=root)
        self.assertTrue(state["detected"])
        self.assertEqual(state["expected"]["command"][1:], ["-I", "-m", "nukemcp.server"])
        self.assertIn(b'// note', config.read_bytes())
        self.assertIn(b'existing', config.read_bytes())
        manage("opencode", "rollback", project=root)
        self.assertEqual(config.read_bytes(), raw)
        config.write_bytes(b'{"mcp":{"servers":[]}}')
        with self.assertRaises(ValueError):
            manage("opencode", "install", project=root)

    def test_opencode_monitor(self):
        import json
        import os
        import subprocess
        import sys
        env = dict(os.environ, NUKEMCP_TOKEN="invalid")
        result = subprocess.run([sys.executable, "-m", "nukemcp.probe", "--monitor"],
                                input="test\n", text=True, capture_output=True, timeout=35, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        reports = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(reports), 2)
        for report in reports:
            self.assertTrue(report["handshake"] and report["discovered"])
            self.assertFalse(report["ready"])
            from nukemcp import __version__
            self.assertEqual(report["server_version"], __version__)

    def test_codex_desktop_without_cli(self):
        with patch("nukemcp.integrations.shutil.which", return_value=None), patch(
                "nukemcp.integrations.codex_desktop", return_value=True):
            self.assertTrue(manage("codex", "status", self.path)["detected"])
