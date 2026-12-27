import os
import sys
import runpy
from pathlib import Path
from zipfile import ZipFile
import tempfile
import unittest
from unittest.mock import MagicMock, patch

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    QtWidgets = None


@unittest.skipUnless(QtWidgets, "Optional UI tests require PySide6-Essentials")
class DockTests(unittest.TestCase):
    def test_toolbar_and_preferences(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
                os.environ, QT_QPA_PLATFORM="offscreen", NUKEMCP_PROVIDER="ollama"), patch.dict(
                sys.modules, nuke=MagicMock(), nukescripts=MagicMock()):
            app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
            with ZipFile("NukeMCP.zip") as archive:
                archive.extractall(directory)
            plugin = Path(directory) / "NukeMCP"
            host = sys.modules["nuke"]
            host._nukemcp_dock_path = None
            host._nukemcp_runtime = None
            host.menu.return_value.findItem.return_value = None
            with patch.dict(sys.modules, nukemcp=MagicMock()), patch.dict(os.environ, NUKEMCP_TOKEN=""):
                runpy.run_path(str(plugin / "menu.py"))
                runpy.run_path(str(plugin / "menu.py"))
                sys.modules["nukemcp"].ui.start.assert_not_called()
                from nukemcp_dock import panel
            self.assertEqual(Path(panel.__file__).parent.parent, plugin)
            host.menu.assert_not_called()
            self.assertTrue(Path(host.toolbar.return_value.addMenu.call_args.kwargs["icon"]).is_file())
            prefs = QtCore.QSettings(directory + "/prefs.ini", QtCore.QSettings.IniFormat)
            self.assertFalse(QtGui.QImage("plugin/NukeMCP.png").isNull())
            panel.nuke.toolbar.assert_called_once_with("Nodes")
            panel.show(4)
            panel.wrapper.addToPane.assert_called_once_with(panel.nuke.getPaneFor.return_value)
            with patch.object(QtCore, "QSettings", return_value=prefs):
                stack = QtWidgets.QStackedWidget()
                dock = panel.Assistant()
                dock.workspace_ui.store.path = Path(directory) / "nukemcp-panel-test.sqlite3"
                stack.addWidget(dock)
                self.assertEqual(dock.tabs.currentIndex(), 4)
                menu = host.toolbar.return_value.addMenu.return_value
                actions = {call.args[0]: call.args[1] for call in menu.addCommand.call_args_list}
                dock.close()
                actions["History"]()
                self.assertEqual(dock.tabs.currentIndex(), 1)
                self.assertFalse(dock.isHidden())
                summary = panel.Integrations.done.__globals__["describe"](dict(
                    client="codex", detected=False, installed=True, exists=True,
                    diagnostics=dict(ready=True, tools=29, nodes=1, permission="review", version="15.1v3")))
                self.assertIn("Connection test passed", summary)
                self.assertIn("29 tools | 1 node", summary)
                self.assertIn("Restart Codex", summary)
                actions["MCP"]()
                self.assertEqual(dock.tabs.currentIndex(), 3)
                self.assertFalse(dock.integrations.buttons["Stop Server"].isEnabled())
                self.assertIn("opencode", dock.integrations.cards)
                controls = dock.integrations
                self.assertTrue(controls.advanced.isHidden())
                self.assertTrue(all(card.isHidden() for card in controls.panels.values()))
                controls.select_agent("codex", True)
                heading = controls.findChild(QtWidgets.QLabel, "agent_codex")
                self.assertEqual(heading.text(), "Codex Desktop / CLI")
                self.assertTrue(heading.wordWrap())
                self.assertTrue(dock.tabs.tabBar().isHidden())
                self.assertEqual(dock.nav_buttons[3].text(), "MCP")
                host.ask.return_value = True
                dock.workspace_ui.auto.click()
                self.assertTrue(panel.ui.review.auto_accept)
                self.assertFalse(dock.auto_banner.isHidden())
                dock.chat.show_reply('{"action":"create","target":"Blur"}')
                host.nodes.Blur.assert_not_called()
                dock.chat.show_reply('{"action":"create","target":"Blur"}', fresh=True)
                host.nodes.Blur.assert_called_once()
                dock.auto_banner.click()
                self.assertFalse(panel.ui.review.auto_accept)
                host.reset_mock()
                # Auto should work through the real composer even without an AI session.
                dock.chat.model = None
                blur = host.nodes.Blur.return_value
                blur.fullName.return_value = "Blur7"
                blur.Class.return_value = "Blur"
                blur["size"].isAnimated.return_value = False
                blur["size"].hasExpression.return_value = False
                host.toNode.return_value = blur
                dock.chat.entry.setText("Create a Blur node with size 12")
                dock.chat.send.click()
                host.nodes.Blur.assert_called_once_with(inputs=[])
                host.ask.assert_not_called()
                blur["size"].setValue.assert_called_once_with(12)
                self.assertIn("Created Blur7", dock.chat.log.toPlainText())
                dock.chat.submit("Set its size to 20")
                host.ask.assert_called_once()
                blur["size"].setValue.assert_called_with(20)
                dock.chat.mode.setCurrentText("Explain")
                dock.chat.submit("Create a Blur")
                host.nodes.Blur.assert_called_once()
                dock.chat.mode.setCurrentText("Auto")
                host.selectedNodes.return_value = [blur]
                host.nodes.Grade.return_value.fullName.return_value = "Grade1"
                dock.chat.submit("Add a Grade with gamma 1.2 after the selected node")
                host.nodes.Grade.assert_called_once_with(inputs=[blur])
                host.nodes.Grade.return_value["gamma"].setValue.assert_called_once_with(1.2)
                host.ask.assert_called_once()
                dock.chat.submit("Create a Blur with size 999")
                host.nodes.Blur.assert_called_once()
                self.assertIn("Unsupported knob", dock.chat.notice.text())
                dock.chat.submit("/clear")
                host.reset_mock()
                controls.select_agent("antigravity", True)
                self.assertEqual(controls.chosen, ["codex", "antigravity"])
                controls.select_agent("antigravity", False)
                self.assertEqual(controls.chosen, ["codex"])
                self.assertIn("codex", prefs.value("mcp/agents", [], type=list))
                controls.more.click()
                self.assertFalse(controls.advanced.isHidden())
                controls.more.click()
                dock.resize(290, 640)
                dock.nav_buttons[4].click()
                self.assertEqual(dock.tabs.currentIndex(), 4)
                self.assertEqual([b.text() for b in dock.nav_buttons], ["Chat", "History", "Review", "MCP", "Settings"])
                self.assertEqual(list(actions)[-2:], ["Review edit", "Settings"])
                actions["Settings"]()
                options = [dock.provider.itemData(i) for i in range(dock.provider.count())]
                self.assertEqual(options[0], "chatgpt")
                self.assertEqual(options[-1], "custom")
                self.assertLess(options.index("lmstudio"), options.index("openai"))
                self.assertTrue(dock.chat.notice.isHidden())
                dock.provider.setCurrentIndex(options.index("custom"))
                dock.url.setText("https://example.org/v1")
                dock.api_model.setText("example")
                dock.secret.setText("test-session-key")
                dock.connect_button.click()
                self.assertEqual(dock.chat.model, "example")
                self.assertEqual(dock.chat.key["url"], "https://example.org/v1")
                self.assertNotIn("test-session-key", Path(prefs.fileName()).read_text())
                dock.provider.setCurrentIndex(options.index("claude_web"))
                dock.connect_button.click()
                self.assertEqual(dock.chat.web, "https://claude.ai/new")
                self.assertFalse(dock.chat.import_button.isHidden())
                prefs.setValue("registration", '{"client":"previous","subject":"previous-id"}')
                dock.provider.setCurrentIndex(0)
                self.assertEqual(dock.workspace.currentData(), "")
                self.assertEqual(dock.workspace.count(), 2)
                self.assertTrue(dock.model.isHidden())
                with patch.object(panel.ui.account, "authorize", return_value=({"client":"demo"}, "secret")) as auth, patch.object(
                        panel.ui.account, "catalog", return_value=[("AI", "demo")]):
                    dock.connect_button.click()
                    self.assertTrue(dock.job.wait(3000))
                    app.processEvents()
                    self.assertEqual(dock.chat.model, "demo")
                    self.assertEqual(auth.call_args.args[1], {})
                    self.assertEqual(dock.workspace.count(), 3)
                    self.assertEqual(dock.workspace.currentData(), "demo")
                    self.assertEqual(dock.workspace.itemData(1), "previous")
                    self.assertNotIn("secret", Path(prefs.fileName()).read_text())
                dock.disconnect_button.click()
                self.assertFalse(dock.chat.key)
                self.assertFalse(dock.chat.model)
                self.assertEqual([dock.tabs.tabText(i) for i in range(5)], ["Chat", "History", "Review", "MCP", "Settings"])
                self.assertNotIn("gemini_web", options)
                dock.provider.setCurrentIndex(options.index("antigravity"))
                with patch.object(panel.ui.antigravity.Editor, "run", return_value=""):
                    dock.connect_button.click()
                    self.assertTrue(dock.job.wait(3000))
                    app.processEvents()
                    self.assertIsNone(dock.chat.web)
                    self.assertEqual(dock.chat.send.text(), "Send")
                dock.provider.setCurrentIndex(dock.provider.findData("openai"))
                with patch.dict(os.environ, OPENAI_API_KEY=""):
                    dock.connect_button.click()
                self.assertIn("credentials", dock.result.text())
                self.assertIn("Warning", dock.result.text())
                self.assertIn("#ffda62", dock.result.styleSheet())
                dock.provider.setCurrentIndex(dock.provider.findData("gemini"))
                self.assertFalse(dock.api_model.isHidden())
                dock.api_model.setText("models/demo")
                dock.secret.setText('GEMINI_API_KEY="test"')
                with patch.object(panel.ui.providers, "models", side_effect=RuntimeError("HTTP 400")) as models:
                    dock.connect_button.click()
                    self.assertTrue(dock.job.wait(3000))
                    app.processEvents()
                    models.assert_called_once_with("gemini", "test", "models/demo")
                    self.assertIn("Error", dock.result.text())
                    self.assertIn("#ff7777", dock.result.styleSheet())
                    self.assertEqual(dock.api_model.text(), "models/demo")
                self.assertTrue(dock.model.isHidden())
                dock.provider.setCurrentIndex(dock.provider.findData("ollama"))
                self.assertFalse(dock.model.isHidden())
                dock.model.setEditText("test-model")
                dock.save.click()
                self.assertEqual(dock.tabs.currentIndex(), 0)
                self.assertEqual(dock.chat.model, "test-model")
                self.assertFalse(dock.chat.share)
                dock.chat.entry.setText("/propose")
                dock.chat.send.click()
                self.assertIn("Example", dock.chat.log.toPlainText())
                dock.chat.worker = MagicMock(provider="chatgpt", tokens=12, failed=False,
                    answer='{"action":"create","target":"Blur"}')
                dock.chat.receive()
                self.assertFalse(dock.chat.review_button.isHidden())
                host.nodes.Blur.assert_not_called()
                host.ask.return_value = False
                dock.chat.review_button.click()
                host.ask.assert_called_once()
                host.nodes.Blur.assert_not_called()
                panel.show(4)
                self.assertEqual(dock.tabs.currentIndex(), 4)
                panel.show(0)
                self.assertEqual(dock.tabs.currentIndex(), 0)
                panel.wrapper.addToPane.assert_called_once()
                reopened = panel.Assistant()
                self.assertEqual(reopened.integrations.chosen, ["codex"])
                self.assertEqual(reopened.chat.provider, "ollama")
                dock.chat.task = "Gizmo"
                dock.chat.show_reply('{"action":"gizmo","name":"Soft","nodes":[{"type":"Blur","size":3}]}')
                self.assertEqual(dock.chat.artifact.filename, "Soft.gizmo")
                dock.chat.task = "Explain"
                dock.chat.show_reply('{"action":"create","target":"Blur"}')
                self.assertTrue(dock.chat.review_button.isHidden())
                self.assertEqual(reopened.chat.model, "test-model")
                stack.close()
                app.processEvents()


class DistributionTests(unittest.TestCase):
    def test_standalone_bundle_is_current(self):
        from build_plugin import MODULES, PLUGIN, ROOT
        with ZipFile(ROOT / "NukeMCP.zip") as archive:
            for name in MODULES:
                file = name + ".py"
                expected = (ROOT / "nukemcp" / file).read_text()
                self.assertEqual((PLUGIN / "nukemcp_dock" / file).read_text(), expected)
                data = archive.read("NukeMCP/nukemcp_dock/" + file)
                self.assertEqual(data.decode().splitlines(), expected.splitlines())
