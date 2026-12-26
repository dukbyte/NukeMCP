import json
import os
import unittest
from unittest.mock import MagicMock, patch

from nukemcp.graph import Review
from nukemcp.providers import complete


class EditTests(unittest.TestCase):
    def setUp(self):
        self.host = MagicMock()
        self.review = Review()
        self.node = self.host.toNode.return_value
        self.node.fullName.return_value = "Blur1"
        self.node.Class.return_value = "Blur"
        self.knob = self.node["size"]
        self.knob.isAnimated.return_value = False
        self.knob.hasExpression.return_value = False
        self.plan = dict(action="set", target="Blur1", knob="size", value=12)

    def test_approve(self):
        self.review.propose(self.host, self.plan)
        self.knob.setValue.assert_not_called()
        with self.assertRaises(ValueError):
            self.review.propose(self.host, self.plan)
        self.review.decide(self.host, True)
        self.knob.setValue.assert_called_once_with(12)
        self.host.Undo().end.assert_called_once()
        self.assertIsNone(self.review.pending)

    def test_reject_and_stale(self):
        self.review.propose(self.host, self.plan)
        self.review.decide(self.host, False)
        self.review.propose(self.host, self.plan)
        self.knob.value.return_value = 20
        with self.assertRaises(ValueError):
            self.review.decide(self.host, True)
        self.knob.setValue.assert_not_called()
        self.host.Undo.assert_not_called()

    def test_unsupported(self):
        for override in (dict(action="delete"), dict(value=True), dict(value=501),
                         dict(knob="file"), dict(script="unexpected")):
            with self.assertRaises(ValueError):
                self.review.propose(self.host, dict(self.plan, **override))
        self.knob.isAnimated.return_value = True
        with self.assertRaises(ValueError):
            self.review.propose(self.host, self.plan)

    def test_graph_actions(self):
        source = MagicMock()
        source.fullName.return_value = "Read1"
        self.host.toNode.side_effect = {"Read1": source, "Blur1": self.node}.get
        for plan in [dict(action="create", target="Blur"),
                     dict(action="move", target="Blur1", x=-10, y=50),
                     dict(action="connect", target="Blur1", index=0, source="Read1"),
                     dict(action="disconnect", target="Blur1", index=0)]:
            self.review.propose(self.host, plan)
            self.review.decide(self.host, True)
        self.host.nodes.Blur.assert_called_once_with(inputs=[])
        self.node.setXYpos.assert_called_once_with(-10, 50)
        self.node.setInput.assert_any_call(0, source)
        self.node.setInput.assert_any_call(0, None)


class ProviderTests(unittest.TestCase):
    @patch.dict(os.environ, OPENAI_API_KEY="test", ANTHROPIC_API_KEY="test", GEMINI_API_KEY="test")
    def test_chat(self):
        messages = [dict(role="system", content="Context"), dict(role="user", content="Hi")]
        for name in ("openai", "anthropic", "gemini", "ollama", "lmstudio"):
            local = name in ("ollama", "lmstudio")
            with patch("nukemcp.providers." + ("HTTPConnection" if local else "HTTPSConnection")) as conn:
                response = conn.return_value.getresponse.return_value
                response.status = 200
                message = {"content": "Hi"}
                response.read.return_value = json.dumps(dict(
                    message=message, choices=[dict(message=message)],
                    content=[dict(type="text", text="Hi")]))
                self.assertEqual(complete(name, "model", messages), "Hi")
                _, path, body, headers = conn.return_value.request.call_args.args
                if local:
                    self.assertEqual(set(headers), {"Content-Type"})
                if name == "anthropic":
                    self.assertEqual(path, "/v1/messages")
                    self.assertEqual(json.loads(body)["system"], "Context")
