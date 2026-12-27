import json
from . import agent, account, providers, connections, antigravity, codex_agent
from .providers import complete
from .graph import AUTO_ACTIONS, review

import nuke
try:
    from PySide6 import QtCore, QtWidgets, QtGui
except ImportError:
    from PySide2 import QtCore, QtWidgets, QtGui

from .bridge import COMMANDS, inspect_graph


class Reply(QtCore.QThread):
    delta = QtCore.Signal(str)
    login = QtCore.Signal(str)
    focus = QtCore.Signal()
    codex_login = QtCore.Signal(str, str)
    action = "chat"
    failed = False
    key = None
    tokens = None

    def run(self):
        try:
            if self.action == "connect":
                if self.provider == "chatgpt":
                    self.registration, self.key = account.authorize(
                        self.host, self.registration, self.login.emit, self.isInterruptionRequested, self.focus.emit)
                    self.choices = account.catalog(self.key)
                elif self.provider == "antigravity":
                    antigravity.Editor(self.isInterruptionRequested).run()
                    self.choices = [("Antigravity agent", "auto")]
                elif self.provider == "codex":
                    session = codex_agent.Session(self.codex_login.emit, self.isInterruptionRequested)
                    session.run(self.method)
                    self.choices = [("Codex / " + session.info["account"]["planType"], "auto")]
                elif self.provider in ("google", "higgs_mcp"):
                    self.key = connections.browser_login(self.provider, self.config, self.login.emit,
                                                         self.isInterruptionRequested, self.focus.emit)
                    if self.provider == "google":
                        self.choices = providers.models("google", self.key)
                    else:
                        self.summary = connections.higgs_tools(self.key)
                        self.choices = [("List tools", "tools")]
                elif self.provider == "higgsfield":
                    self.choices = [(providers.media_status(self.key, self.request_id), "status")]
                else:
                    self.choices = providers.models(self.provider, self.key, self.selected)
                if not self.choices:
                    raise RuntimeError("No compatible models returned for this account.")
            elif self.provider == "antigravity":
                self.answer = antigravity.Editor(self.isInterruptionRequested).run(self.messages)
            elif self.provider == "codex":
                session = codex_agent.Session(self.codex_login.emit, self.isInterruptionRequested)
                self.answer = session.run("chat", self.messages)
                self.tokens = session.info.get("tokens")
            elif self.provider == "chatgpt":
                self.answer, self.tokens = account.answer(self.key, self.model, self.messages, self.delta.emit)
            elif self.provider == "higgs_mcp":
                self.answer = connections.higgs_tools(self.key)
            elif self.provider == "higgsfield":
                self.answer = providers.media_status(self.key, self.messages[-1]["content"])
            else:
                self.answer = complete(self.provider, self.model, self.messages, self.key,
                                       self.delta.emit, self.effort, self.catalog)
        except RuntimeError as error:
            self.failed = True
            self.answer = str(error)
        except Exception as error:
            self.failed = True
            self.answer = "Check provider, model and credentials (%s)." % type(error).__name__


class Notice(QtWidgets.QLabel):
    def __init__(self):
        super().__init__()
        self.setTextFormat(QtCore.Qt.PlainText)
        self.setWordWrap(True)
        self.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.hide()

    def display(self, message, level=""):
        color = {"Error": "#ff7777", "Warning": "#ffda62"}.get(level)
        self.setStyleSheet(("color: %s; background: #242424; font-size: 14px; "
                            "font-weight: bold; padding: 7px; border-left: 3px solid %s;" %
                            (color, color)) if color else "")
        self.setText((level + "  " if level else "") + message)
        self.setVisible(bool(message))


workers = set()


class Composer(QtWidgets.QPlainTextEdit):
    submitted = QtCore.Signal()

    def keyPressEvent(self, event):
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter) and not (
                event.modifiers() & QtCore.Qt.ShiftModifier):
            self.submitted.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def setText(self, text):
        self.setPlainText(text)


class Chat(QtWidgets.QWidget):
    usage = QtCore.Signal(dict)
    changed = QtCore.Signal()
    reset = QtCore.Signal()
    tool = QtCore.Signal(str)
    exported = QtCore.Signal(str, str)

    def __init__(self):
        super().__init__()
        layout = QtWidgets.QVBoxLayout(self)
        self.destination = QtWidgets.QLabel()
        self.destination.setWordWrap(True)
        self.destination.setTextFormat(QtCore.Qt.PlainText)
        layout.addWidget(self.destination)
        self.notice = Notice()
        layout.addWidget(self.notice)
        shortcuts = QtWidgets.QHBoxLayout()
        shortcuts.setSpacing(2)
        layout.setContentsMargins(5, 5, 5, 5)
        for name, cmd, tip in (
                ("Nodes", "/nodes", "List the nodes in your current graph. Nothing is sent to the provider."),
                ("Selection", "/selection", "Show just the selected nodes and their types, here on this computer.")):
            button = QtWidgets.QPushButton(name)
            button.setToolTip(tip)
            button.clicked.connect(lambda checked=False, command=cmd: self.submit(command))
            shortcuts.addWidget(button)
        self.options = QtWidgets.QPushButton("More")
        self.options.setToolTip("Copy the last reply, edit your last request or clear the chat.")
        menu = QtWidgets.QMenu(self.options)
        menu.addAction("Copy last reply", lambda: self.last("assistant"))
        menu.addAction("Edit last request", lambda: self.last("user"))
        menu.addAction("Clear chat", lambda: self.submit("/clear"))
        self.options.setMenu(menu)
        shortcuts.addWidget(self.options)
        layout.addLayout(shortcuts)
        self.web = None
        self.import_button = QtWidgets.QPushButton("Import reply")
        self.import_button.setToolTip("Paste a reply copied from Claude in your browser.")
        self.import_button.clicked.connect(self.import_reply)
        self.import_button.hide()
        layout.addWidget(self.import_button)
        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log, 1)
        self.log.setPlaceholderText("What do you want to make?\n\nTry: Create a Blur node, or make a soft-focus Gizmo.")
        self.preview = QtWidgets.QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.hide()
        layout.addWidget(self.preview)
        self.review_button = QtWidgets.QPushButton("Review edit")
        self.review_button.clicked.connect(lambda: self.review_suggestion())
        self.review_button.hide()
        layout.addWidget(self.review_button)
        row = QtWidgets.QHBoxLayout()
        self.mode = QtWidgets.QComboBox()
        self.mode.addItems(["Auto", "Explain", "Nodes", "Gizmo", "Plugin"])
        self.mode.setToolTip("Auto creates nodes immediately for recognized commands. Explain only answers. Nodes lets you review proposals.")
        task = QtWidgets.QHBoxLayout()
        task.addWidget(QtWidgets.QLabel("Task"))
        task.addWidget(self.mode, 1)
        layout.addLayout(task)
        self.entry = Composer()
        self.entry.setFixedHeight(self.entry.fontMetrics().lineSpacing() * 3 + 14)
        self.entry.setToolTip("Enter sends your request. Shift+Enter adds a line.")
        self.entry.setPlaceholderText("Ask about your selection or type /nodes")
        row.addWidget(self.entry)
        self.send = QtWidgets.QPushButton("Send")
        self.send.setAutoDefault(False)
        row.addWidget(self.send)
        layout.addLayout(row)
        self.send.clicked.connect(self.submit)
        self.send.setToolTip("Auto runs recognized node creation commands locally. Other requests use the selected provider.")
        self.entry.submitted.connect(self.submit)
        self.history = []
        self.artifact = None
        self.task = "Auto"
        self.last_created = None

    def last(self, role):
        text = next((m["content"] for m in reversed(self.history) if m["role"] == role), "")
        if not text:
            self.notice.display("No message available yet.", "Warning")
        elif role == "assistant":
            QtWidgets.QApplication.clipboard().setText(text)
            self.notice.display("Reply copied.")
        else:
            self.entry.setPlainText(text)
            self.entry.setFocus()

    def save_tool(self):
        tool = self.artifact
        dialog = QtWidgets.QMessageBox(self)
        dialog.setWindowTitle("Review " + tool.name)
        dialog.setTextFormat(QtCore.Qt.PlainText)
        dialog.setText("Save " + tool.name + "/" + tool.filename + " in a new folder?")
        dialog.setInformativeText("Choose a destination after review. This only writes a file.")
        dialog.setDetailedText(tool.content)
        dialog.setStandardButtons(QtWidgets.QMessageBox.Save | QtWidgets.QMessageBox.Cancel)
        dialog.setDefaultButton(QtWidgets.QMessageBox.Cancel)
        if dialog.exec_() != QtWidgets.QMessageBox.Save:
            return
        parent = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose a folder for " + tool.name)
        if not parent:
            return
        try:
            path = tool.save(parent)
        except FileExistsError:
            self.notice.display("A folder with this name already exists. Choose another destination.", "Warning")
            return
        except OSError:
            self.notice.display("Could not save the tool. Check the destination permissions.", "Error")
            return
        self.review_button.hide()
        self.log.appendPlainText("Saved " + str(path))
        self.exported.emit(tool.name, tool.filename)

    def review_suggestion(self, *, direct=False):
        if self.artifact:
            self.save_tool()
            return
        self.review_button.hide()
        try:
            receipt = review.propose(nuke, self.suggestion)
            if receipt["state"] == "pending":
                if direct:
                    review.decide(nuke, True, receipt["id"])
                else:
                    review_edit()
            result = review.result(receipt["id"])
            created = (result.get("result") or {}).get("created", [])
            message = "Change " + result["state"]
            if created:
                message = "Created " + ", ".join(created)
                self.last_created = nuke.toNode(created[-1]) if len(created) == 1 else None
            elif result["state"] == "applied":
                self.last_created = None
            self.log.appendPlainText(message)
            self.tool.emit(message)
            return message
        except Exception as error:
            self.notice.display("Cannot apply suggestion: " + str(error), "Error")

    def run_local(self, text):
        if self.mode.currentText() not in ("Auto", "Nodes") or self.provider in ("higgs_mcp", "higgsfield"):
            return False
        previous = None
        if self.last_created is not None:
            try:
                name = self.last_created.fullName()
                if nuke.toNode(name) == self.last_created:
                    previous = name
            except (RuntimeError, ValueError, ReferenceError):
                self.last_created = None
        def selected():
            nodes = nuke.selectedNodes()
            return nodes[0].fullName() if len(nodes) == 1 else None

        try:
            plan = agent.local_plan(text, previous, selected)
        except (ValueError, RuntimeError) as error:
            self.notice.display(str(error), "Warning")
            self.entry.setPlainText(text)
            return True
        if not plan:
            return False
        self.task = self.mode.currentText()
        self.history.append(dict(role="user", content=text))
        self.suggestion = plan
        edits = plan.get("edits", [plan])
        # A direct command from the artist may add nodes in Auto. This branch
        # never processes provider output, imported text or restored history.
        direct = self.task == "Auto" and all(e["action"] in ("create", "chain") for e in edits)
        message = self.review_suggestion(direct=direct)
        if not message:
            message = "No confirmed change. Check the graph before retrying."
        # Keep private host-generated names out of subsequent provider prompts.
        if not self.share and message.startswith("Created "):
            message = "Requested nodes created locally."
        self.history.append(dict(role="assistant", content=message))
        self.changed.emit()
        return True

    def submit(self, command=None):
        text = command if isinstance(command, str) else self.entry.toPlainText().strip()
        if not text or not self.send.isEnabled():
            return
        self.notice.hide()
        self.review_button.hide()
        if not isinstance(command, str):
            self.entry.clear()
        if text == "/clear":
            self.reset.emit()
            self.history.clear()
            self.log.clear()
            return
        self.artifact = None
        self.log.appendPlainText("You: " + text)
        if text == "/propose":
            self.log.appendPlainText('Example: /propose {"action":"create","target":"Blur"}')
        elif text.startswith("/propose "):
            try:
                receipt = review.propose(nuke, json.loads(text[9:]))
                if receipt["state"] == "pending":
                    review_edit()
                self.tool.emit("Manual proposal reviewed")
            except (TypeError, ValueError, KeyError) as error:
                self.notice.display("Invalid proposal: " + str(error), "Error")
        elif text.startswith("/"):
            if text[1:] in COMMANDS:
                result = inspect_graph(nuke, text[1:])
                if isinstance(result, list):
                    lines = [item["name"] + "   (" + item["class"] + ")" for item in result]
                    self.log.appendPlainText("\n".join(lines) or (
                        "No nodes selected." if text == "/selection" else "Your graph is empty."))
                else:
                    self.log.appendPlainText(json.dumps(result, indent=2))
                self.tool.emit(text + " completed")
            else:
                self.log.appendPlainText("Try /status, /nodes, /selection or /clear.")
        elif self.run_local(text):
            return
        elif self.provider == "higgs_mcp" and self.model and text.lower() != "tools":
            self.notice.display("Type tools to list your Higgsfield account tools. Generation is disabled.", "Warning")
        elif self.model:
            self.task = self.mode.currentText()
            try:
                context = inspect_graph(nuke, "selection")[:50] if self.share else []
                instructions = agent.instructions(context, str(nuke.NUKE_VERSION_STRING),
                                                  getattr(self, "gizmo", ""), self.task, text)
            except (OSError, ValueError, RuntimeError):
                self.notice.display("Cannot prepare the Nuke prompt. Check the plugin installation.", "Error")
                self.entry.setPlainText(text)
                return
            self.history.append(dict(role="user", content=text))
            if self.web:
                QtWidgets.QApplication.clipboard().setText(instructions + "\n\n" + text)
                if QtGui.QDesktopServices.openUrl(QtCore.QUrl(self.web)):
                    self.notice.display("Prompt copied. Paste it in the browser, then copy and import the reply.")
                else:
                    self.notice.display("Prompt copied. Open the provider website manually.", "Warning")
                return
            self.mode.setEnabled(False)
            self.worker = Reply()
            self.worker.auto_accept = review.auto_accept
            self.worker.build_request = self.task in ("Auto", "Nodes") and agent.wants_creation(text)
            self.worker.provider = self.provider
            self.worker.model = self.model
            self.worker.key = self.key
            self.worker.messages = [dict(role="system", content=instructions)] + self.history[-11:]
            self.worker.effort = getattr(self, "effort", "")
            self.worker.catalog = getattr(self, "catalog", None)
            self.worker.delta.connect(self.preview.insertPlainText)
            self.worker.delta.connect(self.preview.show)
            self.worker.finished.connect(self.receive)
            self.entry.setEnabled(False)
            self.send.setEnabled(False)
            self.send.setText("Waiting...")
            workers.add(self.worker)
            self.worker.finished.connect(release_worker)
            self.worker.start()
        else:
            self.notice.display("Connect a provider in Settings and save.", "Warning")

    def import_reply(self):
        text = QtWidgets.QApplication.clipboard().text().strip()
        if self.web and text:
            self.notice.hide()
            self.append_answer(text)

    def append_answer(self, text, fresh=False):
        self.review_button.hide()
        self.history.append(dict(role="assistant", content=text))
        self.changed.emit()
        self.show_reply(text, fresh)

    def show_reply(self, text, fresh=False):
        self.artifact = None
        self.reply_action = False
        self.review_button.hide()
        try:
            proposal = json.loads(text.strip().removeprefix("```json").removesuffix("```"))
        except (ValueError, TypeError, RecursionError):
            proposal = None
        if isinstance(proposal, list) and proposal and all(isinstance(item, dict) for item in proposal):
            proposal = {"action": "batch", "edits": proposal}
        if self.task == "Explain" or not isinstance(proposal, dict) or "action" not in proposal:
            self.log.appendPlainText("Assistant: " + text)
            return
        self.reply_action = True
        action = proposal["action"]
        if (self.task in ("Gizmo", "Plugin") and action != self.task.lower()) or (
                self.task == "Nodes" and action in ("gizmo", "plugin")):
            self.notice.display("The proposed change does not match the chosen task. Try a more specific request.", "Warning")
            return
        if action in ("gizmo", "plugin"):
            try:
                self.artifact = agent.generate(proposal)
            except (TypeError, ValueError) as error:
                self.notice.display("Cannot build this tool. " + str(error), "Error")
                return
            steps = " -> ".join(n["type"] for n in proposal["nodes"])
            self.log.appendPlainText("Draft: " + self.artifact.name + "\n" + steps + "\nPreview the file in Review, or save it below.")
            self.review_button.setText("Save " + action + "...")
            self.review_button.setToolTip("Preview the generated file and choose where to save it.")
        else:
            self.suggestion = proposal
            self.log.appendPlainText("Proposed edit: " + str(action) + " " + str(proposal.get("target", "")))
            if fresh and review.auto_accept and action in AUTO_ACTIONS:
                self.review_suggestion()
                return
            self.review_button.setText("Review edit")
            self.review_button.setToolTip("Check the proposed graph change and approve or reject it in Nuke.")
        self.review_button.show()

    def receive(self):
        self.preview.clear()
        self.preview.hide()
        self.mode.setEnabled(True)
        self.worker.key = None
        if self.worker.provider in ("chatgpt", "codex") and self.worker.tokens is not None:
            self.usage.emit({"tokens": self.worker.tokens})
        if self.worker.failed:
            self.history.pop()
        else:
            self.append_answer(self.worker.answer, fresh=getattr(self.worker, "auto_accept", False) is True)
        if self.worker.failed:
            self.notice.display(self.worker.answer, "Error")
        elif (getattr(self.worker, "build_request", False) is True and self.review_button.isHidden()
              and self.notice.isHidden() and not self.reply_action):
            self.notice.display("No action returned. Nothing was created. Try a direct command like Create a Blur node.", "Warning")
        self.send.setText("Send")
        self.entry.setEnabled(True)
        self.send.setEnabled(True)


def review_text(summary):
    plan = summary["plan"]
    action = plan["action"]
    lines = [action.replace("_", " ").title() + "   |   " + summary["client"]]
    if action == "roto":
        lines.append(summary["method"])
        if summary["mocha"]:
            lines.append("Connect Mocha Pro and prepare a contour for its Script Editor.")
        lines.append("%d vertices. The final edge closes automatically." % len(plan["points"]))
        if plan["snap"] != "off":
            lines.append("Sample local contrast near each vertex on the selected channel.")
    if action == "batch":
        for i, edit in enumerate(plan["edits"], 1):
            fields = ", ".join("%s: %s" % (k, v) for k, v in edit.items() if k != "action")
            lines.append("%d. %s   %s" % (i, edit["action"].title(), fields))
    for key, value in plan.items():
        if key in ("action", "edits", "points"):
            continue
        if isinstance(value, list):
            value = " -> ".join(map(str, value))
        elif isinstance(value, dict):
            value = ", ".join("%s = %s" % pair for pair in value.items())
        lines.append(key.title() + ": " + str(value))
    if "overwrite" in summary:
        lines.append("Overwrite file: " + summary["overwrite"])
    if "permission" in summary:
        lines.append("Caution: " + summary["permission"])
    if summary["queued"] > 1:
        lines.append("Requests waiting: " + str(summary["queued"]))
    return "\n".join(lines)


def review_edit():
    if not review.pending:
        nuke.message("No pending edit.")
        return
    plan, _, before = review.pending
    summary = review.describe()
    details = review_text(summary)
    if plan["action"] == "batch":
        for i, (edit, snapshot) in enumerate(zip(plan["edits"], before), 1):
            if edit["action"] in ("connect", "disconnect"):
                details += "\n%d. Current input: " % i + (snapshot[1].fullName() if snapshot[1] else "empty")
    if plan["action"] in ("connect", "disconnect"):
        details += "\nCurrent input: " + (before[1].fullName() if before[1] else "empty")
    try:
        if plan["action"] == "roto":
            prompt = QtWidgets.QMessageBox()
            prompt.setWindowTitle("Review roto contour")
            prompt.setTextFormat(QtCore.Qt.PlainText)
            prompt.setText(details)
            prompt.setDetailedText("\n".join("(%g, %g)" % tuple(p) for p in plan["points"]))
            prompt.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
            prompt.setDefaultButton(QtWidgets.QMessageBox.No)
            approve = prompt.exec_() == QtWidgets.QMessageBox.Yes
        else:
            approve = nuke.ask("Approve this NukeMCP request?\n" + details)
        result = review.decide(nuke, approve, summary["id"])
        if result and result.get("backend") == "mocha":
            from .roto import mocha_script
            dialog = QtWidgets.QMessageBox()
            dialog.setWindowTitle("Finish the contour in Mocha Pro")
            dialog.setText("Connected %s. Copy the contour script?" % result["created"][0])
            dialog.setInformativeText("Launch Mocha Pro from this node. Select the frame matching Nuke %d. "
                                      "Paste and run in Mocha's Script Editor, then save. No shape exists yet."
                                      % result["frame"])
            script = mocha_script(result)
            dialog.setDetailedText(script)
            dialog.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
            dialog.setDefaultButton(QtWidgets.QMessageBox.No)
            if dialog.exec_() == QtWidgets.QMessageBox.Yes:
                QtWidgets.QApplication.clipboard().setText(script)
        elif result and "created" in result:
            nuke.message("Created: " + ", ".join(result["created"]))
    except Exception as error:
        nuke.message("Edit failed: " + str(error) + "\nCheck the graph and undo any partial change.")


def release_worker():
    workers.difference_update([worker for worker in workers if worker.isFinished()])


status = "Bridge starting"


def start(bridge_status):
    global status
    status = bridge_status
    from . import panel
    panel.register()
