"""Nuke pane registration and per-user display preferences."""
import __main__
import os
from urllib.parse import urlparse
import webbrowser

from .account import usage_text

import nuke
from nukescripts import panels

from . import __version__, ui
from .ui import QtCore, QtWidgets

PANEL_ID = "com.nukemcp.Assistant"
WIDGET = "NukeMCPAssistant"
EXTERNAL = {
    "claude": ("Claude Code", "Run claude in a terminal and sign in in your browser. "
               "Add the NukeMCP stdio server with claude mcp add --transport stdio nukemcp -- "
               "<full path to nukemcp-server.exe>. Start Claude Code with the same NUKEMCP_TOKEN as Nuke.",
               "https://code.claude.com/docs/en/mcp"),
    "google": ("Gemini CLI", "Run gemini and choose Sign in with Google. Add nukemcp-server.exe "
               "as the command under mcpServers.nukemcp in ~/.gemini/settings.json. "
               "Pass the same NUKEMCP_TOKEN as Nuke in the server environment.",
               "https://geminicli.com/docs/tools/mcp-server/"),
    "higgsfield": ("Higgsfield", "For media generation, add https://mcp.higgsfield.ai/mcp "
                   "to a supported MCP client and authorize Higgsfield there. "
                   "This service does not control Nuke or provide panel chat.",
                   "https://higgsfield.ai/creator-hub/help-center/integrations/how-do-i-connect-higgsfield-to-ai-agent"),
}
PROVIDERS = {
    "codex": ("ChatGPT (Codex)", "Requires Codex CLI on this computer. Sign in through OpenAI. "
              "Leave model blank for the Codex default."),
    **{key: (label + " (external)", "External client only. Open the connection guide.")
       for key, (label, _, _) in EXTERNAL.items()},
    "ollama": ("Ollama", "Local server on port 11434"),
    "lmstudio": ("LM Studio", "Local server on port 1234"),
    "gemini": ("Gemini API", "GEMINI_API_KEY"),
    "openai": ("OpenAI API", "OPENAI_API_KEY"),
    "anthropic": ("Claude API", "ANTHROPIC_API_KEY"),
}
requested_tab = 0


class Assistant(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName(PANEL_ID)
        self.prefs = QtCore.QSettings("NukeMCP", "Assistant")
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        self.tabs = QtWidgets.QTabWidget()
        layout.addWidget(self.tabs)
        self.chat = ui.Chat()
        self.tabs.addTab(self.chat, "Chat")
        page = QtWidgets.QWidget()
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        self.tabs.addTab(scroll, "Settings")
        form = QtWidgets.QVBoxLayout(page)
        self.provider = QtWidgets.QComboBox()
        for key, (label, _) in PROVIDERS.items():
            self.provider.addItem(label, key)
        self.model = QtWidgets.QComboBox()
        self.model.setEditable(True)
        self.model.lineEdit().setPlaceholderText("Enter an exact model ID")
        form.addWidget(QtWidgets.QLabel("Provider"))
        form.addWidget(self.provider)
        self.hint = QtWidgets.QLabel()
        self.hint.setWordWrap(True)
        form.addWidget(self.hint)
        self.info = {}
        self.job = None
        self.connect_button = QtWidgets.QPushButton("Connect")
        self.connect_button.clicked.connect(self.connect_account)
        form.addWidget(self.connect_button)
        self.usage = QtWidgets.QLabel()
        self.usage.setWordWrap(True)
        form.addWidget(self.usage)
        self.chat.usage.connect(self.update_usage)
        self.clock = QtCore.QTimer(self)
        self.clock.timeout.connect(self.render_usage)
        self.clock.start(30000)
        self.actions = QtWidgets.QWidget()
        buttons = QtWidgets.QHBoxLayout(self.actions)
        buttons.setContentsMargins(0, 0, 0, 0)
        for label, action in (("Refresh usage", "read"), ("Sign out", "logout")):
            button = QtWidgets.QPushButton(label)
            button.clicked.connect(lambda checked=False, a=action: self.run_account(a))
            buttons.addWidget(button)
        form.addWidget(self.actions)
        self.model_label = QtWidgets.QLabel("Model ID")
        form.addWidget(self.model_label)
        form.addWidget(self.model)
        self.share = QtWidgets.QCheckBox("Include selected node names and classes")
        self.share.setChecked(self.prefs.value("share", False, type=bool))
        form.addWidget(self.share)
        self.save = QtWidgets.QPushButton("Save and return to chat")
        self.save.clicked.connect(lambda: self.apply(True))
        form.addWidget(self.save)
        form.addWidget(QtWidgets.QLabel("NukeMCP " + __version__))
        bridge = QtWidgets.QLabel(ui.status)
        bridge.setWordWrap(True)
        form.addWidget(bridge)
        form.addStretch()
        self.default = os.getenv("NUKEMCP_PROVIDER", "codex").lower()
        key = self.prefs.value("provider", self.default)
        self.provider.setCurrentIndex(max(0, self.provider.findData(key)))
        self.provider.currentIndexChanged.connect(self.populate)
        self.populate()
        self.apply(False)
        self.tabs.setCurrentIndex(requested_tab)

    def connect_account(self):
        key = self.provider.currentData()
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("NukeMCP / Connect")
        if key in EXTERNAL:
            label, instructions, link = EXTERNAL[key]
            box.setText(label + "\n\n" + instructions)
            docs = box.addButton("Open guide", QtWidgets.QMessageBox.AcceptRole)
            box.addButton(QtWidgets.QMessageBox.Cancel)
            box.exec_()
            if box.clickedButton() == docs:
                webbrowser.open(link)
            return
        box.setText("Sign in with ChatGPT through Codex. OpenAI handles your password and "
                    "verification. This uses your Codex allowance. For an existing NukeMCP "
                    "login choose Refresh usage instead.")
        browser = box.addButton("Browser", QtWidgets.QMessageBox.AcceptRole)
        device = box.addButton("Device code", QtWidgets.QMessageBox.ActionRole)
        box.addButton(QtWidgets.QMessageBox.Cancel)
        box.exec_()
        if box.clickedButton() == browser:
            self.run_account("chatgpt")
        elif box.clickedButton() == device:
            self.run_account("chatgptDeviceCode")

    def run_account(self, action):
        if self.job or not self.chat.send.isEnabled():
            self.hint.setText("Wait for the current request to finish.")
            return
        self.job = ui.Reply()
        self.job.provider = "codex"
        self.job.action = action
        self.job.login.connect(self.login_prompt)
        self.job.finished.connect(self.account_done)
        self.job.finished.connect(ui.release_worker)
        ui.workers.add(self.job)
        for control in (self.provider, self.actions, self.save, self.chat.send):
            control.setEnabled(False)
        self.connect_button.setEnabled(False)
        self.usage.setText("Contacting Codex...")
        self.job.start()

    def login_prompt(self, url, code):
        target = urlparse(url)
        if target.scheme != "https" or target.hostname not in ("auth.openai.com", "chatgpt.com"):
            self.job.session.stop()
            return
        self.prompt = QtWidgets.QMessageBox(self)
        self.prompt.setWindowTitle("ChatGPT / OpenAI")
        self.prompt.setText("Complete sign-in in your browser." +
                            ("\nDevice code: " + code + "\nDo not share this code." if code else ""))
        self.prompt.setDetailedText(url)
        self.prompt.setStandardButtons(QtWidgets.QMessageBox.Cancel)
        self.prompt.rejected.connect(self.job.session.stop)
        self.prompt.show()
        webbrowser.open(url)

    def account_done(self):
        if getattr(self, "prompt", None):
            self.prompt.hide()
            self.prompt.deleteLater()
            self.prompt = None
        for control in (self.provider, self.actions, self.save, self.chat.send, self.connect_button):
            control.setEnabled(True)
        job, self.job = self.job, None
        if job.failed:
            self.usage.setText(job.answer)
            return
        if job.action != "read":
            self.info = {}
            self.chat.history.clear()
        self.update_usage(job.session.info)

    def update_usage(self, info):
        if info.get("account") and "tokens" not in info and "tokens" in self.info:
            info["tokens"] = self.info["tokens"]
        self.info = info
        self.render_usage()

    def render_usage(self):
        if self.info and not self.job:
            self.usage.setText(usage_text(self.info))

    def populate(self):
        key = self.provider.currentData()
        external = key in EXTERNAL
        self.connect_button.setVisible(external or key == "codex")
        self.connect_button.setText("Connection guide" if external else "Connect")
        self.actions.setVisible(key == "codex")
        self.usage.setVisible(key == "codex")
        self.usage.setText(usage_text(self.info) if self.info else "Refresh to check your sign-in.")
        for control in (self.model_label, self.model, self.share, self.save):
            control.setVisible(not external)
        hint = PROVIDERS[key][1]
        if hint.endswith("_KEY"):
            hint += " is set" if os.getenv(hint) else " missing. Set before launching Nuke."
        self.hint.setText(hint)
        self.model.clear()
        ids = self.prefs.value(key + "/recent", [], type=list)
        default = os.getenv("NUKEMCP_MODEL", "") if key == self.default else ""
        if default and default not in ids:
            ids.append(default)
        self.model.addItems(ids)
        self.model.setEditText(self.prefs.value(key + "/model", default))

    def apply(self, save=True):
        if not self.chat.send.isEnabled():
            self.hint.setText("Wait for the current reply before changing providers.")
            return
        key = self.provider.currentData()
        model = self.model.currentText().strip()
        if save:
            ids = [self.model.itemText(i) for i in range(self.model.count())]
            self.prefs.setValue(key + "/recent", list(dict.fromkeys([model] + ids))[:10])
            self.prefs.setValue(key + "/model", model)
            self.prefs.setValue("provider", key)
            self.prefs.setValue("share", self.share.isChecked())
            self.prefs.sync()
            self.populate()
        self.chat.history.clear()
        self.chat.review_button.hide()
        self.chat.provider = key
        self.chat.model = model
        self.chat.share = self.share.isChecked()
        destination = PROVIDERS[key][0] + " / " + (model or "default")
        self.chat.destination.setText(destination if model or key == "codex" else "Commands only")
        self.tabs.setCurrentIndex(0)


def show(tab=0):
    global requested_tab
    requested_tab = tab
    for widget in QtWidgets.QApplication.allWidgets():
        if isinstance(widget, Assistant) and widget.parentWidget() is not None:
            widget.tabs.setCurrentIndex(tab)
            child = widget
            while child.parentWidget():
                parent = child.parentWidget()
                if isinstance(parent, QtWidgets.QStackedWidget):
                    parent.setCurrentWidget(child)
                child = parent
            (widget.chat.entry if tab == 0 else widget.provider).setFocus()
            return
    pane = nuke.getPaneFor("Properties.1")
    if pane is None:
        wrapper.addToPane()
    else:
        wrapper.addToPane(pane)


def register():
    global wrapper
    setattr(__main__, WIDGET, Assistant)
    wrapper = panels.registerWidgetAsPanel(WIDGET, "NukeMCP", PANEL_ID, True)
    icon = os.path.join(os.path.dirname(os.path.dirname(__file__)), "NukeMCP.png")
    icon = icon.replace(os.sep, "/") if os.path.isfile(icon) else "NukeMCP.png"
    window = nuke.menu("Nuke")
    if not window.findItem("Window/Custom/NukeMCP"):
        window.addCommand("Window/Custom/NukeMCP", lambda: show(0), icon=icon)
    menu = nuke.toolbar("Nodes").addMenu("NukeMCP", icon=icon)
    menu.addCommand("Chat", lambda: show(0))
    menu.addCommand("Settings", lambda: show(1))
    menu.addSeparator()
    menu.addCommand("Review edit", ui.review_edit)
