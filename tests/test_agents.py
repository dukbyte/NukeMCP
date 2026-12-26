import io
import json
import unittest
from unittest.mock import Mock, patch

from nukemcp.antigravity import Editor
from nukemcp.codex_agent import Session


class AgentTests(unittest.TestCase):
    def test_google_login_and_session(self):
        agent = Editor()
        replies = [
            {"id": 1, "result": {"protocolVersion": 1, "authMethods": [{"id": "oauth-personal"}]}},
            {"id": 2, "error": {"code": -32000}},
            {"id": 3, "result": {}},
            {"id": 4, "result": {"sessionId": "ready"}}]
        agent.proc = Mock(stdout=io.BytesIO(b"".join(json.dumps(r).encode()+b"\n" for r in replies)),
                          stdin=io.BytesIO())
        agent.exchange(".")
        sent = [json.loads(line) for line in agent.proc.stdin.getvalue().splitlines()]
        self.assertEqual(sent[2]["method"], "authenticate")
        self.assertEqual(sent[2]["params"], {"methodId": "oauth-personal"})
        self.assertEqual(agent.session, "ready")

    def test_google_chat_and_permissions(self):
        agent = Editor()
        events = [{"id": 1, "result": {"protocolVersion": 1}},
                  {"id": 2, "result": {"sessionId": "session"}},
                  {"id": 42, "method": "session/request_permission"}]
        for chunk in ("Grade", " first"):
            events.append({"method": "session/update", "params": {"sessionId": "session",
                "update": {"sessionUpdate": "agent_message_chunk",
                           "content": {"type": "text", "text": chunk}}}})
        events.append({"id": 3, "result": {"stopReason": "end_turn"}})
        agent.proc = Mock(stdout=io.BytesIO(b"".join(json.dumps(e).encode()+b"\n" for e in events)),
                          stdin=io.BytesIO())
        result = agent.exchange(".", [{"content": "Help"}, {"role": "user", "content": "What first?"}])
        self.assertEqual(result, "Grade first")
        self.assertIn(b"cancelled", agent.proc.stdin.getvalue())
        self.assertNotIn(b"authenticate", agent.proc.stdin.getvalue())

    def test_codex_device(self):
        notice = Mock()
        client = Session(notice)
        client.request = Mock(side_effect=[{}, {"loginId": "one", "verificationUrl":
            "https://auth.openai.com/", "userCode": "example"}, {"account": {
                "type": "chatgpt", "planType": "business"}}])
        client.send = Mock()
        client.read = Mock(return_value={"method":"account/login/completed",
                                        "params":{"loginId":"one","success":True}})
        client.exchange("chatgptDeviceCode", None, "", ".")
        notice.assert_called_once_with("https://auth.openai.com/", "example")
        self.assertEqual(client.info["account"]["planType"], "business")

    def test_codex_existing_session(self):
        client = Session(Mock())
        account = {"account": {"type": "chatgpt", "planType": "business"}}
        client.request = Mock(side_effect=[{}, account, account])
        client.send = Mock()
        client.exchange("connect", None, "", ".")
        client.notice.assert_not_called()
