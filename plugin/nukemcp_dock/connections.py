"""Provider connections that do not use the standard API key model list."""
import base64
import hashlib
import json
import secrets
import time
from http.client import HTTPSConnection
from http.server import HTTPServer
from urllib.parse import urlencode, urlsplit

from .account import Callback
from .providers import ProviderError

ZEN = "https://opencode.ai/inference/openai/v1"
HIGGS = "mcp.higgsfield.ai"
RESOURCE = "https://" + HIGGS + "/mcp"


def endpoint(value):
    value = value.strip()
    if any(ord(c) < 33 or c == chr(92) for c in value):
        raise RuntimeError("Invalid URL characters.")
    try:
        url = urlsplit(value)
        host = url.hostname
        port = url.port
    except ValueError:
        raise RuntimeError("Check the host and port.")
    if not host or url.username is not None or url.query or url.fragment or port == 0:
        raise RuntimeError("Use a base URL without credentials, query parameters or fragments.")
    if url.scheme != "https" and not (url.scheme == "http" and host in ("localhost", "127.0.0.1", "::1")):
        raise RuntimeError("Use HTTPS for remote providers. HTTP is limited to this workstation.")
    path = url.path.rstrip("/")
    if not path.endswith("/chat/completions"):
        path += "/chat/completions"
    return url.scheme, host, port, path


def post(host, path, data, label, form=False, headers=None):
    conn = HTTPSConnection(host, timeout=35)
    try:
        body = urlencode(data) if form else json.dumps(data)
        content = "application/x-www-form-urlencoded" if form else "application/json"
        conn.request("POST", path, body, {"Content-Type": content, **(headers or {})})
        response = conn.getresponse()
        if response.status not in (200, 201, 202, 204):
            raise ProviderError(response, label)
        session = response.getheader("Mcp-Session-Id")
        if response.status in (202, 204):
            return {}, session
        if "text/event-stream" in response.getheader("Content-Type", ""):
            for line in response:
                if line.startswith(b"data:"):
                    event = json.loads(line[5:])
                    if event.get("id") == data.get("id"):
                        return event, session
            raise RuntimeError("Higgsfield closed the stream before replying.")
        return json.load(response), session
    finally:
        conn.close()


def browser_login(provider, config, launch, cancelled, focus):
    google = provider == "google"
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.state = secrets.token_urlsafe(32)
        server.result = None
        server.focus = focus
        server.timeout = 0.4
        redirect = "http://127.0.0.1:%d/auth/callback" % server.server_port
        params = dict(redirect_uri=redirect, response_type="code", state=server.state,
                      code_challenge=challenge, code_challenge_method="S256")
        if google:
            start = "https://accounts.google.com/o/oauth2/v2/auth"
            params.update(access_type="offline", client_id=config["client_id"], scope="https://www.googleapis.com/auth/cloud-platform")
        else:
            start = "https://" + HIGGS + "/oauth2/authorize"
            client, _ = post(HIGGS, "/oauth2/register", dict(client_name="NukeMCP",
                redirect_uris=[redirect], token_endpoint_auth_method="none",
                response_types=["code"], grant_types=["authorization_code"]), "Higgsfield app registration")
            params.update(client_id=client["client_id"], resource=RESOURCE, scope="openid email")
        launch(start + "?" + urlencode(params))
        deadline = time.monotonic() + 300
        while server.result is None:
            if cancelled() or time.monotonic() > deadline:
                raise RuntimeError("Sign-in cancelled or timed out.")
            server.handle_request()
        reply = server.result
    if "error" in reply or not reply.get("code"):
        raise RuntimeError("Authorization declined or incomplete.")
    exchange = dict(client_id=params["client_id"], redirect_uri=redirect, grant_type="authorization_code",
                    code=reply["code"][0], code_verifier=verifier)
    if google:
        exchange["client_secret"] = config["client_secret"]
        result, _ = post("oauth2.googleapis.com", "/token", exchange, "Google sign-in", form=True)
        from .session import GoogleHeaders
        return GoogleHeaders(result, config, post)
    exchange["resource"] = RESOURCE
    result, _ = post(HIGGS, "/oauth2/token", exchange, "Higgsfield sign-in", form=True)
    return result["access_token"]


def higgs_tools(token):
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json, text/event-stream"}
    def rpc(method, params, number=None):
        message = dict(jsonrpc="2.0", method=method, params=params)
        if number is not None:
            message["id"] = number
        result, session = post(HIGGS, "/mcp", message, "Higgsfield " + method, headers=headers)
        if session:
            headers["Mcp-Session-Id"] = session
        if "error" in result:
            raise RuntimeError("Higgsfield refused " + method)
        return result.get("result", {})
    init = rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={},
               clientInfo=dict(name="NukeMCP", version="0.6.0")), 1)
    headers["MCP-Protocol-Version"] = init["protocolVersion"]
    rpc("notifications/initialized", {})
    tools = rpc("tools/list", {}, 2)["tools"]
    return "Available Higgsfield tools:\n" + "\n".join(t["name"] for t in tools)


def google_config(path):
    try:
        with open(path, encoding="utf-8") as stream:
            data = json.load(stream)["installed"]
        if all(isinstance(data[k], str) and data[k] for k in ("client_id", "client_secret", "project_id")):
            return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise RuntimeError("Choose a Google Cloud Desktop OAuth client JSON file.")
