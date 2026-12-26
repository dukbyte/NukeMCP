import json
import re
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch
from urllib.request import urlopen
from urllib.parse import parse_qs, urlsplit, urlencode

from nukemcp import account, connections, providers


class Connections(unittest.TestCase):
    def test_oauth_loopbacks(self):
        def launch(url):
            query = parse_qs(urlsplit(url).query)
            self.assertEqual(query["code_challenge_method"], ["S256"])
            redirect = query["redirect_uri"][0]
            def visit():
                with urlopen(redirect + "?" + urlencode(dict(state=query["state"][0], code="ok")),
                             timeout=3) as reply:
                    reply.read()
            threading.Thread(target=visit, daemon=True).start()
        config = dict(client_id="demo", client_secret="demo", project_id="project")
        with patch.object(connections, "post", return_value=({"access_token": "demo"}, None)):
            auth = connections.browser_login("google", config, launch, lambda: False, None)
            self.assertEqual(auth["x-goog-user-project"], "project")
            self.assertEqual(auth["Authorization"], "Bearer demo")
        with patch.object(connections, "post", side_effect=[
                ({"client_id": "demo"}, None), ({"access_token": "demo"}, None)]):
            self.assertEqual(connections.browser_login("higgs_mcp", None, launch, lambda: False, None), "demo")

    def test_return_button(self):
        event = threading.Event()
        html = account.return_button(event.set)
        url = re.search('action="([^"]+)"', html).group(1)
        with urlopen(url, data=b"", timeout=4) as page:
            self.assertEqual(page.status, 200)
        self.assertTrue(event.is_set())

    def test_custom_loopback(self):
        class Endpoint(BaseHTTPRequestHandler):
            def do_POST(self):
                self.server.received = (self.path, self.headers.get("Authorization"),
                    json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"ok"}}]}')

        with HTTPServer(("127.0.0.1", 0), Endpoint) as server:
            server.timeout = 3
            thread = threading.Thread(target=server.handle_request)
            thread.start()
            cfg = dict(url="http://127.0.0.1:%d/v1/" % server.server_port, token="test", timeout=3)
            messages = [dict(role="user", content="hi")]
            self.assertEqual(providers.complete("custom", "demo", messages, cfg), "ok")
            thread.join(4)
            self.assertEqual(server.received, ("/v1/chat/completions", "Bearer test",
                                               dict(model="demo", messages=messages)))

    def test_bad_urls(self):
        for value in ["file:///secret", "https://usr:pw@test.local", "http://example.org",
                      "https://example.org?a=secret", "https://test:999999"]:
            with self.assertRaises(RuntimeError):
                connections.endpoint(value)

    def test_opencode(self):
        self.assertEqual(connections.endpoint(connections.ZEN),
                         ("https", "opencode.ai", None, "/inference/openai/v1/chat/completions"))

    def test_mcp(self):
        with patch.object(connections, "post", side_effect=[
                ({"result": {"protocolVersion": "2025-06-18"}}, "s"), ({}, None),
                ({"result": {"tools": [{"name": "list_jobs"}]}}, None)]) as post:
            self.assertIn("list_jobs", connections.higgs_tools("token"))
            self.assertEqual([c.args[2]["method"] for c in post.call_args_list],
                             ["initialize", "notifications/initialized", "tools/list"])

    def test_google(self):
        headers = {"Authorization": "Bearer test", "x-goog-user-project": "test"}
        with patch.object(providers, "get", return_value={"models": []}) as get:
            providers.models("google", headers)
            self.assertEqual(get.call_args.args[2], headers)
