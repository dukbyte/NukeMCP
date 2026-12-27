"""Nuke as an ACP editor client. The official agent owns sign-in and replies."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time


class AuthRequired(RuntimeError):
    pass


def executable():
    name = "agy.exe" if os.name == "nt" else "agy"
    candidate = shutil.which(name)
    if candidate:
        return candidate
    if os.name == "nt" and os.getenv("LOCALAPPDATA"):
        path = Path(os.environ["LOCALAPPDATA"]) / "agy" / "bin" / name
        if path.is_file():
            return str(path)
    raise RuntimeError("Antigravity ACP needs Google's agy runtime on the Nuke workstation. "
                       "Install or update Antigravity CLI and restart Nuke, or choose Gemini API.")


class Editor:
    def __init__(self, interrupted=lambda: False):
        self.interrupted = interrupted
        self.sequence = 0
        self.text = []
        self.session = None

    def send(self, **data):
        self.proc.stdin.write((json.dumps(dict(jsonrpc="2.0", **data)) + "\n").encode())
        self.proc.stdin.flush()

    def call(self, method, **params):
        self.sequence += 1
        self.send(id=self.sequence, method=method, params=params)
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("Antigravity stopped or timed out. Check agy acp support and sign-in.")
            msg = json.loads(line)
            if "method" in msg and "id" in msg:
                if msg["method"] == "session/request_permission":
                    self.send(id=msg["id"], result={"outcome": {"outcome": "cancelled"}})
                else:
                    self.send(id=msg["id"], error={"code": -32601, "message": "Unavailable"})
                continue
            if msg.get("method") == "session/update":
                event = msg["params"]
                update = event["update"]
                if event["sessionId"] == self.session and update["sessionUpdate"] == "agent_message_chunk":
                    item = update["content"]
                    if item["type"] == "text":
                        self.text.append(item["text"])
            if msg.get("id") != self.sequence:
                continue
            if "error" in msg:
                code = msg["error"].get("code")
                if code == -32000:
                    raise AuthRequired("Reconnect to Antigravity from Settings.")
                raise RuntimeError("Antigravity %s failed (%s). Check account access and quota." % (method, code))
            return msg["result"]

    def initialize(self):
        data = self.call("initialize", protocolVersion=1, clientCapabilities={},
                         clientInfo={"name": "nukemcp", "version": "0.7.0"})
        if data.get("protocolVersion") != 1:
            raise RuntimeError("Unsupported Antigravity ACP version.")
        return data

    def exchange(self, cwd, messages=None):
        info = self.initialize()
        try:
            response = self.call("session/new", cwd=cwd, mcpServers=[])
        except AuthRequired:
            if messages or not any(m["id"] == "oauth-personal" for m in info.get("authMethods", [])):
                raise
            self.call("authenticate", methodId="oauth-personal")
            response = self.call("session/new", cwd=cwd, mcpServers=[])
        self.session = response["sessionId"]
        if not messages:
            return ""
        context = ("You are assisting an artist inside Nuke. Return NukeMCP JSON for graph actions without using tools, "
                   "terminal commands, files, or external integrations.\n" + messages[0]["content"] +
                   "\nConversation in Nuke:\n" + json.dumps(messages[1:]))
        result = self.call("session/prompt", sessionId=self.session, prompt=[dict(type="text", text=context)])
        if result.get("stopReason") != "end_turn" or not self.text:
            raise RuntimeError("Antigravity did not complete the reply. Check quota and permissions.")
        return "".join(self.text)

    def run(self, messages=None):
        env = os.environ.copy()
        for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
                     "NUKEMCP_TOKEN", "HF_CREDENTIALS"):
            env.pop(name, None)
        with tempfile.TemporaryDirectory() as cwd:
            self.proc = subprocess.Popen([executable(), "acp", "--sandbox", "--disable-telemetry"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                cwd=cwd, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            def monitor():
                deadline = time.monotonic() + 300
                while self.proc.poll() is None:
                    if time.monotonic() > deadline or self.interrupted():
                        self.proc.kill()
                        break
                    time.sleep(0.2)
            threading.Thread(target=monitor, daemon=True).start()
            try:
                return self.exchange(cwd, messages)
            finally:
                self.proc.stdin.close()
                try:
                    self.proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait()
                self.proc.stdout.close()
