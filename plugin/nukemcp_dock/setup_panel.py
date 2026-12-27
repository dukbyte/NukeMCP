"""MCP configuration UI. Run the SDK and file parser in the server environment."""
import json
import platform
from datetime import datetime
from . import BUILD, __version__
import os
from pathlib import Path

import nuke
from . import bootstrap, ui
from .ui import QtCore, QtWidgets
from .vault import bridge_token


def now():
    return datetime.now().isoformat(timespec="seconds")


def label(text):
    widget = QtWidgets.QLabel(text)
    widget.setTextFormat(QtCore.Qt.PlainText)
    widget.setWordWrap(True)
    widget.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum)
    widget.setMinimumHeight(widget.fontMetrics().height() + 6)
    return widget


def environment():
    env = QtCore.QProcessEnvironment.systemEnvironment()
    for key in ("PYTHONHOME", "PYTHONPATH", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
                "GEMINI_API_KEY", "GOOGLE_API_KEY", "HF_CREDENTIALS"):
        env.remove(key)
    return env


def diagnose(data):
    if data.get("ready"):
        return "Connected", "Read node_list successfully. Tools discovered: " + str(data["tools"])
    if not data.get("handshake"):
        return "Connection failed", "Handshake failed. Check server dependencies and retry."
    if not data.get("discovered"):
        return "Discovery failed", "Required tools missing. Update the server and plugin together."
    if any(x in data.get("error", "").lower() for x in ("auth", "token")):
        return "Authentication required", "Enable the vault Bridge or match the token in both processes."
    return "Bridge check failed", "Check GUI Nuke, port and active comp, then retry Test Connection."


def describe(result):
    installed = result["installed"]
    lines = ["App found" if result["detected"] else "App not detected automatically. You can still use the configuration.",
             "Configuration matches" if installed else
             "Configuration differs. Check the server path before repair." if result["exists"] else
             "Choose Install to connect this app."]
    data = result.get("diagnostics")
    if data and data.get("ready"):
        count = data.get("nodes", 0)
        lines.extend(["Connection test passed. Nuke %s responded." % data.get("version", ""),
                      "%s tools | %s node%s | Permission: %s" % (data.get("tools"), count,
                      "" if count == 1 else "s", data.get("permission", "unknown"))])
    elif data:
        lines.append(" - ".join(diagnose(data)))
    elif installed:
        lines.append("Choose Test Connection to check the server and Nuke.")
    if installed and result.get("client") == "codex":
        lines.append("Restart Codex. In a local chat ask nukemcp to run node_list. "
                     "This test uses a separate client.")
    return "\n".join(lines)


class Integrations(QtWidgets.QWidget):
    def __init__(self, prefs):
        super().__init__()
        self.prefs = prefs
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(8, 8, 8, 8)
        heading = label("MCP connections")
        heading.setStyleSheet("font-weight: bold; color: #80dfd2;")
        box.addWidget(heading)
        self.summary = label("")
        box.addWidget(self.summary)
        self.advanced = QtWidgets.QWidget()
        extra = QtWidgets.QVBoxLayout(self.advanced)
        extra.setContentsMargins(0, 4, 0, 0)
        self.advanced.hide()
        self.more = QtWidgets.QPushButton("Show advanced")
        self.more.setCheckable(True)
        self.more.toggled.connect(self.advanced.setVisible)
        self.more.toggled.connect(lambda on: self.more.setText("Hide advanced" if on else "Show advanced"))
        self.more.setToolTip("Server location, session details, logs and recovery options")
        self.runtime = QtWidgets.QLineEdit()
        default = Path.home() / ".nukemcp/server" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.runtime.setText(prefs.value("server_python", str(default)))
        choose = QtWidgets.QPushButton("Choose Python...")
        self.choose_button = choose
        extra.addWidget(label("External server Python"))
        choose.setToolTip("Locate the external Python environment where you installed NukeMCP.")
        choose.clicked.connect(self.choose)
        extra.addWidget(self.runtime)
        extra.addWidget(choose)
        self.enable = QtWidgets.QPushButton("Enable connection")
        self.enable.setToolTip("Allow local agents to reach this Nuke session using a secure key saved on your computer.")
        self.enable.setVisible(not bool(getattr(nuke, "_nukemcp_runtime", None)))
        self.enable.clicked.connect(self.activate)
        box.addWidget(self.enable)
        forget = QtWidgets.QPushButton("Forget saved key")
        forget.clicked.connect(self.forget)
        extra.addWidget(forget)
        self.server = QtCore.QProcess(self)
        self.destroyed.connect(self.server.closeWriteChannel)
        self.server.readyReadStandardOutput.connect(self.report)
        self.server.readyReadStandardError.connect(self.server.readAllStandardError)
        self.server.finished.connect(self.stopped)
        self.server.errorOccurred.connect(self.server_error)
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.restart = False
        self.status = label("")
        self.last = prefs.value("last_success", "Never")
        self.attempt = "Never"
        extra.addWidget(self.status)
        controls = QtWidgets.QGridLayout()
        self.buttons = {}
        for i, (title, fn, tip) in enumerate([
                ("Start Server", self.start, "Start a private STDIO server and check the Bridge"),
                ("Stop Server", self.stop, "Close only the panel's diagnostic server"),
                ("Restart Server", self.reboot, "Replace the diagnostic session"),
                ("Test Connection", self.test, "Check handshake, discovery and a safe node listing"),
                ("Copy Configuration", self.copy_config, "Copy the selected client's expected server entry"),
                ("Open Logs", self.logs, "Show this panel's recent diagnostics")]):
            button = QtWidgets.QPushButton(title)
            button.setToolTip(tip)
            button.clicked.connect(fn)
            if i < 2:
                controls.addWidget(button, i, 0)
            else:
                extra.addWidget(button)
            self.buttons[title] = button
        box.addLayout(controls)
        self.details = QtWidgets.QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMinimumHeight(110)
        extra.addWidget(label("Connection diagnostics"))
        extra.addWidget(self.details)
        copy = QtWidgets.QPushButton("Copy diagnostics")
        copy.clicked.connect(lambda: QtWidgets.QApplication.clipboard().setText(self.status.text()))
        extra.addWidget(copy)
        copy.setToolTip("Copy status and runtime information without your keys or project details.")
        self.buttons["Copy Configuration"].setToolTip("Select View config on a card first. Copies the expected JSON entry.")
        self.log = []
        self.config = ""
        self.cards = {}
        self.actions = []
        self.project = ""
        box.addWidget(label("Each app starts its own server. Start Server runs a separate connection check."))
        box.addWidget(label("Your agents"))
        self.picker = QtWidgets.QComboBox()
        self.picker.setMinimumContentsLength(12)
        self.picker.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.picker.setToolTip("Choose an app to show its setup below. You can add more than one.")
        self.picker.addItem("Add an agent...", "")
        box.addWidget(self.picker)
        self.panels = {}
        self.names = {}
        self.chosen = self.prefs.value("mcp/agents", [], type=list)
        for title, key in (("Codex Desktop / CLI","codex"), ("Claude Code","claude"), ("Claude Desktop","desktop"),
                           ("Google Antigravity","antigravity"), ("Gemini CLI","gemini"), ("OpenCode v2","opencode")):
            self.names[key] = title
            self.picker.addItem(title, key)
            card = QtWidgets.QFrame()
            self.panels[key] = card
            body = QtWidgets.QVBoxLayout(card)
            body.setContentsMargins(6, 8, 6, 6)
            heading = label(title)
            heading.setObjectName("agent_" + key)
            heading.setStyleSheet("font-weight: bold; color: #80dfd2; padding: 3px 0;")
            body.addWidget(heading)
            self.cards[key] = label("Detection and configuration unchecked. MCP untested.")
            body.addWidget(self.cards[key])
            if key == "opencode":
                self.scope = QtWidgets.QComboBox()
                self.scope.addItems(["Global configuration", "Project folder..."])
                self.scope.activated.connect(self.scope_changed)
                self.scope.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
                body.addWidget(self.scope)
            actions = QtWidgets.QGridLayout()
            options = QtWidgets.QPushButton("More options")
            options.setCheckable(True)
            options.setToolTip("View configuration, repair, remove or restore this connection.")
            tools = QtWidgets.QWidget()
            tool_layout = QtWidgets.QVBoxLayout(tools)
            tool_layout.setContentsMargins(0, 0, 0, 0)
            tools.hide()
            options.toggled.connect(tools.setVisible)
            for i, (action, name) in enumerate([("install","Install"), ("test","Test connection"),
                    ("status","View config"), ("remove","Remove config"),
                    ("repair","Update / Repair"), ("rollback","Rollback")]):
                button = QtWidgets.QPushButton(name)
                button.setToolTip(name + " for " + title)
                button.clicked.connect(lambda checked=False, a=action, k=key: self.run(a,k))
                if i < 2:
                    actions.addWidget(button, i, 0)
                else:
                    tool_layout.addWidget(button)
                self.actions.append(button)
            body.addLayout(actions)
            body.addWidget(options)
            body.addWidget(tools)
            hide = QtWidgets.QPushButton("Hide this agent")
            hide.setToolTip("Remove this card from view. The app configuration stays in place.")
            hide.clicked.connect(lambda checked=False, k=key: self.select_agent(k, False))
            tool_layout.addWidget(hide)
            box.addWidget(card)
            card.setVisible(key in self.chosen)
        self.picker.activated.connect(self.add_agent)
        box.addWidget(self.more)
        box.addWidget(self.advanced)
        box.addStretch()
        self.proc = QtCore.QProcess(self)
        self.proc.finished.connect(self.done)
        self.proc.errorOccurred.connect(self.failure)
        self.runtime.textChanged.connect(self.invalidate)
        self.invalidate()

    def add_agent(self, index):
        key = self.picker.itemData(index)
        self.picker.setCurrentIndex(0)
        if key:
            self.select_agent(key, True)
            self.run("status", key, inspect=False)

    def select_agent(self, key, visible):
        self.panels[key].setVisible(visible)
        self.chosen = [name for name, card in self.panels.items() if not card.isHidden()]
        self.prefs.setValue("mcp/agents", self.chosen)

    def scope_changed(self):
        self.project = ""
        if self.scope.currentIndex():
            self.project = QtWidgets.QFileDialog.getExistingDirectory(self, "OpenCode project folder")
            if not self.project:
                self.scope.setCurrentIndex(0)
        self.config = ""
        self.buttons["Copy Configuration"].setEnabled(False)
        self.cards["opencode"].setText("Scope changed. Check configuration.")
        self.run("status", "opencode")

    def invalidate(self):
        self.config = ""
        self.details.clear()
        for card in self.cards.values():
            card.setText("Already installed? Test the connection. Otherwise choose Install.")
        self.display("Stopped" if Path(self.runtime.text()).is_file() else "Not installed",
                     "Select the external Python with the server extra. Each agent launches its own server.")

    def display(self, state, hint, data=None):
        data = data or {}
        running = self.server.state() != QtCore.QProcess.NotRunning
        loading = state in ("Starting", "Testing", "Stopping")
        if data.get("ready"):
            self.last = now()
            self.prefs.setValue("last_success", self.last)
        mode = "Nuke Studio" if nuke.env.get("studio") else "NukeX" if nuke.env.get("nukex") else "Nuke"
        lines = ["NukeMCP " + __version__ + " | " + BUILD + " | " + mode + " " + str(nuke.NUKE_VERSION_STRING),
                 "Python " + platform.python_version() + " | " + platform.system() + " " + platform.release()
                 + " | Qt " + QtCore.qVersion(),
                 "Diagnostic server (STDIO): " + state,
                 "Process: " + ("Running" if running else "Stopped") + " | Tools: " + str(data.get("tools", "unchecked")),
                 "Server version: " + str(data.get("server_version", "unchecked")),
                 "Bridge: " + ("authenticated" if data.get("bridge") else
                     "listener active, authentication unchecked" if getattr(nuke, "_nukemcp_runtime", None) else "offline"),
                 "Nuke: " + ("ready via MCP" if data.get("ready") else "open, MCP readiness unverified"),
                 "Last attempt: " + self.attempt + " | Last success: " + self.last, hint]
        self.status.setText("\n".join(lines))
        listening = bool(getattr(nuke, "_nukemcp_runtime", None))
        if state == "Stopped":
            message = "Local connection enabled" if listening else "Enable the local connection to get started."
        elif state == "Not installed":
            message = "Server missing. Install it or choose its location in Advanced."
        elif state == "Connected":
            message = "Connected to Nuke"
        elif loading:
            message = state + "..."
        else:
            message = state + ". " + hint
        self.summary.setText(message)
        self.enable.setVisible(not listening)
        self.log.append(now() + " " + state + " " + hint)
        self.log = self.log[-60:]
        self.buttons["Start Server"].setVisible(not running)
        self.buttons["Stop Server"].setVisible(running)
        self.buttons["Start Server"].setEnabled(not running and not loading)
        for name in ("Stop Server", "Restart Server"):
            self.buttons[name].setEnabled(running and state != "Stopping")
        self.buttons["Test Connection"].setEnabled(not loading)
        self.buttons["Copy Configuration"].setEnabled(bool(self.config))
        self.runtime.setEnabled(not running and not self.locked())
        self.choose_button.setEnabled(self.runtime.isEnabled())

    def locked(self):
        return self.proc.state() != QtCore.QProcess.NotRunning

    def start(self):
        if self.server.state() != QtCore.QProcess.NotRunning:
            return
        self.attempt = now()
        path = Path(self.runtime.text())
        if not path.is_absolute() or not path.is_file():
            self.display("Not installed", "Choose the installed external server Python and retry.")
            return
        self.prefs.setValue("server_python", str(path))
        self.server.setProcessEnvironment(environment())
        self.server.start(str(path), ["-I", "-m", "nukemcp.probe", "--monitor"])
        self.display("Starting", "Waiting for MCP initialization...")

    def test(self):
        if self.server.state() == QtCore.QProcess.NotRunning:
            self.start()
        else:
            self.attempt = now()
            self.display("Testing", "Checking the Bridge and node list...")
            self.server.write(b"test\n")

    def stop(self):
        self.display("Stopping", "Closing diagnostic STDIO session...")
        self.server.closeWriteChannel()

    def reboot(self):
        self.restart = True
        self.stop()

    def shutdown(self):
        self.restart = False
        for proc in (self.server, self.proc):
            if proc.state() != QtCore.QProcess.NotRunning:
                proc.closeWriteChannel()
                if not proc.waitForFinished(1500):
                    proc.terminate()

    def server_error(self, *_):
        self.display("Connection failed", "Could not run the helper. Check Python and reinstall .[server].")

    def stopped(self, code, *_):
        self.display("Connection failed" if code else "Stopped",
                     "Initialization failed. Check the server extra and retry." if code else "Agent sessions run separately.")
        if self.restart:
            self.restart = False
            self.start()

    def report(self):
        while self.server.canReadLine():
            try:
                data = json.loads(bytes(self.server.readLine()))
                state, hint = diagnose(data)
                self.display(state, hint, data)
            except (TypeError, ValueError):
                self.server_error()

    def copy_config(self):
        QtWidgets.QApplication.clipboard().setText(self.config)

    def logs(self):
        self.details.setPlainText("\n".join(self.log))

    def choose(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Select trusted server venv Python")
        if path:
            self.runtime.setText(path)

    def activate(self):
        if getattr(nuke, "_nukemcp_runtime", None):
            self.summary.setText("Local connection enabled" if getattr(nuke, "_nukemcp_runtime", None) else ui.status)
            self.details.setPlainText(ui.status + "\nExisting session already running. "
                                      "Clients need its matching credentials.")
            return
        if not nuke.ask("Store a user-scoped bridge credential and start the local listener?"):
            return
        try:
            bridge_token(int(os.getenv("NUKEMCP_PORT", "54831")), create=True)
            ui.status = bootstrap.start(nuke)
            if self.server.state() == QtCore.QProcess.NotRunning:
                self.invalidate()
            self.summary.setText("Local connection enabled" if getattr(nuke, "_nukemcp_runtime", None) else ui.status)
            self.details.setPlainText(ui.status + "\nUse Test Connection to verify readiness.")
        except (ValueError, RuntimeError, OSError) as error:
            self.summary.setText(str(error))
            self.details.setPlainText(str(error))

    def forget(self):
        from .vault import credential
        if not nuke.ask("Forget the stored Bridge credential? Restart all Nuke sessions to stop existing listeners."):
            return
        try:
            credential("bridge-" + str(int(os.getenv("NUKEMCP_PORT", "54831"))), "delete")
            self.details.setPlainText("Forgot vault credential. Restart Nuke. Environment tokens still apply.")
        except (ValueError, RuntimeError) as error:
            self.summary.setText(str(error))
            self.details.setPlainText(str(error))

    def busy(self, state):
        for item in self.actions + [self.scope, self.picker]:
            item.setEnabled(not state)
        self.runtime.setEnabled(not state and self.server.state() == QtCore.QProcess.NotRunning)
        self.choose_button.setEnabled(self.runtime.isEnabled())

    def run(self, action, client, inspect=True):
        if self.locked():
            return
        path = Path(self.runtime.text())
        card = self.cards[client]
        if not path.is_absolute() or not path.is_file():
            card.setText("Server not installed. Choose the external Python above and retry.")
            return
        args = ["-I", "-m", "nukemcp.integrations", client, action]
        if client == "opencode" and self.project:
            args.extend(["--project", self.project])
        if action not in ("status", "test"):
            if not nuke.ask("%s nukemcp for %s? Close the agent first. Repair replaces the named entry. "
                            "Rollback restores the matching backup." % (action.title(), self.project if client == "opencode" and self.project else client)):
                return
            args.append("--confirm")
        self.active = client
        self.action = action
        if action == "status" and inspect:
            self.more.setChecked(True)
        self.prefs.setValue("server_python", str(path))
        self.busy(True)
        card.setText("Working on " + action + "...")
        self.proc.setProcessEnvironment(environment())
        self.proc.start(str(path), args)

    def failure(self, *_):
        self.busy(False)
        self.cards[self.active].setText("Helper failed. Check the Python path and server installation.")

    def done(self, *_):
        self.busy(False)
        self.config = ""
        try:
            result = json.loads(bytes(self.proc.readAllStandardOutput()))
            if "error" in result:
                summary = "Configuration check failed. " + result["error"] + " Inspect configuration and retry."
            else:
                summary = describe(result)
                self.config = json.dumps(result["expected"], indent=2)
            self.cards[self.active].setText(summary)
            self.details.setPlainText(self.active.title() + "\n" + summary +
                ("\nConfiguration file\n" + result["path"] if "path" in result else "") +
                ("\nExpected entry\n" + self.config if self.action == "status" and self.config else ""))
        except (KeyError, TypeError, ValueError):
            self.failure()
        self.buttons["Copy Configuration"].setEnabled(bool(self.config))
