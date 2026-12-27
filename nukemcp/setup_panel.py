"""MCP configuration UI. Run the SDK and file parser in the server environment."""
import json
import os
from pathlib import Path

import nuke
from . import bootstrap, ui
from .ui import QtCore, QtWidgets
from .vault import bridge_token


class Integrations(QtWidgets.QWidget):
    def __init__(self, prefs):
        super().__init__()
        self.prefs = prefs
        box = QtWidgets.QVBoxLayout(self)
        box.addWidget(QtWidgets.QLabel("MCP Integrations"))
        self.runtime = QtWidgets.QLineEdit()
        default = Path.home() / ".nukemcp/server" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.runtime.setText(prefs.value("server_python", str(default)))
        choose = QtWidgets.QPushButton("Choose server Python...")
        choose.clicked.connect(self.choose)
        box.addWidget(self.runtime)
        box.addWidget(choose)
        self.enable = QtWidgets.QPushButton("Enable local Bridge with OS vault")
        self.enable.clicked.connect(self.activate)
        box.addWidget(self.enable)
        forget = QtWidgets.QPushButton("Forget local Bridge credential")
        forget.clicked.connect(self.forget)
        box.addWidget(forget)
        self.client = QtWidgets.QComboBox()
        for label, key in (("Codex CLI / IDE","codex"), ("Claude Code","claude"),
                           ("Claude Desktop","desktop"), ("Antigravity","antigravity"), ("Gemini CLI","gemini")):
            self.client.addItem(label, key)
        box.addWidget(self.client)
        actions = QtWidgets.QGridLayout()
        self.buttons = []
        for index, action in enumerate(("status","install","test","update","repair","remove","rollback")):
            button = QtWidgets.QPushButton(action.title())
            button.clicked.connect(lambda checked=False, a=action: self.run(a))
            actions.addWidget(button, index//3, index%3)
            self.buttons.append(button)
        box.addLayout(actions)
        self.details = QtWidgets.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setPlainText("Select Status for detection, config path and expected entry. "
                                  "Test uses an independent MCP client. No provider login required.")
        box.addWidget(self.details)
        self.client.currentIndexChanged.connect(self.details.clear)
        self.proc = QtCore.QProcess(self)
        self.proc.finished.connect(self.done)
        self.proc.errorOccurred.connect(self.failure)

    def choose(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Select trusted server venv Python")
        if path:
            self.runtime.setText(path)

    def activate(self):
        if getattr(nuke, "_nukemcp_runtime", None):
            self.details.setPlainText(ui.status + "\nExisting session already running. "
                                      "Clients need its matching credentials.")
            return
        if not nuke.ask("Store a user-scoped bridge credential and start the local listener?"):
            return
        try:
            bridge_token(int(os.getenv("NUKEMCP_PORT", "54831")), create=True)
            ui.status = bootstrap.start(nuke)
            self.details.setPlainText(ui.status)
        except (ValueError, RuntimeError, OSError) as error:
            self.details.setPlainText(str(error))

    def forget(self):
        from .vault import credential
        if not nuke.ask("Forget the stored Bridge credential? Restart all Nuke sessions to stop existing listeners."):
            return
        try:
            credential("bridge-" + str(int(os.getenv("NUKEMCP_PORT", "54831"))), "delete")
            self.details.setPlainText("Forgot vault credential. Restart Nuke. Environment tokens still apply.")
        except (ValueError, RuntimeError) as error:
            self.details.setPlainText(str(error))

    def busy(self, state):
        for item in self.buttons + [self.client, self.runtime]:
            item.setEnabled(not state)

    def run(self, action):
        path = Path(self.runtime.text())
        if not path.is_absolute() or not path.is_file():
            self.details.setPlainText("Install the external server or select its venv Python executable.")
            return
        client = self.client.currentData()
        args = ["-I", "-m", "nukemcp.integrations", client, action]
        if action not in ("status", "test"):
            if not nuke.ask("%s NukeMCP for %s? Update and repair replace the named entry. "
                            "Rollback restores the last matching configuration. Close the client first."
                            % (action.title(), self.client.currentText())):
                return
            args.append("--confirm")
        self.prefs.setValue("server_python", str(path))
        self.busy(True)
        self.details.setPlainText("Running " + action + "...")
        env = QtCore.QProcessEnvironment.systemEnvironment()
        for name in ("PYTHONHOME", "PYTHONPATH", "OPENAI_API_KEY", "GEMINI_API_KEY",
                     "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "HF_CREDENTIALS"):
            env.remove(name)
        self.proc.setProcessEnvironment(env)
        self.proc.start(str(path), args)

    def failure(self, *_):
        self.busy(False)
        self.details.setPlainText("Server helper failed to launch. Check the selected Python.")

    def done(self, *_):
        self.busy(False)
        try:
            result = json.loads(bytes(self.proc.readAllStandardOutput()))
            note = ""
            if os.getenv("NUKEMCP_TOKEN") or os.getenv("NUKEMCP_PORT"):
                note = "External clients must inherit matching Bridge environment settings.\n"
            self.details.setPlainText(note + json.dumps(result, indent=2, ensure_ascii=False))
        except (ValueError, TypeError):
            self.details.setPlainText("No helper report. Check that the server extra is installed.")

