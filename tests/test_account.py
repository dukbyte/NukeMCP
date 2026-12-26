import unittest
from unittest.mock import Mock, patch

from nukemcp.account import Session, usage_text


class AccountTests(unittest.TestCase):
    def test_sign_in(self):
        for method in ("chatgpt", "chatgptDeviceCode"):
            session = Session(Mock())
            login = dict(loginId="id", authUrl="https://auth.openai.com/")
            if method.endswith("Code"):
                login = dict(loginId="id", verificationUrl="https://auth.openai.com/", userCode="example")
            session.request = Mock(side_effect=[{}, login, {"account": {
                "type": "chatgpt", "planType": "plus"}}, {"rateLimits": {"primary": {
                    "windowDurationMins": 300, "usedPercent": 42, "resetsAt": 4600}}}])
            session.send = Mock()
            session.read = Mock(return_value=dict(method="account/login/completed",
                                                  params=dict(loginId="id", success=True)))
            session.exchange(method, None, "", ".")
            session.notice.assert_called_once_with("https://auth.openai.com/", login.get("userCode", ""))
            with patch("nukemcp.account.time.time", return_value=1000):
                self.assertIn("5 h: 42% used, 58% left / resets in 1h 0m", usage_text(session.info))

    def test_turn_and_usage(self):
        session = Session(Mock())
        session.send = Mock()
        session.request = Mock(side_effect=[{}, {"account": {"type": "chatgpt"}},
            {"thread": {"id": "t"}}, {}, RuntimeError("quota unavailable")])
        session.read = Mock(side_effect=[
            dict(method="thread/tokenUsage/updated", params=dict(threadId="t",
                 tokenUsage={"total": {"totalTokens": 212}})),
            dict(method="item/completed", params=dict(threadId="t",
                 item={"type": "agentMessage", "text": "Use Blur"})),
            dict(method="turn/completed", params=dict(threadId="t", turn={"status": "completed"}))])
        result = session.exchange("chat", [{"content": "Advise"}, {"content": "Help"}], "", ".")
        self.assertEqual(result, "Use Blur")
        self.assertIn("212 tokens", usage_text(session.info))
        self.assertIn("unavailable", usage_text(session.info))
        self.assertEqual(session.request.call_args_list[2].kwargs["sandbox"], "read-only")

    def test_disconnected(self):
        session = Session(Mock())
        session.send = Mock()
        session.request = Mock(side_effect=[{}, {"account": None}])
        with self.assertRaisesRegex(RuntimeError, "Connect"):
            session.exchange("chat", [{"content": "test"}], "", ".")
