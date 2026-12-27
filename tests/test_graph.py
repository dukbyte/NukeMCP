import json
import os
import unittest
from unittest.mock import MagicMock, patch

from nukemcp.graph import Review
from nukemcp.providers import complete, models, ProviderError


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

    def test_batch_one_review_one_undo(self):
        source = MagicMock()
        source.fullName.return_value = "Read1"
        self.host.toNode.side_effect = {"Read1": source, "Blur1": self.node}.get
        connect = dict(action="connect", target="Blur1", index=0, source="Read1")
        plan = dict(action="batch", edits=[connect, self.plan])
        receipt = self.review.propose(self.host, plan)
        self.node.setInput.assert_not_called()
        self.knob.setValue.assert_not_called()
        self.review.decide(self.host, True, receipt["id"])
        self.node.setInput.assert_called_once_with(0, source)
        self.knob.setValue.assert_called_once_with(12)
        self.host.Undo().begin.assert_called_once()
        self.host.Undo().end.assert_called_once()
        self.assertEqual(self.review.result(receipt["id"])["result"]["applied"], 2)

    def test_invalid_batch_cannot_apply_first_step(self):
        self.review.auto_accept = True
        for bad in (dict(action="delete", target="Blur1"), dict(action="batch", edits=[self.plan]),
                    dict(self.plan, value=900), dict(action="save")):
            with self.assertRaises(ValueError):
                self.review.propose(self.host, dict(action="batch", edits=[self.plan, bad]))
        self.knob.setValue.assert_not_called()
        self.assertFalse(self.review.queue)

    def test_auto_accept_excludes_sensitive_and_existing(self):
        self.assertFalse(self.review.auto_accept)
        first = self.review.propose(self.host, self.plan, "agent")
        self.review.auto_accept = True
        second = self.review.propose(self.host, self.plan, "agent")
        self.assertEqual(second["queued"], 2)
        self.knob.setValue.assert_not_called()
        for entry in (first, second):
            self.review.decide(self.host, False, entry["id"])
        result = self.review.propose(self.host, self.plan, "agent")
        self.assertEqual(result["state"], "applied")
        self.knob.setValue.assert_called_once_with(12)
        delete = self.review.propose(self.host, dict(action="delete", target="Blur1"), "agent")
        self.assertEqual(delete["state"], "pending")
        self.host.delete.assert_not_called()

    def test_chain(self):
        plan = dict(action="chain", source="Blur1", classes=["Grade", "Blur"])
        self.review.propose(self.host, plan)
        self.host.nodes.Grade.assert_not_called()
        result = self.review.decide(self.host, True)
        self.assertEqual(len(result["created"]), 2)
        self.host.nodes.Grade.assert_called_once_with(inputs=[self.node])
        self.host.nodes.Blur.assert_called_once_with(inputs=[self.host.nodes.Grade.return_value])
        self.host.Undo().end.assert_called_once()
        for classes in ([], ["Write"], ["Blur"] * 9):
            with self.assertRaises(ValueError):
                self.review.propose(self.host, dict(plan, classes=classes))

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
                    candidates=[{"content": {"parts": [{"text": "Hi"}]}}],
                    content=[dict(type="text", text="Hi")]))
                self.assertEqual(complete(name, "model", messages), "Hi")
                _, path, body, headers = conn.return_value.request.call_args.args
                if local:
                    self.assertEqual(set(headers), {"Content-Type"})
                if name == "gemini":
                    self.assertEqual(headers["x-goog-api-key"], "test")
                    self.assertEqual(path, "/v1beta/models/model:generateContent")
                    self.assertEqual(json.loads(body)["contents"][0]["parts"], [{"text": "Hi"}])
                if name == "anthropic":
                    self.assertEqual(path, "/v1/messages")
                    self.assertEqual(json.loads(body)["system"], "Context")

    def test_model_override(self):
        for provider in ["gemini", "anthropic", "openai"]:
            with patch("nukemcp.providers.get", return_value={
                    "supportedGenerationMethods": ["generateContent"]}) as get:
                selected = "models/example" if provider == "gemini" else "example"
                self.assertEqual(models(provider, "key", selected), [("example", "example")])
                self.assertTrue(get.call_args.args[1].endswith("/models/example"))
                with self.assertRaises(RuntimeError):
                    models(provider, "key", "../other")

    def test_google_error_redaction(self):
        response = MagicMock(status=400)
        response.read.return_value = json.dumps({"error": {"message": "secret value",
            "status": "INVALID_ARGUMENT", "details": [{"reason": "API_KEY_INVALID"}]}})
        error = ProviderError(response, "Gemini model list")
        self.assertIn("HTTP 400 API_KEY_INVALID", str(error))
        self.assertNotIn("secret", str(error))

    def test_gemini_discovery(self):
        with patch("nukemcp.providers.get", return_value={"models": [
                {"name": "models/example", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/embedding", "supportedGenerationMethods": ["embedContent"]}]}) as get:
            self.assertEqual(models("gemini", "test"), [("models/example", "example")])
            self.assertEqual(get.call_args.args[2], {"x-goog-api-key": "test"})
