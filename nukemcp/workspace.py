"""History and read-only proposal inspection for the Nuke dock."""
import json
from datetime import datetime

from . import ui
from .ui import QtWidgets as W, QtCore
from .history import History


class Workspace:
    def __init__(self, dock, providers):
        self.dock, self.chat = dock, dock.chat
        self.store = History()
        self.item = {}
        self.title = W.QLabel()
        self.title.setWordWrap(True)
        self.title.setTextFormat(QtCore.Qt.PlainText)
        self.chat.layout().insertWidget(0, self.title)
        self.chat.changed.connect(self.save)
        self.chat.reset.connect(self.new)
        self.chat.tool.connect(self.tool)
        self.chat.exported.connect(self.exported)
        self.chat.layout().insertWidget(1, self.controls(providers))
        page = W.QWidget()
        dock.tabs.addTab(page, "History")
        box = W.QVBoxLayout(page)
        self.search, self.gizmo = W.QLineEdit(), W.QLineEdit()
        self.search.setPlaceholderText("Search history")
        self.gizmo.setPlaceholderText("Filter by Gizmo")
        self.provider = W.QComboBox()
        self.provider.addItem("All providers", "")
        for key, name in providers.items():
            self.provider.addItem(name, key)
        self.rows = W.QListWidget()
        for widget in (self.search, self.provider, self.gizmo, self.rows):
            box.addWidget(widget)
        self.search.returnPressed.connect(self.refresh)
        self.gizmo.returnPressed.connect(self.refresh)
        self.provider.activated.connect(self.refresh)
        actions = W.QGridLayout()
        for i, name in enumerate(("Search", "Open", "Rename", "Gizmo", "Duplicate", "Export", "Delete")):
            button = W.QPushButton(name)
            button.setToolTip({
                "Search": "Search saved chats with the current filters.",
                "Open": "Continue this conversation.",
                "Rename": "Change the title in your history.",
                "Gizmo": "Set the tool name, version and file reference.",
                "Duplicate": "Make an independent copy before trying another version.",
                "Export": "Save the conversation to a new JSON file.",
                "Delete": "Permanently remove the selected conversation after confirmation.",
            }[name])
            button.clicked.connect(lambda checked=False, a=name: self.act(a))
            actions.addWidget(button, i // 2, i % 2)
        box.addLayout(actions)
        review = W.QWidget()
        dock.tabs.addTab(review, "Review")
        box = W.QVBoxLayout(review)
        self.auto = W.QCheckBox("Auto-accept edits")
        self.auto.setToolTip("Apply new routine edits from Chat and authenticated MCP clients for this Nuke session.")
        self.auto.setChecked(ui.review.auto_accept)
        self.auto.clicked.connect(self.toggle_auto)
        box.addWidget(self.auto)
        note = W.QLabel("Applies to all connected agents until you turn it off or quit Nuke. "
                        "Delete, save, grouping and capture still need approval.")
        note.setWordWrap(True)
        box.addWidget(note)
        self.details = W.QPlainTextEdit()
        self.details.setReadOnly(True)
        box.addWidget(self.details)
        for label, fn in (("Refresh", self.refresh), ("Review next edit", self.review_next)):
            button = W.QPushButton(label)
            button.setToolTip("Reload the queue and draft." if label == "Refresh" else "Inspect the next change and approve or reject it.")
            button.clicked.connect(fn)
            box.addWidget(button)
        dock.tabs.currentChanged.connect(self.refresh)
        self.queue_state = ()
        self.timer = QtCore.QTimer(self.details)
        self.timer.timeout.connect(self.sync_review)
        self.timer.start(500)

    def toggle_auto(self, enabled):
        if enabled:
            enabled = ui.nuke.ask(
                "Allow Chat and all connected MCP agents to change nodes and replace connections "
                "without asking for the rest of this Nuke session? This applies to every open script. "
                "Existing pending edits still need review.")
        ui.review.auto_accept = bool(enabled)
        self.sync_review()

    def sync_review(self):
        self.auto.setChecked(ui.review.auto_accept)
        self.dock.auto_banner.setVisible(ui.review.auto_accept)
        if self.dock.tabs.currentIndex() == 2:
            ui.review.expire()
            state = tuple(ui.review.queue)
            if state != self.queue_state:
                self.queue_state = state
                self.refresh()

    def review_next(self):
        ui.review_edit()
        self.refresh()

    def controls(self, providers):
        widget = W.QWidget()
        box = W.QHBoxLayout(widget)
        box.setContentsMargins(0, 0, 0, 0)
        self.source, self.model, self.effort = W.QComboBox(), W.QComboBox(), W.QComboBox()
        for combo in (self.source, self.model, self.effort):
            combo.setMinimumContentsLength(2)
            combo.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            box.addWidget(combo)
        self.source.setToolTip("Switch between connected providers. Add a provider in Settings.")
        self.effort.setToolTip("Choose the reasoning effort for this model.")
        self.names = providers
        self.source.activated.connect(self.switch)
        self.model.activated.connect(self.switch)
        self.effort.activated.connect(self.set_effort)
        button = W.QPushButton("New")
        button.setToolTip("Start a new conversation. Earlier messages remain in History.")
        button.clicked.connect(self.new)
        box.addWidget(button)
        return widget

    def sync(self):
        c, d = self.chat, self.dock
        self.source.clear()
        for key in dict.fromkeys([c.provider] + list(d.accounts) + ["ollama", "lmstudio"]):
            self.source.addItem(self.names[key], key)
        self.model.clear()
        c.catalog = d.accounts.get(c.provider, (None, []))[1]
        for label, model in c.catalog or [(c.model or "Settings", c.model)]:
            self.model.addItem(label, model)
        self.model.setCurrentIndex(max(0, self.model.findData(c.model)))
        caps = c.catalog.capabilities(c.model) if hasattr(c.catalog, "capabilities") else {}
        self.model.setToolTip(json.dumps(caps, indent=2) if caps else "Capabilities unavailable")
        levels = c.catalog.levels(c.model) if c.provider == "anthropic" and hasattr(c.catalog, "levels") else []
        self.effort.clear()
        self.effort.addItems(["Auto"] + levels)
        self.effort.setVisible(bool(levels))
        if not levels:
            self.model.setToolTip(self.model.toolTip() + "\nNo advertised effort control.")
        self.effort.setCurrentText(d.prefs.value(self.slot(), "Auto"))
        self.set_effort()

    def slot(self):
        return "%s/%s/effort" % (self.chat.provider, self.chat.model)

    def set_effort(self):
        value = self.effort.currentText()
        self.chat.effort = "" if value == "Auto" else value
        self.dock.prefs.setValue(self.slot(), value)

    def switch(self):
        d = self.dock
        if not self.chat.send.isEnabled():
            self.sync()
            return
        key = self.source.currentData()
        d.provider.setCurrentIndex(d.provider.findData(key))
        if key == self.chat.provider:
            d.cloud.setCurrentIndex(d.cloud.findData(self.model.currentData()))
        if key in ("custom", "opencode") or (key not in d.accounts and (key not in ("ollama", "lmstudio") or not d.model.currentText())):
            d.tabs.setCurrentIndex(4)
            self.sync()
            return
        d.apply(True)

    def new(self):
        if self.chat.send.isEnabled():
            self.item = {}
            self.title.setText("New conversation")
            self.chat.history.clear()
            self.chat.entry.clear()
            self.chat.artifact = None
            self.chat.last_created = None
            self.chat.task = "Auto"
            self.chat.mode.setCurrentIndex(0)
            self.chat.gizmo = ""
            self.chat.log.clear()
            self.chat.review_button.hide()

    def exported(self, name, filename):
        if filename.endswith(".gizmo"):
            self.item["gizmo"] = name
            self.chat.gizmo = name
        self.item["reference"] = name + "/" + filename
        self.tool("Saved " + self.item["reference"])

    def tool(self, name):
        self.item.setdefault("tools", []).append(name)
        self.save()

    def save(self):
        c = self.chat
        if not c.history and not self.item.get("tools"):
            return
        self.item.setdefault("title", c.history[0]["content"][:60] if c.history else "Nuke tools")
        self.item.update(provider=c.provider, model=c.model or "", messages=c.history)
        secrets = []
        for token, _ in self.dock.accounts.values():
            if isinstance(token, dict):
                secrets.extend([token.get("token"), token.get("Authorization", "").removeprefix("Bearer ")])
                token = getattr(token, "grant", None)
            secrets.extend([token, getattr(token, "access", None), getattr(token, "refresh", None)])
        try:
            self.store.save(self.item, secrets)
            self.title.setText(self.item["title"])
        except Exception:
            c.notice.display("Could not save local history.", "Warning")

    def refresh(self):
        try:
            if self.dock.tabs.currentIndex() == 2:
                pending = ui.review_text(ui.review.describe()) if ui.review.pending else "No pending edit"
                answers = [m["content"] for m in self.chat.history if m["role"] == "assistant"]
                if self.chat.artifact:
                    answers = [self.chat.artifact.content]
                self.details.setPlainText(pending + "\n\n" + "\n\n".join(answers))
                return
            if self.dock.tabs.currentIndex() != 1:
                return
            self.rows.clear()
            self.items = self.store.find(self.search.text(), self.provider.currentData(), self.gizmo.text())
            for x in self.items:
                date = datetime.fromtimestamp(x["updated"]).strftime("%Y-%m-%d %H:%M")
                self.rows.addItem("  ".join([date, x["title"], x["provider"], x["model"], x["gizmo"], x["version"]]))
        except Exception:
            W.QMessageBox.warning(self.dock, "NukeMCP", "History or review unavailable.")

    def act(self, action):
        if action == "Search":
            return self.refresh()
        if self.rows.currentRow() < 0 or not self.chat.send.isEnabled():
            return
        x = self.items[self.rows.currentRow()]
        active = self.item.get("id") == x["id"]
        try:
            if action == "Open":
                if (x["provider"], x["model"]) != (self.chat.provider, self.chat.model or ""):
                    if not ui.nuke.ask("Continue using the current destination? Future sends may include this history."):
                        return
                self.new()
                self.item = x
                self.chat.history = list(x["messages"])
                self.chat.gizmo = x["gizmo"] + " " + x["version"]
                self.title.setText(x["title"])
                messages = self.chat.history
                last_answer = bool(messages and messages[-1]["role"] == "assistant")
                prior = messages[:-1] if last_answer else messages
                self.chat.log.setPlainText("\n".join(x["tools"] + [m["role"] + ": " + m["content"] for m in prior]))
                if last_answer:
                    self.chat.show_reply(messages[-1]["content"])
                self.dock.tabs.setCurrentIndex(0)
                return
            if action == "Delete":
                if ui.nuke.ask("Delete this conversation permanently?"):
                    self.store.delete(x["id"])
                    if active:
                        self.new()
            elif action == "Export":
                path, _ = W.QFileDialog.getSaveFileName(self.dock, "Export", "conversation.json")
                if path:
                    with open(path, "x", encoding="utf8") as f:
                        json.dump(x, f, indent=2)
            else:
                if action == "Duplicate":
                    x = dict(x, title=x["title"] + " (copy)")
                    del x["id"], x["created"]
                    active = False
                else:
                    x = dict(x)
                    for field in (["title"] if action == "Rename" else ["gizmo", "version", "reference"]):
                        x[field], ok = W.QInputDialog.getText(self.dock, "Conversation", field, text=x[field])
                        if not ok:
                            return
                self.store.save(x)
                if active:
                    self.item = x
                    self.chat.gizmo = x["gizmo"] + " " + x["version"]
                    self.title.setText(x["title"])
            self.refresh()
        except Exception:
            W.QMessageBox.warning(self.dock, "NukeMCP", "History action failed. Check permissions or choose a new file.")
