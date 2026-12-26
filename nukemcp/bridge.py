"""Small, review-gated loopback protocol shared with embedded Python."""
import hmac
import json
import logging
import os
import platform
import queue
import socket
import socketserver
import threading
from concurrent.futures import Future, TimeoutError

from .graph import review

COMMANDS = ("status", "nodes", "selection")
LIMIT = 1024 * 1024


def inspect_graph(nuke, command):
    if command == "status":
        return dict(version=nuke.NUKE_VERSION_STRING, python=platform.python_version(),
                    gui=nuke.GUI, studio=bool(nuke.env.get("studio")),
                    nukex=bool(nuke.env.get("nukex")))
    if command not in COMMANDS:
        raise ValueError("Unknown command")
    nodes = nuke.selectedNodes() if command == "selection" else nuke.allNodes()
    return [{"name": node.fullName(), "class": node.Class()} for node in nodes]


def settings():
    token = os.environ.get("NUKEMCP_TOKEN", "")
    if len(token) < 32 or not token.isascii():
        raise ValueError("Set NUKEMCP_TOKEN to a random ASCII secret of at least 32 characters")
    port = int(os.environ.get("NUKEMCP_PORT", "54831"))
    if not 1 <= port <= 65535:
        raise ValueError("Invalid NUKEMCP_PORT")
    return ("127.0.0.1", port), token


def encode(value):
    return json.dumps(value).encode() + b"\n"


class Handler(socketserver.StreamRequestHandler):
    timeout = 3

    def handle(self):
        try:
            request = json.loads(self.rfile.readline(4097))
            command = request["command"]
            if not hmac.compare_digest(request["token"], self.server.token):
                response = {"error": "Authentication failed"}
            elif command not in COMMANDS + ("propose",):
                response = {"error": "Unknown command"}
            else:
                pending = Future()
                self.server.jobs.put_nowait((command, request.get("plan"), pending))
                try:
                    response = pending.result(timeout=5)
                except TimeoutError:
                    pending.cancel()
                    response = {"error": "Nuke main thread busy"}
        except (ValueError, KeyError, TypeError, RecursionError, queue.Full, OSError):
            response = {"error": "Invalid request or bridge busy"}
        data = encode(response)
        if len(data) > LIMIT:
            data = encode({"error": "Graph too large, try selection"})
        self.wfile.write(data)


class Bridge(socketserver.TCPServer):
    def __init__(self, address, token):
        self.jobs = queue.Queue(maxsize=8)
        self.token = token
        super().__init__(address, Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def dispatch(self, nuke):
        # Called only by the GUI thread's timer.
        try:
            command, plan, pending = self.jobs.get_nowait()
        except queue.Empty:
            return
        if pending.set_running_or_notify_cancel():
            try:
                value = (review.propose(nuke, plan) if command == "propose"
                         else inspect_graph(nuke, command))
                result = {"result": value}
            except ValueError as error:
                result = {"error": str(error)}
            except Exception:
                logging.exception("NukeMCP inspection failed")
                result = {"error": "Inspection failed"}
            pending.set_result(result)


def call(command, plan=None):
    address, token = settings()
    with socket.create_connection(address, timeout=7) as sock:
        sock.sendall(encode(dict(token=token, command=command, plan=plan)))
        with sock.makefile("rb") as stream:
            response = json.loads(stream.readline(LIMIT + 1))
    if "error" in response:
        raise RuntimeError(response["error"])
    return response["result"]
