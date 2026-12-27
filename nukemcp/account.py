"""Direct Sign in with ChatGPT. Tokens live only in the panel session."""
import base64
import ctypes
import hashlib
import json
import os
import secrets
import struct
import time
import threading
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .providers import ProviderError

AUTH = "auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
SCOPE = "chatgpt.tokens.use.direct"


def request(host, path, token=None, form=None, payload=None, delta=None):
    conn = HTTPSConnection(host, timeout=90)
    headers = {}
    body = None
    if hasattr(token, "current"):
        token = token.current()
    if token:
        headers["Authorization"] = "Bearer " + token
    if form:
        body = urlencode(form)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if payload:
        body = json.dumps(payload)
        headers["Content-Type"] = "application/json"
    try:
        conn.request("POST" if body else "GET", path, body, headers)
        response = conn.getresponse()
        if response.status != 200:
            step = {"/api/accounts/oauth/token": "token exchange", "/v1/models": "model list",
                    "/.well-known/jwks.json": "identity check", "/v1/responses": "chat"}[path]
            raise ProviderError(response, "ChatGPT " + step)
        if not payload:
            return json.load(response)
        for line in response:
            if line.startswith(b"data:"):
                data = line[5:].strip()
                if data == b"[DONE]":
                    break
                event = json.loads(data)
                if delta and event["type"] == "response.output_text.delta":
                    delta(event["delta"])
                if event["type"] == "response.completed":
                    return event["response"]
                if event["type"] in ("response.failed", "response.incomplete", "error"):
                    break
        raise RuntimeError("Incomplete ChatGPT response. Check usage or retry.")
    finally:
        conn.close()


def decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def verify_rsa(key, signed, signature):
    """Verify RS256 with Windows CNG or the optional cryptography library."""
    exponent, modulus = decode(key["e"]), decode(key["n"])
    if os.name != "nt":
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        public = rsa.RSAPublicNumbers(int.from_bytes(exponent, "big"), int.from_bytes(modulus, "big"))
        public.public_key().verify(signature, signed, padding.PKCS1v15(), hashes.SHA256())
        return
    bcrypt = ctypes.WinDLL("bcrypt.dll")
    alg, handle = ctypes.c_void_p(), ctypes.c_void_p()
    blob = struct.pack("<4sIIIII", b"RSA1", len(modulus)*8, len(exponent), len(modulus), 0, 0)
    blob += exponent + modulus
    try:
        if bcrypt.BCryptOpenAlgorithmProvider(ctypes.byref(alg), "RSA", None, 0):
            raise RuntimeError("Windows RSA provider unavailable.")
        if bcrypt.BCryptImportKeyPair(alg, None, "RSAPUBLICBLOB", ctypes.byref(handle), blob, len(blob), 0):
            raise RuntimeError("Invalid OpenAI signing key.")
        digest = hashlib.sha256(signed).digest()
        padding_info = ctypes.c_wchar_p("SHA256")
        if bcrypt.BCryptVerifySignature(handle, ctypes.byref(padding_info), digest, len(digest),
                                        signature, len(signature), 2):
            raise RuntimeError("OpenAI signature verification failed.")
    finally:
        if handle.value:
            bcrypt.BCryptDestroyKey(handle)
        if alg.value:
            bcrypt.BCryptCloseAlgorithmProvider(alg, 0)


def identity(token, client, nonce):
    head, body, sig = token.split(".")
    header = json.loads(decode(head))
    if header["alg"] != "RS256":
        raise RuntimeError("Unsupported OpenAI signing algorithm.")
    keys = request(AUTH, "/.well-known/jwks.json")["keys"]
    key = next(k for k in keys if k.get("kid") == header["kid"] and k["kty"] == "RSA")
    verify_rsa(key, (head + "." + body).encode(), decode(sig))
    claims = json.loads(decode(body))
    audience = claims["aud"]
    audience = audience if isinstance(audience, list) else [audience]
    if (claims["iss"] != "https://" + AUTH or client not in audience or
            claims.get("azp", client) != client or (len(audience) > 1 and "azp" not in claims) or
            claims["exp"] <= time.time() or claims["nonce"] != nonce or not claims["sub"]):
        raise RuntimeError("OpenAI identity did not match this login.")
    return claims["sub"]


class ReturnHandler(BaseHTTPRequestHandler):
    timeout = 2

    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != self.server.ticket:
            self.send_error(403)
            return
        self.server.focus()
        self.server.done = True
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Check NukeMCP in Nuke. You may close this tab.")


def return_button(focus):
    listener = HTTPServer(("127.0.0.1", 0), ReturnHandler)
    listener.ticket = "/" + secrets.token_urlsafe(32)
    listener.focus = focus
    listener.done = False
    listener.timeout = 1
    url = "http://127.0.0.1:%d%s" % (listener.server_port, listener.ticket)

    def listen():
        with listener:
            deadline = time.monotonic() + 90
            while not listener.done and time.monotonic() < deadline:
                listener.handle_request()
    threading.Thread(target=listen, daemon=True).start()
    return '<form method="post" action="%s"><button>Return to Nuke</button></form>' % url


class Callback(BaseHTTPRequestHandler):
    timeout = 3

    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        params = parse_qs(url.query, keep_blank_values=True)
        if (self.headers.get_all("Host") != ["127.0.0.1:%d" % self.server.server_port]
                or url.netloc or url.scheme or url.fragment or any(len(v) != 1 for v in params.values())
                or ("code" in params and (not params["code"][0] or "error" in params))):
            self.send_error(400)
            return
        if url.path != "/auth/callback" or params.get("state") != [self.server.state]:
            self.send_error(400)
            return
        self.server.result = params
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        button = return_button(self.server.focus) if self.server.focus else ""
        page = """<!doctype html><title>NukeMCP</title>
        <style>body{font:18px system-ui;background:#171b20;color:#e6ebef;text-align:center;padding:12vh 1rem}
        h1{color:#50dfc6}button{background:#50dfc6;color:#102635;font:bold 17px system-ui;
        border:0;border-radius:8px;padding:14px 24px;cursor:pointer}small{color:#adb6c0}</style>
        <h1>NukeMCP</h1><p>Browser step complete. Check the connection in Nuke.</p>
        %s<p><small>If Nuke stays in the background, switch to it manually.
        You can close this tab.</small></p>""" % button
        self.wfile.write(page.encode())


def authorize(host_id, registration, launch, cancelled, focus=None):
    verifier = secrets.token_urlsafe(64)
    nonce = secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.focus = focus
        server.state = secrets.token_urlsafe(32)
        server.timeout = 0.4
        server.result = None
        redirect = "http://127.0.0.1:%d/auth/callback" % server.server_port
        options = dict(client_id=registration.get("client", "dynamic_agent_client"),
                       ext_agent_host_id=host_id, response_type="code", redirect_uri=redirect,
                       scope="openid profile email offline_access resource.invoke " + SCOPE,
                       resource=RESOURCE, state=server.state, nonce=nonce,
                       code_challenge_method="S256", code_challenge=challenge)
        if not registration:
            options["agent_name_hint"] = "NukeMCP"
        launch("https://" + AUTH + "/api/accounts/authorize?" + urlencode(options))
        end = time.monotonic() + 300
        while server.result is None:
            if cancelled() or time.monotonic() > end:
                raise RuntimeError("Sign-in cancelled or timed out. Try again.")
            server.handle_request()
        params = server.result
    client = params.get("client_id", [registration.get("client")])[0]
    if "3p_login_workspace_scope_denied" in params.get("error", []) + params.get("error_code", []):
        raise RuntimeError("This registration belongs to another workspace. Select Add account or workspace. "
                           "If it is still denied, check access with your workspace admin.")
    if ("error" in params or not client or client == "dynamic_agent_client" or
            client != registration.get("client", client) or not params.get("code")):
        raise RuntimeError("ChatGPT did not authorize this app. Check eligibility and consent.")
    try:
        data = request(AUTH, "/api/accounts/oauth/token", form=dict(
            grant_type="authorization_code", client_id=client, code=params["code"][0],
            code_verifier=verifier, redirect_uri=redirect, resource=RESOURCE))
    except ProviderError as error:
        if error.code == "invalid_grant" and not registration:
            registration["client"] = client
        raise
    subject = identity(data["id_token"], client, nonce)
    if subject != registration.get("subject", subject):
        raise RuntimeError("ChatGPT returned a different account. Sign in with the original account.")
    if SCOPE not in data.get("scope", "").split():
        raise RuntimeError("ChatGPT sign-in succeeded but plan usage permission was not granted.")
    from .session import Grant

    def renew(value):
        return request(AUTH, "/api/accounts/oauth/token", form=dict(
            grant_type="refresh_token", client_id=client, resource=RESOURCE, refresh_token=value))

    return dict(client=client, subject=subject), Grant(data, renew)


def catalog(token):
    data = request("api.openai.com", "/v1/models", token)
    return [(m.get("display_name") or m["slug"], m["slug"]) for m in data["models"]
            if m.get("visibility") == "list"]


def answer(token, model, messages, delta=None):
    result = request("api.openai.com", "/v1/responses", token, delta=delta, payload=dict(
        model=model, stream=True, store=False, instructions=messages[0]["content"], input=messages[1:]))
    text = "\n".join(c["text"] for item in result["output"] for c in item.get("content", [])
                     if c["type"] == "output_text")
    if not text:
        raise RuntimeError("ChatGPT returned no text.")
    return text, (result.get("usage") or {}).get("total_tokens")
