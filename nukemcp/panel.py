"""Nuke pane and session-only provider connections."""
import __main__
import json
import os
import uuid

import nuke
from nukescripts import panels

from . import __version__, ui, connections
from .providers import KEYS
from .ui import QtCore, QtWidgets
try:
    from PySide6 import QtGui
except ImportError:
    from PySide2 import QtGui

PANEL_ID = "com.nukemcp.Assistant"
WIDGET = "NukeMCPAssistant"
WEB = {"gemini_web": "https://gemini.google.com/app", "claude_web": "https://claude.ai/new"}
BROWSER = ("chatgpt", "google", "higgs_mcp")
COMPATIBLE = ("custom", "opencode")
PROVIDERS = {"chatgpt": "ChatGPT", "gemini_web": "Gemini / browser", "claude_web": "Claude / browser",
             "google": "Gemini / Google OAuth", "higgs_mcp": "Higgsfield / account",
             "ollama": "Ollama", "lmstudio": "LM Studio", "opencode": "OpenCode / Console",
             "openai": "OpenAI API", "anthropic": "Claude API", "gemini": "Gemini API",
             "higgsfield": "Higgsfield API / job status", "custom": "Custom Provider"}
LOCAL = ("ollama", "lmstudio")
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
        for key, label in PROVIDERS.items():
            self.provider.addItem(label, key)
        self.hint = QtWidgets.QLabel()
        self.hint.setWordWrap(True)
        self.secret = QtWidgets.QLineEdit()
        self.secret.setEchoMode(QtWidgets.QLineEdit.Password)
        self.api_model = QtWidgets.QLineEdit()
        self.api_model.setPlaceholderText("Optional model ID (blank to discover)")
        self.url = QtWidgets.QLineEdit()
        self.url.setPlaceholderText("Base URL, e.g. https://host.example/v1")
        self.url.textEdited.connect(lambda _: self.secret.clear())
        self.timeout = QtWidgets.QSpinBox()
        self.timeout.setRange(5, 300)
        self.timeout.setSuffix(" seconds timeout")
        self.request_id = QtWidgets.QLineEdit()
        self.request_id.setPlaceholderText("Existing Higgsfield request UUID")
        self.connect_button = QtWidgets.QPushButton()
        self.connect_button.clicked.connect(self.connect_account)
        self.result = ui.Notice()
        self.disconnect_button = QtWidgets.QPushButton("Disconnect this session")
        self.disconnect_button.clicked.connect(self.disconnect_account)
        self.usage = QtWidgets.QLabel()
        self.usage.setWordWrap(True)
        self.chat.usage.connect(self.update_usage)
        self.usage_link = QtWidgets.QPushButton("View ChatGPT usage and limits")
        self.usage_link.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(
            QtCore.QUrl("https://chatgpt.com/settings/usage")))
        self.model_label = QtWidgets.QLabel("Local model ID")
        self.model = QtWidgets.QComboBox()
        self.model.setEditable(True)
        self.cloud = QtWidgets.QComboBox()
        self.cloud.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.share = QtWidgets.QCheckBox("Share selected node names and classes")
        self.share.setChecked(self.prefs.value("share", False, type=bool))
        self.save = QtWidgets.QPushButton("Save and return to chat")
        self.save.clicked.connect(lambda: self.apply(True))
        bridge = ui.Notice()
        if ui.status.startswith("Bridge offline: Set NUKEMCP_TOKEN"):
            bridge.display("External MCP clients disabled. In-panel chat works independently.")
        else:
            bridge.display(ui.status, "Warning" if ui.status.startswith("Bridge offline") else "")
        for control in (self.provider, self.hint, self.url, self.api_model, self.secret, self.timeout, self.request_id, self.connect_button,
                        self.result, self.disconnect_button, self.usage, self.usage_link,
                        self.model_label, self.model, self.cloud, self.share, self.save,
                        QtWidgets.QLabel("NukeMCP " + __version__), bridge):
            form.addWidget(control)
        form.addStretch()
        self.job = None
        self.accounts = {}
        self.default = os.getenv("NUKEMCP_PROVIDER", "chatgpt").lower()
        key = self.prefs.value("provider", self.default)
        self.provider.setCurrentIndex(max(0, self.provider.findData(key)))
        self.provider.currentIndexChanged.connect(self.populate)
        self.populate()
        self.apply(False)
        self.tabs.setCurrentIndex(requested_tab)

    def update_usage(self, info):
        self.usage.setText("Last ChatGPT request: {:,} tokens".format(info["tokens"]))

    def populate(self):
        key = self.provider.currentData()
        local = key in LOCAL
        media = key == "higgsfield"
        linked = key in self.accounts
        self.secret.clear()
        self.url.setVisible(key == "custom")
        self.url.setText(self.prefs.value("custom/url", "") if key == "custom" else "")
        self.timeout.setVisible(key in COMPATIBLE)
        self.timeout.setValue(self.prefs.value(key + "/timeout", 90, type=int))
        self.api_model.setVisible((key in KEYS and not media) or key in COMPATIBLE)
        self.api_model.setPlaceholderText("Required model ID" if key in COMPATIBLE else "Optional model ID (blank to discover)")
        self.api_model.setText(self.prefs.value(key + "/manual", ""))
        self.secret.setVisible(key in KEYS or key in COMPATIBLE)
        self.secret.setPlaceholderText("Key ID:secret" if media else "Optional bearer key" if key == "custom" else "API key for this session")
        self.request_id.setVisible(media)
        self.connect_button.setVisible(not local)
        self.connect_button.setText("Continue with ChatGPT" if key == "chatgpt" else "Connect")
        if key in WEB:
            self.connect_button.setText("Use browser handoff")
        if key == "google":
            self.connect_button.setText("Choose OAuth JSON and sign in")
        if key in COMPATIBLE:
            self.connect_button.setText("Use provider")
        self.disconnect_button.setVisible(linked)
        self.usage.setVisible(key == "chatgpt")
        self.usage_link.setVisible(key == "chatgpt")
        self.model_label.setVisible(local)
        self.model.setVisible(local)
        self.share.setVisible(not media and key != "higgs_mcp")
        self.cloud.setVisible(linked and not media and key not in WEB and key != "higgs_mcp")
        self.result.display("Connected" if linked else "")
        self.save.setEnabled(local or linked)
        self.cloud.clear()
        if linked:
            for label, identifier in self.accounts[key][1]:
                self.cloud.addItem(label, identifier)
            self.cloud.setCurrentIndex(max(0, self.cloud.findData(self.prefs.value(key + "/choice", ""))))
        if local:
            self.hint.setText("Enter a model served on this computer.")
            self.model.clear()
            self.model.addItems(self.prefs.value(key + "/recent", [], type=list))
            default = os.getenv("NUKEMCP_MODEL", "") if key == self.default else ""
            self.model.setEditText(self.prefs.value(key + "/model", default))
        elif key in WEB:
            self.hint.setText("Manual handoff. Copy your prompt from Nuke, paste it in the provider website, "
                              "then copy the reply and click Import reply. No account credentials enter Nuke.")
        elif key == "google":
            self.hint.setText("Choose your Google Cloud desktop client JSON. This requests cloud-platform "
                              "permission for Gemini API access. Project billing applies independently of Gemini Pro.")
        elif key == "higgs_mcp":
            self.hint.setText("Authorize the Higgsfield MCP service in your browser. Lists tools only. No generation.")
        elif key == "opencode":
            self.hint.setText("Use an OpenCode Console key and a model supporting the OpenAI chat/completions "
                              "endpoint. Your first message tests the connection and may incur charges.")
        elif key == "custom":
            self.hint.setText("OpenAI-compatible Chat Completions. Use a trusted HTTPS base URL or HTTP on "
                              "localhost. Your first message sends chat and any key to this endpoint.")
        elif key == "chatgpt":
            self.hint.setText("Sign in with OpenAI in your browser. Requires an eligible plan and app. "
                              "Chat stays here. Reconnect after closing the panel or token expiry.")
        elif media:
            self.hint.setText("Use a Higgsfield API key pair and a job ID. Check existing jobs only.")
        else:
            self.hint.setText("Leave model ID blank to list models or enter an exact ID to check it directly. API billing applies. Enter a key or set " + KEYS[key] +
                              " before starting Nuke. Keys stay in memory.")

    def connect_account(self):
        if self.job:
            self.job.cancelled = True
            self.job.requestInterruption()
            self.result.display("Cancelling sign-in...")
            return
        if not self.chat.send.isEnabled():
            self.result.display("Wait for the current reply.", "Warning")
            return
        key = self.provider.currentData()
        if key in WEB:
            self.accounts[key] = (None, [("Manual handoff", "browser")])
            self.populate()
            self.apply(True)
            return
        if key in COMPATIBLE:
            url = self.url.text().strip() if key == "custom" else connections.ZEN
            token = self.secret.text().strip()
            model = self.api_model.text().strip()
            try:
                connections.endpoint(url)
            except RuntimeError as error:
                self.result.display(str(error), "Error")
                return
            if not model or (key == "opencode" and not token):
                self.result.display("Enter the model ID and any required API key.", "Warning")
                return
            if token and (not token.isascii() or any(c.isspace() for c in token)):
                self.result.display("Check the bearer key for spaces.", "Error")
                return
            self.accounts[key] = (dict(url=url, token=token, timeout=self.timeout.value()), [(model, model)])
            self.prefs.setValue(key + "/manual", model)
            self.prefs.setValue(key + "/timeout", self.timeout.value())
            if key == "custom":
                self.prefs.setValue("custom/url", url)
            self.populate()
            self.apply(True)
            return
        job = ui.Reply()
        job.action = "connect"
        job.provider = key
        if key == "chatgpt":
            host = self.prefs.value("hostId") or uuid.uuid4().urn
            self.prefs.setValue("hostId", host)
            job.host = host
            job.registration = json.loads(self.prefs.value("registration", "{}"))
        elif key in ("google", "higgs_mcp"):
            job.config = None
            if key == "google":
                path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Google Desktop OAuth client", "", "JSON (*.json)")
                if not path:
                    return
                try:
                    job.config = connections.google_config(path)
                except RuntimeError as error:
                    self.result.display(str(error), "Error")
                    return
        else:
            job.selected = self.api_model.text().strip()
            job.key = (self.secret.text().strip() or os.getenv(KEYS[key], "")).strip()
            if key == "gemini":
                job.key = job.key or os.getenv("GOOGLE_API_KEY", "").strip()
                for prefix in ("GEMINI_API_KEY=", "GOOGLE_API_KEY=", "x-goog-api-key:"):
                    if job.key.startswith(prefix):
                        job.key = job.key[len(prefix):].strip()
            job.key = job.key.strip(chr(34) + chr(39)).strip()
            if job.key and (not job.key.isascii() or any(c.isspace() for c in job.key)):
                self.result.display("Paste only the API credential without spaces.", "Error")
                return
            if not job.key:
                self.result.display("Enter credentials or set " + KEYS[key] + ".", "Warning")
                return
            job.request_id = self.request_id.text().strip()
            self.secret.clear()
        if key in BROWSER:
            job.login.connect(self.open_browser)
            job.focus.connect(self.return_to_nuke)
        self.job = job
        self.result.display("Starting browser sign-in..." if key in BROWSER else "Checking credentials...")
        for widget in (self.provider, self.save, self.disconnect_button, self.chat.send, self.secret, self.api_model):
            widget.setEnabled(False)
        self.connect_button.setEnabled(key in BROWSER)
        self.connect_button.setText("Cancel" if key in BROWSER else "Connecting...")
        job.finished.connect(self.account_done)
        job.finished.connect(ui.release_worker)
        ui.workers.add(job)
        job.start()

    @QtCore.Slot()
    def return_to_nuke(self):
        window = self.window()
        if window.isMinimized():
            window.showNormal()
        window.raise_()
        window.activateWindow()
        QtWidgets.QApplication.alert(window, 5000)
        show(self.tabs.currentIndex())

    def open_browser(self, url):
        if self.job and QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromEncoded(url.encode())):
            self.result.display("Complete sign-in in your browser, then return here.")
        elif self.job:
            self.job.requestInterruption()
            self.job.browser_failed = True

    def account_done(self):
        job, self.job = self.job, None
        for widget in (self.provider, self.disconnect_button, self.chat.send, self.connect_button, self.secret, self.api_model):
            widget.setEnabled(True)
        if job.provider in BROWSER:
            self.return_to_nuke()
        if job.failed or getattr(job, "cancelled", False) or getattr(job, "browser_failed", False):
            manual = self.api_model.text()
            if job.provider == "chatgpt" and job.registration:
                self.prefs.setValue("registration", json.dumps(job.registration))
            self.populate()
            self.api_model.setText(manual)
            self.result.display("Could not open your default browser." if getattr(job, "browser_failed", False)
                                else job.answer if job.failed else "Cancelled",
                                "Warning" if getattr(job, "cancelled", False) else "Error")
            return
        if job.provider == "chatgpt":
            self.prefs.setValue("registration", json.dumps(job.registration))
        elif job.provider in KEYS and job.provider != "higgsfield":
            self.prefs.setValue(job.provider + "/manual", job.selected)
        self.accounts[job.provider] = (job.key, job.choices)
        self.populate()
        self.apply(True)
        self.chat.log.appendPlainText("Connected to " + PROVIDERS[job.provider])
        if job.provider == "higgs_mcp":
            self.chat.log.appendPlainText(job.summary)

    def disconnect_account(self):
        if not self.chat.send.isEnabled():
            self.result.display("Wait for the current reply before disconnecting.", "Warning")
            return
        key = self.provider.currentData()
        self.accounts.pop(key, None)
        if key == "chatgpt":
            self.usage.clear()
        if self.chat.provider == key:
            self.apply(False)
        self.populate()

    def apply(self, save=True):
        if not self.chat.send.isEnabled():
            self.result.display("Wait for the current reply.", "Warning")
            return
        key = self.provider.currentData()
        local = key in LOCAL
        model = self.model.currentText().strip() if local else self.cloud.currentData()
        if save:
            if key in COMPATIBLE and key in self.accounts:
                active = self.accounts[key][0]
                if (self.secret.text() or model != self.api_model.text().strip() or
                        self.timeout.value() != active["timeout"] or
                        (key == "custom" and self.url.text().strip() != active["url"])):
                    self.result.display("Click Use provider to apply changes. Re-enter any required key.", "Warning")
                    return
            if key in ("gemini", "anthropic", "openai") and self.api_model.text().strip() != self.prefs.value(key + "/manual", ""):
                self.result.display("Click Connect to check the new model ID.", "Warning")
                return
            if local:
                ids = [self.model.itemText(i) for i in range(self.model.count())]
                self.prefs.setValue(key + "/recent", list(dict.fromkeys([model] + ids))[:10])
                self.prefs.setValue(key + "/model", model)
            else:
                self.prefs.setValue(key + "/choice", model)
            self.prefs.setValue("provider", key)
            self.prefs.setValue("share", self.share.isChecked())
            self.prefs.sync()
        if save:
            self.chat.notice.hide()
        self.chat.history.clear()
        self.chat.review_button.hide()
        self.chat.provider = key
        self.chat.model = model
        self.chat.key = self.accounts[key][0] if key in self.accounts else None
        self.chat.share = key not in ("higgsfield", "higgs_mcp") and self.share.isChecked()
        self.chat.web = WEB.get(key) if model else None
        self.chat.import_button.setVisible(bool(self.chat.web))
        self.chat.send.setText("Copy and open" if self.chat.web else "Send")
        label = model if local else self.cloud.currentText()
        if key == "custom" and model:
            label += " / " + self.chat.key["url"]
        self.chat.destination.setText(PROVIDERS[key] + " / " + label if model else "Commands only")
        self.chat.entry.setPlaceholderText("Enter a request UUID" if key == "higgsfield" else "Ask about Nuke or type /nodes")
        if key == "higgs_mcp":
            self.chat.entry.setPlaceholderText("Type tools to refresh")
        if save:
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
    menu = nuke.toolbar("Nodes").addMenu("NukeMCP", icon=icon)
    menu.addCommand("Chat", lambda: show(0))
    menu.addCommand("Settings", lambda: show(1))
    menu.addSeparator()
    menu.addCommand("Review edit", ui.review_edit)
