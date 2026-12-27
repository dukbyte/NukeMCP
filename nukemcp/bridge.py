"""Versioned, authenticated loopback RPC. Only dispatch touches the Nuke API."""
from concurrent.futures import Future, TimeoutError
import hmac
import json
import os
import queue
import re
import secrets
import socket
import socketserver
import threading

from .vault import bridge_token
from .graph import DESTRUCTIVE, review
from .operations import READS, inspect_graph, permission, record

COMMANDS = ("status", "nodes", "selection")
LIMIT = 1024 * 1024
CLIENT = "stdio-" + secrets.token_hex(6)


def settings():
    token = os.environ.get("NUKEMCP_TOKEN", "")
    try:
        port = int(os.environ.get("NUKEMCP_PORT", "54831"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ValueError("Invalid NUKEMCP_PORT") from None
    if not token:
        token = bridge_token(port)
    if len(token) < 32 or not token.isascii():
        raise ValueError("Set NUKEMCP_TOKEN or enable the OS vault bridge in MCP Integrations.")
    return ("127.0.0.1", port), token


def encode(value):
    return json.dumps(value, allow_nan=False, separators=(",", ":")).encode()


def mac(token, nonce, data):
    return hmac.digest(token.encode("ascii"), nonce + data, "sha256").hex().encode()


def read_line(stream, maximum):
    line = stream.readline(maximum + 1)
    if not line.endswith(b"\n") or len(line) > maximum:
        raise ValueError("Invalid bridge frame")
    return line[:-1]


class Handler(socketserver.StreamRequestHandler):
    timeout = 3

    def handle(self):
        nonce = secrets.token_hex(32).encode()
        try:
            self.wfile.write(nonce + b"\n")
            tag, payload = read_line(self.rfile, 16384).split(b" ", 1)
            if not hmac.compare_digest(tag, mac(self.server.token, b"request" + nonce, payload)):
                self.wfile.write(b"denied\n")
                return
            request = json.loads(payload)
            if not isinstance(request, dict) or set(request) != {"client", "command", "plan"}:
                raise ValueError
            client, command, args = request["client"], request["command"], request["plan"]
            if not re.fullmatch(r"(stdio|http|test)-[a-f0-9]{12}", client):
                raise ValueError
            if command not in READS + ("propose",):
                response = {"error": "Unknown command"}
            elif command == "propose" and (permission() == "read" or
                    (args.get("action") in DESTRUCTIVE and permission() != "destructive")):
                response = {"error": "Bridge permission denied"}
            else:
                pending = Future()
                self.server.jobs.put_nowait((command, args, client, pending))
                try:
                    response = pending.result(timeout=5)
                except TimeoutError:
                    pending.cancel()
                    response = {"error": "Nuke main thread busy. Inspect before retrying."}
            data = encode(response)
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, queue.Full, OSError):
            data = encode({"error": "Invalid request or bridge busy"})
        if len(data) > LIMIT:
            data = encode({"error": "Graph too large, try selection"})
        self.wfile.write(mac(self.server.token, b"response" + nonce, data) + b" " + data + b"\n")


class Bridge(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, address, token):
        if address[0] != "127.0.0.1":
            raise ValueError("Bridge requires IPv4 loopback")
        self.jobs = queue.Queue(maxsize=16)
        self.slots = threading.BoundedSemaphore(16)
        self.token = token
        super().__init__(address, Handler)
        threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True).start()

    def process_request(self, request, client_address):
        if self.slots.acquire(False):
            super().process_request(request, client_address)
        else:
            self.shutdown_request(request)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        # A client may disconnect while waiting. Never log request contents.
        pass

    def dispatch(self, nuke):
        try:
            command, args, client, pending = self.jobs.get_nowait()
        except queue.Empty:
            return
        if not pending.set_running_or_notify_cancel():
            return
        try:
            if command == "propose":
                value = review.propose(nuke, args, client)
            else:
                value = inspect_graph(nuke, command, args)
            result = {"result": value}
        except ValueError as error:
            result = {"error": str(error)}
        except Exception:
            result = {"error": "Nuke operation failed. Check host support and graph context."}
        record(command, "error" if "error" in result else "ok")
        pending.set_result(result)

    def close(self):
        self.shutdown()
        self.server_close()
        while not self.jobs.empty():
            self.jobs.get_nowait()[-1].cancel()


def call(command, plan=None, client=CLIENT, on_connect=None):
    address, token = settings()
    payload = encode(dict(client=client, command=command, plan=plan))
    with socket.create_connection(address, timeout=7) as sock:
        with sock.makefile("rb") as stream:
            nonce = read_line(stream, 65)
            if not re.fullmatch(b"[0-9a-f]{64}", nonce):
                raise RuntimeError("Unsupported bridge protocol. Update plugin and server together.")
            sock.sendall(mac(token, b"request" + nonce, payload) + b" " + payload + b"\n")
            line = read_line(stream, LIMIT + 66)
            if line == b"denied":
                raise RuntimeError("Authentication failed")
            tag, data = line.split(b" ", 1)
            if not hmac.compare_digest(tag, mac(token, b"response" + nonce, data)):
                raise RuntimeError("Authentication failed")
            if on_connect:
                on_connect()
            response = json.loads(data)
    if "error" in response:
        raise RuntimeError(response["error"])
    return response["result"]
