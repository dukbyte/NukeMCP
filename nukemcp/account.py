"""Codex app-server JSONL client. Codex owns the browser login and credentials."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time


def executable():
    binary = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if binary:
        return [binary]
    if os.name == "nt":
        node = shutil.which("node.exe")
        shim = shutil.which("codex.cmd")
        if node and shim:
            script = Path(shim).parent / "node_modules/@openai/codex/bin/codex.js"
            if script.is_file():
                return [node, str(script)]
    raise RuntimeError("Install Codex CLI on this computer and restart Nuke.")


def usage_text(info):
    if not info.get("account"):
        return "ChatGPT disconnected"
    lines = ["ChatGPT via Codex / " + (info["account"].get("planType") or "Connected")]
    if info.get("tokens") is not None:
        lines.append("Last NukeMCP request: {:,} tokens".format(info["tokens"]))
    for name in ("primary", "secondary"):
        window = info.get("limits", {}).get(name)
        if not window:
            continue
        minutes = window.get("windowDurationMins")
        label = ("%g h" % (minutes / 60)) if minutes else name
        used = window["usedPercent"]
        line = "%s: %s%% used, %s%% left" % (label, used, max(0, 100 - used))
        reset = window.get("resetsAt")
        if reset:
            remaining = max(0, int((reset - time.time() + 59) // 60))
            line += " / resets in %dh %dm" % divmod(remaining, 60) if remaining else " / refresh due"
        lines.append(line)
    if not info.get("limits"):
        lines.append("Rate limits unavailable")
    return "\n".join(lines)


class Session:
    def __init__(self, notice):
        self.notice = notice
        self.process = None
        self.serial = 0
        self.info = {}
        self.cancelled = False

    def stop(self):
        self.cancelled = True
        if self.process and self.process.poll() is None:
            self.process.kill()

    def send(self, message):
        self.process.stdin.write((json.dumps(message) + "\n").encode())
        self.process.stdin.flush()

    def read(self):
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("Codex stopped. Check the CLI version and connection.")
        event = json.loads(line)
        if "method" in event and "id" in event:
            self.send({"id": event["id"], "error": {"code": -32601, "message": "Unavailable"}})
            return {}
        return event

    def request(self, method, **params):
        self.serial += 1
        self.send(dict(id=self.serial, method=method, params=params))
        while True:
            event = self.read()
            if event.get("id") == self.serial:
                if "error" in event:
                    raise RuntimeError("Codex failed at " + method + ". Check login, model and CLI version.")
                return event["result"]

    def run(self, action, messages=None, model="", home=None):
        command = executable()
        home = Path(home) if home else Path.home() / ".nukemcp" / "codex"
        home.mkdir(mode=0o700, parents=True, exist_ok=True)
        env = dict(os.environ, CODEX_HOME=str(home.resolve()))
        for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "NUKEMCP_TOKEN",
                    "CODEX_API_KEY", "CODEX_THREAD_ID"):
            env.pop(key, None)
        with tempfile.TemporaryDirectory() as cwd:
            self.process = subprocess.Popen(command + ["app-server", "--forced-login-method", "chatgpt",
                "-c", "features.shell_tool=false", "-c", 'web_search="disabled"'],
                cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            timer = threading.Timer(600 if action in ("chatgpt", "chatgptDeviceCode") else 150, self.stop)
            timer.start()
            try:
                if self.cancelled:
                    raise RuntimeError("Cancelled")
                return self.exchange(action, messages, model, cwd)
            finally:
                timer.cancel()
                self.process.stdin.close()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
                self.process.stdout.close()

    def exchange(self, action, messages, model, cwd):
        self.request("initialize", clientInfo=dict(name="nukemcp", title="NukeMCP", version="0.4.0"))
        self.send(dict(method="initialized", params={}))
        if action == "logout":
            self.request("account/logout")
            return ""
        if action in ("chatgpt", "chatgptDeviceCode"):
            login = self.request("account/login/start", type=action)
            self.notice(login.get("authUrl") or login["verificationUrl"], login.get("userCode", ""))
            while True:
                event = self.read()
                data = event.get("params", {})
                if event.get("method") == "account/login/completed" and data.get("loginId") == login["loginId"]:
                    if not data.get("success"):
                        raise RuntimeError("Login failed. Retry using browser sign-in.")
                    break
        account = self.request("account/read", refreshToken=False).get("account")
        if not account or account["type"] != "chatgpt":
            if messages:
                raise RuntimeError("Select Connect in Settings to sign in with ChatGPT.")
            return ""
        self.info["account"] = {"planType": account.get("planType") or "Connected"}
        answer = self.turn(messages, model, cwd) if messages else ""
        try:
            result = self.request("account/rateLimits/read")
            self.info["limits"] = result.get("rateLimits") or {}
        except RuntimeError:
            pass
        return answer

    def turn(self, messages, model, cwd):
        thread = self.request("thread/start", ephemeral=True, model=model or None, cwd=cwd,
            sandbox="read-only", approvalPolicy="never", developerInstructions=messages[0]["content"] +
            " Answer directly. Never use tools, inspect files or run commands.")
        thread_id = thread["thread"]["id"]
        self.request("turn/start", threadId=thread_id,
                     input=[dict(type="text", text=json.dumps(messages[1:]))])
        answer = ""
        while True:
            event = self.read()
            data = event.get("params", {})
            if data.get("threadId") != thread_id:
                continue
            method = event.get("method")
            if method == "thread/tokenUsage/updated":
                self.info["tokens"] = data["tokenUsage"]["total"]["totalTokens"]
            elif method == "item/completed" and data["item"]["type"] == "agentMessage":
                answer = data["item"]["text"]
            elif method == "turn/completed":
                if data["turn"]["status"] != "completed" or not answer:
                    raise RuntimeError("Codex could not answer. Check usage and model availability.")
                return answer
