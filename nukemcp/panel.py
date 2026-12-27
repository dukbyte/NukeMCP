"""Nuke pane and optional provider connections."""
import __main__
import json
import os
import uuid

import nuke
from nukescripts import panels

from . import BUILD, __version__, ui, connections
from .providers import KEYS, methods
from .vault import credential
from .workspace import Workspace
from .setup_panel import Integrations
from .ui import QtCore, QtWidgets
try:
    from PySide6 import QtGui
except ImportError:
    from PySide2 import QtGui

PANEL_ID = "com.nukemcp.Assistant"
WIDGET = "NukeMCPAssistant"
WEB = {"claude_web": "https://claude.ai/new"}
BROWSER = methods("oauth", "agent")
COMPATIBLE = methods("compatible")
PROVIDERS = {
    "chatgpt": "ChatGPT", "google": "Gemini (Google OAuth)", "claude_web": "Claude (browser)",
    "ollama": "Ollama", "lmstudio": "LM Studio",
    "openai": "OpenAI API", "gemini": "Gemini API", "anthropic": "Claude API",
    "higgsfield": "Higgsfield API / job status",
    "codex": "Codex (local agent)", "antigravity": "Antigravity (local agent)",
    "higgs_mcp": "Higgsfield / account", "opencode": "OpenCode / Console", "custom": "Custom Provider",
}
LOCAL = methods("local")
requested_tab = 0


class Assistant(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName(PANEL_ID)
        self.prefs = QtCore.QSettings("NukeMCP", "Assistant")
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(3, 5, 3, 5)
        self.setStyleSheet("""
            QPushButton, QComboBox, QLineEdit {padding: 5px; border: 1px solid #78868c;
                border-radius: 3px; background: #343e44; color: #f0f5f6}
            QPushButton:hover, QComboBox:hover {background: #405b60}
            QPushButton:focus, QLineEdit:focus, QComboBox:focus {border-color: #62d7c7}
            QPushButton:disabled, QLineEdit:disabled {color: #a2aaad; background: #272b2f; border-color: #434b50}
            QTabBar::tab:selected {border-bottom: 2px solid #62d7c7; color: white}
            QGroupBox {font-weight: bold; margin-top: 12px; padding-top: 14px}
            QGroupBox::title {color: #80dfd2; subcontrol-origin: margin}
        """)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setElideMode(QtCore.Qt.ElideNone)
        # Native Nuke tab styles can clip short titles to a single glyph.
        self.tabs.tabBar().hide()
        self.tabs.tabBar().setFixedHeight(0)
        self.nav = QtWidgets.QWidget()
        self.nav.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
        layout.addWidget(self.nav)
        self.auto_banner = QtWidgets.QPushButton("Turn off auto-accept")
        self.auto_banner.setStyleSheet("QPushButton { color: #ffda62; font-weight: bold; }")
        self.auto_banner.setToolTip("Stop automatic edits from Chat and all connected agents.")
        self.auto_banner.setVisible(ui.review.auto_accept)
        layout.addWidget(self.auto_banner)
        layout.addWidget(self.tabs)
        self.chat = ui.Chat()
        self.tabs.addTab(self.chat, "Chat")
        self.workspace_ui = Workspace(self, PROVIDERS)
        self.auto_banner.clicked.connect(lambda: self.workspace_ui.toggle_auto(False))
        self.integrations = Integrations(self.prefs)
        container = QtWidgets.QScrollArea()
        container.setWidgetResizable(True)
        container.setWidget(self.integrations)
        self.tabs.addTab(container, "MCP")
        page = QtWidgets.QWidget()
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        self.tabs.addTab(scroll, "Settings")
        self.nav_grid = QtWidgets.QGridLayout(self.nav)
        self.nav_grid.setContentsMargins(0, 0, 0, 0)
        self.nav_grid.setSpacing(3)
        self.nav_buttons = []
        for index in range(self.tabs.count()):
            button = QtWidgets.QPushButton(self.tabs.tabText(index))
            button.setCheckable(True)
            button.setStyleSheet("QPushButton:checked {background: #24655f; border-color: #74d8cb}")
            button.clicked.connect(lambda checked=False, i=index: self.navigate(i))
            button.setMinimumWidth(button.fontMetrics().horizontalAdvance(button.text()) + 22)
            button.setToolTip("Open " + button.text())
            self.nav_grid.addWidget(button, index // 3, index % 3)
            self.nav_buttons.append(button)
        self.tabs.currentChanged.connect(self.mark_tab)
        self.mark_tab(0)
        form = QtWidgets.QVBoxLayout(page)
        intro = QtWidgets.QLabel("Choose how to chat inside Nuke. Use MCP to connect an external app.")
        intro.setWordWrap(True)
        form.addWidget(intro)
        self.provider = QtWidgets.QComboBox()
        for key, label in PROVIDERS.items():
            if key in ("ollama", "openai", "codex"):
                self.provider.insertSeparator(self.provider.count())
            self.provider.addItem(label, key)
        self.workspace = QtWidgets.QComboBox()
        self.codex_method = QtWidgets.QComboBox()
        self.codex_method.addItem("Use saved login", "connect")
        self.codex_method.addItem("Switch account / browser", "chatgpt")
        self.codex_method.addItem("Sign in with device code", "chatgptDeviceCode")
        self.hint = QtWidgets.QLabel()
        self.hint.setWordWrap(True)
        self.persist = QtWidgets.QCheckBox("Use OS vault (leave key blank to reconnect)")
        self.secret = QtWidgets.QLineEdit()
        self.secret.setEchoMode(QtWidgets.QLineEdit.Password)
        self.api_model = QtWidgets.QLineEdit()
        self.api_model.setPlaceholderText("Optional model ID (blank to discover)")
        self.url = QtWidgets.QLineEdit()
        self.url.setPlaceholderText("Base URL, e.g. https://host.example/v1")
        self.url.textEdited.connect(lambda _: self.secret.clear())
        self.timeout = QtWidgets.QSpinBox()
        self.timeout.setRange(5, 300)
        self.timeout.setSuffix(" s")
        self.request_id = QtWidgets.QLineEdit()
        self.request_id.setPlaceholderText("Existing Higgsfield request UUID")
        self.connect_button = QtWidgets.QPushButton()
        self.connect_button.clicked.connect(self.connect_account)
        self.result = ui.Notice()
        self.disconnect_button = QtWidgets.QPushButton("Disconnect")
        self.disconnect_button.clicked.connect(self.disconnect_account)
        self.usage = QtWidgets.QLabel()
        self.usage.setWordWrap(True)
        self.chat.usage.connect(self.update_usage)
        self.usage_link = QtWidgets.QPushButton("ChatGPT usage")
        self.usage_link.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(
            QtCore.QUrl("https://chatgpt.com/settings/usage")))
        self.model_label = QtWidgets.QLabel("Local model ID")
        self.model = QtWidgets.QComboBox()
        self.model.setEditable(True)
        self.cloud = QtWidgets.QComboBox()
        self.cloud.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.share = QtWidgets.QCheckBox("Share selected node names and classes")
        self.share.setChecked(self.prefs.value("share", False, type=bool))
        self.save = QtWidgets.QPushButton("Save settings")
        self.save.clicked.connect(lambda: self.apply(True))
        for control in (self.provider, self.hint, self.workspace, self.codex_method, self.url, self.api_model, self.secret, self.persist, self.timeout, self.request_id, self.connect_button,
                        self.result, self.disconnect_button, self.usage, self.usage_link,
                        self.model_label, self.model, self.cloud, self.share, self.save,
                        QtWidgets.QLabel("Version: " + __version__)):
            labels = {self.provider: "Provider", self.workspace: "Workspace", self.url: "Endpoint URL",
                      self.api_model: "Model ID", self.secret: "API credential", self.timeout: "Timeout",
                      self.request_id: "Job ID", self.cloud: "Available models", self.codex_method: "Sign-in method"}
            if control in labels:
                field = QtWidgets.QGroupBox(labels[control])
                QtWidgets.QVBoxLayout(field).addWidget(control)
                control.setProperty("labelled", True)
                form.addWidget(field)
            else:
                form.addWidget(control)
        form.addWidget(QtWidgets.QLabel(BUILD))
        project = QtWidgets.QLabel('Project: <a style="color:#80dfd2" href="https://github.com/dukbyte/NukeMCP">NukeMCP on GitHub</a>')
        project.setOpenExternalLinks(True)
        project.setWordWrap(True)
        form.addWidget(project)
        for combo in self.findChildren(QtWidgets.QComboBox):
            combo.setMinimumContentsLength(4)
            combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.persist.setText("Remember key")
        self.persist.setToolTip("Save a verified API key in your OS vault. Leave the field blank to reconnect.")
        self.share.setText("Share selection")
        self.share.setToolTip("Send up to 50 selected node names and classes with each request.")
        self.save.setToolTip("Use these settings for a new conversation.")
        self.connect_button.setToolTip("Connect this provider for chat inside Nuke.")
        self.disconnect_button.setToolTip("Disconnect the selected provider and remove any saved API key.")
        form.addStretch()
        self.job = None
        self.accounts = {}
        self.default = os.getenv("NUKEMCP_PROVIDER", "chatgpt").lower()
        key = self.prefs.value("provider", self.default)
        if key == "gemini_web":
            key = "antigravity"
        self.provider.setCurrentIndex(max(0, self.provider.findData(key)))
        self.provider.currentIndexChanged.connect(self.populate)
        self.populate()
        self.apply(False)
        self.tabs.setCurrentIndex(requested_tab)

    def navigate(self, index):
        self.tabs.setCurrentIndex(index)
        self.mark_tab(index)

    def mark_tab(self, index):
        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "nav_buttons"):
            widths = [b.minimumWidth() for b in self.nav_buttons]
            columns = 5 if self.width() >= sum(widths) + 26 else 3
            if self.width() < sum(max(widths[i::3]) for i in range(3)) + 18:
                columns = 2
            if columns != getattr(self, "_columns", 3):
                self._columns = columns
                for button in self.nav_buttons:
                    self.nav_grid.removeWidget(button)
                for i, button in enumerate(self.nav_buttons):
                    self.nav_grid.addWidget(button, i // columns, i % columns)

    def registrations(self):
        entries = json.loads(self.prefs.value("chatgpt/registrations", "[]"))
        legacy = json.loads(self.prefs.value("registration", "{}"))
        if legacy.get("client") and not any(item["client"] == legacy["client"] for item in entries):
            entries.append(legacy)
        return entries

    def remember(self, record, active):
        entries = self.registrations()
        for index, previous in enumerate(entries):
            if previous["client"] == record["client"]:
                entries[index] = record
                break
        else:
            entries.append(record)
        self.prefs.setValue("chatgpt/registrations", json.dumps(entries))
        if active:
            self.prefs.setValue("chatgpt/active", record["client"])
        self.prefs.sync()

    def update_usage(self, info):
        self.usage.setText("Last ChatGPT request: {:,} tokens".format(info["tokens"]))

    def populate(self):
        key = self.provider.currentData()
        self.workspace.setVisible(key == "chatgpt")
        self.codex_method.setVisible(key == "codex")
        if key == "chatgpt":
            self.workspace.clear()
            self.workspace.addItem("Add account or workspace", "")
            for i, item in enumerate(self.registrations(), 1):
                self.workspace.addItem("Saved workspace %d (...%s)" % (i, item["client"][-6:]), item["client"])
            self.workspace.setCurrentIndex(max(0, self.workspace.findData(self.prefs.value("chatgpt/active", ""))))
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
        self.persist.setVisible(key in KEYS)
        self.persist.setChecked(self.prefs.value(key + "/vault", False, type=bool))
        self.secret.setVisible(key in KEYS or key in COMPATIBLE)
        self.secret.setPlaceholderText("Key ID:secret" if media else "Optional bearer key" if key == "custom" else "API key for this session")
        self.request_id.setVisible(media)
        self.connect_button.setVisible(not local)
        self.connect_button.setText("Connect ChatGPT" if key == "chatgpt" else "Connect " + PROVIDERS[key].split(" (")[0].split(" /")[0])
        if media:
            self.connect_button.setText("Check job")
        if key in WEB:
            self.connect_button.setText("Use browser handoff")
        if key == "google":
            self.connect_button.setText("Choose OAuth file")
        if key in COMPATIBLE:
            self.connect_button.setText("Use provider")
        self.disconnect_button.setVisible(linked or (key in KEYS and self.persist.isChecked()))
        self.usage.setVisible(key in ("chatgpt", "codex"))
        self.usage_link.setVisible(key == "chatgpt")
        self.model_label.setVisible(local)
        self.model.setVisible(local)
        self.share.setVisible(not media and key != "higgs_mcp")
        self.cloud.setVisible(linked and not media and key not in WEB and key != "higgs_mcp")
        self.result.display(("Configured" if key in COMPATIBLE or key in WEB else "Connected") if linked else "")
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
        elif key == "antigravity":
            self.hint.setText("Use Google's installed Antigravity agent (agy acp). Sign in once with Google "
                              "if prompted. Replies stay in Nuke. Your agent settings and hooks may apply.")
        elif key == "codex":
            self.hint.setText("Requires Codex on this workstation and workspace permission. "
                              "Choose your Business workspace when signing in. Codex manages a separate "
                              "saved login. Disconnect stops panel use but keeps that login.")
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
            self.hint.setText("Direct plan sharing requires an eligible account. For Business try ChatGPT / "
                              "Codex. For a workspace error, cancel and choose Add account or workspace.")
        elif media:
            self.hint.setText("Use a Higgsfield API key pair and a job ID. Check existing jobs only.")
        else:
            self.hint.setText("Leave model ID blank to list models or enter an exact ID to check it directly. API billing applies. Enter a key or set " + KEYS[key] +
                              " before starting Nuke. Use the vault checkbox to remember a validated key.")

        for field in self.findChildren(QtWidgets.QWidget):
            if field.property("labelled"):
                field.parentWidget().setVisible(not field.isHidden())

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
            job.registration = next((r for r in self.registrations()
                                     if r["client"] == self.workspace.currentData()), {})
        elif key == "codex":
            job.method = self.codex_method.currentData()
            job.codex_login.connect(self.codex_prompt)
        elif key == "antigravity":
            self.result.display("Starting Antigravity...")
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
            job.persist = self.persist.isChecked()
            job.key = self.secret.text().strip()
            if job.persist and not job.key:
                try:
                    job.key = credential("api-" + key)
                except RuntimeError as error:
                    self.result.display(str(error), "Error")
                    return
            job.key = (job.key or os.getenv(KEYS[key], "")).strip()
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
        self.workspace.setEnabled(False)
        self.codex_method.setEnabled(False)
        self.result.display("Checking login. Complete sign-in if prompted." if key in BROWSER else "Checking credentials...")
        for widget in (self.provider, self.save, self.disconnect_button, self.chat.send, self.persist, self.secret, self.api_model):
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

    @QtCore.Slot(str, str)
    def codex_prompt(self, url, code):
        target = QtCore.QUrl(url)
        if target.scheme() != "https" or target.host() not in ("auth.openai.com", "chatgpt.com"):
            self.job.requestInterruption()
            self.result.display("Unexpected Codex sign-in URL.", "Error")
            return
        self.open_browser(url)
        if code:
            self.result.display("Enter this code only on the OpenAI device page: " + code)

    def open_browser(self, url):
        if self.job and QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromEncoded(url.encode())):
            self.result.display("Complete sign-in in your browser. If you see a workspace denial, "
                                "cancel here and select Add account or workspace." if self.job.provider == "chatgpt"
                                else "Complete sign-in in your browser, then return here.")
        elif self.job:
            self.job.requestInterruption()
            self.job.browser_failed = True

    def account_done(self):
        job, self.job = self.job, None
        self.workspace.setEnabled(True)
        self.codex_method.setEnabled(True)
        self.codex_method.setCurrentIndex(0)
        for widget in (self.provider, self.disconnect_button, self.chat.send, self.connect_button, self.persist, self.secret, self.api_model):
            widget.setEnabled(True)
        if job.provider in BROWSER:
            self.return_to_nuke()
        if job.failed or getattr(job, "cancelled", False) or getattr(job, "browser_failed", False):
            manual = self.api_model.text()
            if job.provider == "chatgpt" and job.registration:
                self.remember(job.registration, False)
            self.populate()
            self.api_model.setText(manual)
            self.result.display("Could not open your default browser." if getattr(job, "browser_failed", False)
                                else job.answer if job.failed else "Cancelled",
                                "Warning" if getattr(job, "cancelled", False) else "Error")
            return
        if job.provider == "chatgpt":
            self.remember(job.registration, True)
        elif job.provider in KEYS and job.provider != "higgsfield":
            self.prefs.setValue(job.provider + "/manual", job.selected)
        if job.provider in KEYS and getattr(job, "persist", False):
            try:
                credential("api-" + job.provider, "save", job.key)
                self.prefs.setValue(job.provider + "/vault", True)
            except RuntimeError as error:
                self.result.display(str(error), "Error")
                return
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
        if key in KEYS and self.prefs.value(key + "/vault", False, type=bool):
            try:
                credential("api-" + key, "delete")
                self.prefs.remove(key + "/vault")
            except RuntimeError as error:
                self.result.display(str(error), "Error")
                return
        self.accounts.pop(key, None)
        if key in ("chatgpt", "codex"):
            self.usage.clear()
        if self.chat.provider == key:
            self.apply(False)
        else:
            self.workspace_ui.sync()
        self.populate()
        if key in BROWSER:
            self.result.display("Disconnected locally. Revoke remote access in provider settings.", "Warning")

    def apply(self, save=True):
        if not self.chat.send.isEnabled():
            self.result.display("Wait for the current reply.", "Warning")
            return
        key = self.provider.currentData()
        local = key in LOCAL
        model = self.model.currentText().strip() if local else (self.cloud.currentData() if key in self.accounts else None)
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
        self.workspace_ui.new()
        self.chat.review_button.hide()
        self.chat.provider = key
        self.chat.model = model
        self.workspace_ui.sync()
        self.chat.key = self.accounts[key][0] if key in self.accounts else None
        self.chat.share = key not in ("higgsfield", "higgs_mcp") and self.share.isChecked()
        self.chat.web = WEB.get(key) if model else None
        self.chat.import_button.setVisible(bool(self.chat.web))
        self.chat.send.setText("Copy and open" if self.chat.web else "Send")
        label = model if local else self.cloud.currentText()
        if key == "custom" and model:
            label += " / " + self.chat.key["url"]
        self.chat.destination.setText(PROVIDERS[key] + " / " + label if model else "Try Create a Blur node, or choose a provider in Settings.")
        self.chat.entry.setPlaceholderText("Enter a request UUID" if key == "higgsfield" else "Describe what you want to make...")
        if key == "higgs_mcp":
            self.chat.entry.setPlaceholderText("Type tools to refresh")
        if save:
            self.tabs.setCurrentIndex(0)



def show(tab=0):
    try:
        _show(tab)
    except Exception as error:
        nuke.tprint("NukeMCP panel activation failed: " + type(error).__name__)


def _show(tab):
    global requested_tab
    requested_tab = tab
    for widget in QtWidgets.QApplication.allWidgets():
        if isinstance(widget, Assistant):
            widget.show()
            widget.tabs.setCurrentIndex(tab)
            child = widget
            while child.parentWidget():
                parent = child.parentWidget()
                if isinstance(parent, QtWidgets.QStackedWidget):
                    parent.setCurrentWidget(child)
                child = parent
            window = widget.window()
            if window is widget or window.parentWidget() is not None:
                window.show()
                window.raise_()
                window.activateWindow()
            (widget.chat.entry if tab == 0 else widget.tabs).setFocus()
            if tab == 1:
                widget.workspace_ui.refresh()
            return
    pane = nuke.getPaneFor("Properties.1")
    if pane is None:
        wrapper.addToPane()
    else:
        wrapper.addToPane(pane)


def register():
    global wrapper
    if getattr(nuke, "_nukemcp_registered", False) is True:
        return
    setattr(__main__, WIDGET, Assistant)
    wrapper = panels.registerWidgetAsPanel(WIDGET, "NukeMCP", PANEL_ID, True)
    icon = os.path.join(os.path.dirname(os.path.dirname(__file__)), "NukeMCP.png")
    icon = icon.replace(os.sep, "/") if os.path.isfile(icon) else "NukeMCP.png"
    menu = nuke.toolbar("Nodes").addMenu("NukeMCP", icon=icon)
    menu.addCommand("Chat", lambda: show(0))
    menu.addCommand("History", lambda: show(1))
    menu.addCommand("MCP", lambda: show(3))
    menu.addCommand("Review edit", ui.review_edit)
    menu.addSeparator()
    menu.addCommand("Settings", lambda: show(4))
    nuke._nukemcp_registered = True
