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
            host.menu.return_value.findItem.return_value = None
            with patch.dict(sys.modules, nukemcp=MagicMock()), patch.dict(os.environ, NUKEMCP_TOKEN=""):
                runpy.run_path(str(plugin / "menu.py"))
                runpy.run_path(str(plugin / "menu.py"))
                sys.modules["nukemcp"].ui.start.assert_not_called()
                from nukemcp_dock import panel
            self.assertEqual(Path(panel.__file__).parent.parent, plugin)
            window = host.menu.return_value.addCommand
            window.assert_called_once()
            self.assertEqual(window.call_args.args[0], "Window/Custom/NukeMCP")
            self.assertTrue(Path(window.call_args.kwargs["icon"]).is_file())
            prefs = QtCore.QSettings(directory + "/prefs.ini", QtCore.QSettings.IniFormat)
            self.assertFalse(QtGui.QImage("plugin/NukeMCP.png").isNull())
            panel.nuke.toolbar.assert_called_once_with("Nodes")
            panel.show(1)
            panel.wrapper.addToPane.assert_called_once_with(panel.nuke.getPaneFor.return_value)
            with patch.object(QtCore, "QSettings", return_value=prefs):
                stack = QtWidgets.QStackedWidget()
                dock = panel.Assistant()
                stack.addWidget(dock)
                self.assertEqual(dock.tabs.currentIndex(), 1)
                self.assertEqual(dock.provider.itemData(0), "codex")
                dock.provider.setCurrentIndex(0)
                self.assertFalse(dock.connect_button.isHidden())
                dock.update_usage({"account": {"planType": "plus"}, "tokens": 711})
                self.assertIn("711 tokens", dock.usage.text())
                dock.provider.setCurrentIndex(dock.provider.findData("higgsfield"))
                self.assertTrue(dock.save.isHidden())
                dock.provider.setCurrentIndex(dock.provider.findData("openai"))
                self.assertTrue(dock.connect_button.isHidden())
                dock.model.setEditText("test-model")
                dock.save.click()
                self.assertEqual(dock.tabs.currentIndex(), 0)
                self.assertEqual(dock.chat.model, "test-model")
                self.assertFalse(dock.chat.share)
                dock.chat.entry.setText("/propose")
                dock.chat.send.click()
                self.assertIn("Example", dock.chat.log.toPlainText())
                dock.chat.worker = MagicMock(provider="codex", failed=False,
                    answer='{"action":"create","target":"Blur"}')
                dock.chat.worker.session.info = {}
                dock.chat.receive()
                self.assertFalse(dock.chat.review_button.isHidden())
                host.nodes.Blur.assert_not_called()
                host.ask.return_value = False
                dock.chat.review_button.click()
                host.ask.assert_called_once()
                host.nodes.Blur.assert_not_called()
                panel.show(1)
                self.assertEqual(dock.tabs.currentIndex(), 1)
                window.call_args.args[1]()
                self.assertEqual(dock.tabs.currentIndex(), 0)
                panel.wrapper.addToPane.assert_called_once()
                reopened = panel.Assistant()
                self.assertEqual(reopened.chat.provider, "openai")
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
