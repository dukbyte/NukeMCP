"""Fixed provider endpoints. API keys stay outside chat history."""
import json
import os
import re
from http.client import HTTPConnection, HTTPSConnection


KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY",
        "gemini": "GEMINI_API_KEY", "higgsfield": "HF_CREDENTIALS"}


# Authentication is independent from transport and from MCP client setup.
AUTH = {
    **{key: "api_key" for key in KEYS},
    "chatgpt": "oauth", "google": "oauth", "higgs_mcp": "oauth",
    "codex": "agent", "antigravity": "agent", "claude_web": "handoff",
    "ollama": "local", "lmstudio": "local", "custom": "compatible", "opencode": "compatible",
}


def methods(*kinds):
    return tuple(name for name, method in AUTH.items() if method in kinds)


class ProviderError(RuntimeError):
    """Display provider diagnostics without echoing an arbitrary body or credential."""

    def __init__(self, response, step):
        try:
            body = json.loads(response.read(65536))
        except (ValueError, TypeError):
            body = {}
        error = body.get("error", body) if isinstance(body, dict) else {}
        if not isinstance(error, dict):
            error = {"code": error}
        reasons = [d.get("reason") for d in (error.get("details") or []) if isinstance(d, dict)]
        codes = reasons + [error.get(k) for k in ("code", "status", "type")]
        self.code = next((c for c in codes if isinstance(c, str) and
                          re.fullmatch(r"[A-Za-z][A-Za-z_]{1,64}", c)), "")
        hints = {
            "invalid_grant": "Start sign-in again. The authorization code expired or was rejected.",
            "invalid_client": "The app registration was rejected. Check the registered client.",
            "invalid_scope": "The provider rejected the requested access scopes.",
            "invalid_request": "The provider rejected the authorization parameters.",
            "API_KEY_INVALID": "Copy the full key from Google AI Studio and check the selected project.",
            "API_KEY_SERVICE_BLOCKED": "Check that the key allows the Generative Language API.",
            "API_KEY_HTTP_REFERRER_BLOCKED": "This key is restricted to web pages. Use a desktop-compatible key.",
            "SERVICE_DISABLED": "Enable the Generative Language API for the key's project.",
            "FAILED_PRECONDITION": "Check the project's billing and regional availability.",
            "INVALID_ARGUMENT": "Check the key format, model ID and supported request options.",
            "model_not_found": "Check the model ID and account access.",
        }
        hint = hints.get(self.code, {
            400: "The provider rejected the request. Check the settings for this step.",
            401: "Check your credential or reconnect.",
            403: "Check project permissions, API restrictions and model access.",
            404: "Check the model or request ID.",
            429: "Check usage limits and billing, then retry later.",
        }.get(response.status, "Retry later or check the provider status."))
        suffix = " " + self.code if self.code else ""
        super().__init__("%s / HTTP %d%s. %s" % (step, response.status, suffix, hint))


def model_id(provider, value):
    value = value.strip()
    if provider == "gemini":
        value = value.removeprefix("models/")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,180}", value):
        raise RuntimeError("Enter a model ID without spaces or URL parameters.")
    return value


class Catalog(list):
    """Preserve the existing choice interface and attach provider metadata."""
    def __init__(self, choices, records):
        super().__init__(choices)
        self.metadata = {str(m.get("id") or m.get("name", "")).split("/")[-1]: m for m in records}

    def capabilities(self, model):
        row = self.metadata.get(model, {})
        caps = row.get("capabilities") or {}
        def supported(field):
            return (caps.get(field) or {}).get("supported")
        return dict(text=True, image=supported("image_input"), tools=supported("tool_use"),
                    reasoning=supported("thinking"), streaming=True, formats=["text"],
                    context=row.get("max_input_tokens", row.get("inputTokenLimit")),
                    effort=self.levels(model))

    def levels(self, model):
        caps = self.metadata.get(model, {}).get("capabilities") or {}
        effort = caps.get("effort") or {}
        return [name for name in ("low", "medium", "high", "xhigh", "max")
                if (effort.get(name) or {}).get("supported") is True]


def models(provider, key, selected=""):
    oauth = provider == "google"
    if oauth:
        provider = "gemini"
    host, path = {
        "openai": ("api.openai.com", "/v1/models"),
        "anthropic": ("api.anthropic.com", "/v1/models"),
        "gemini": ("generativelanguage.googleapis.com", "/v1beta/models"),
    }[provider]
    headers = key if oauth else {"Authorization": "Bearer " + key}
    if provider == "anthropic":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if provider == "gemini" and not oauth:
        headers = {"x-goog-api-key": key}
    if selected:
        identifier = model_id(provider, selected)
        data = get(host, path + "/" + identifier, headers, provider + " model check")
        if provider == "gemini" and "generateContent" not in data.get("supportedGenerationMethods", []):
            raise RuntimeError("Choose a Gemini model that supports generateContent.")
        return Catalog([(identifier, identifier)], [data])
    data = get(host, path, headers, provider + " model list")
    if provider == "gemini":
        return Catalog([(m.get("displayName") or m["name"], m["name"].split("/")[-1]) for m in data["models"]
                if "generateContent" in m.get("supportedGenerationMethods", [])], data["models"])
    return Catalog(sorted((m.get("display_name", m["id"]), m["id"]) for m in data["data"]
                  if provider == "anthropic" or (m["id"].startswith("gpt-") and
                  not any(t in m["id"] for t in ("audio", "realtime", "image", "transcribe", "tts")))), data["data"])


def get(host, path, headers, step="Higgsfield job status"):
    conn = HTTPSConnection(host, timeout=25)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ProviderError(response, step)
        return json.load(response)
    finally:
        conn.close()


def media_status(key, request_id):
    import uuid
    try:
        identifier = str(uuid.UUID(request_id))
    except ValueError:
        raise RuntimeError("Enter an existing Higgsfield request UUID.")
    result = get("api.higgsfield.ai", "/requests/" + identifier + "/status",
                 {"Authorization": "Key " + key})
    return "Higgsfield: " + result["status"]


def complete(provider, model, messages, key=None, delta=None, effort="", catalog=None):
    if effort and (provider != "anthropic" or not isinstance(catalog, Catalog)
                   or effort not in catalog.levels(model)):
        raise ValueError("Unsupported effort")
    if provider == "google" and hasattr(key, "current"):
        key = key.current()
    payload = dict(model=model, messages=messages)
    headers = {"Content-Type": "application/json"}
    path = "/v1/chat/completions"
    if provider in ("custom", "opencode"):
        from .connections import endpoint
        scheme, host, port, path = endpoint(key["url"])
        connection = (HTTPSConnection if scheme == "https" else HTTPConnection)(host, port, timeout=key["timeout"])
        if key["token"]:
            headers["Authorization"] = "Bearer " + key["token"]
    elif provider == "openai":
        headers["Authorization"] = "Bearer " + (key or os.environ["OPENAI_API_KEY"])
        connection = HTTPSConnection("api.openai.com", timeout=90)
    elif provider in ("gemini", "google"):
        headers.update(key if provider == "google" else {"x-goog-api-key": key or os.environ["GEMINI_API_KEY"]})
        connection = HTTPSConnection("generativelanguage.googleapis.com", timeout=90)
        path = "/v1beta/models/" + model_id("gemini", model) + ":generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
            "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": [{"text": m["content"]}]} for m in messages[1:]],
        }
    elif provider == "anthropic":
        headers.update({"x-api-key": (key or os.environ["ANTHROPIC_API_KEY"]),
                        "anthropic-version": "2023-06-01"})
        payload.update(system=messages[0]["content"], messages=messages[1:], max_tokens=2048)
        connection = HTTPSConnection("api.anthropic.com", timeout=90)
        path = "/v1/messages"
        if effort:
            payload["output_config"] = {"effort": effort}
    elif provider == "lmstudio":
        connection = HTTPConnection("127.0.0.1", 1234, timeout=90)
    elif provider == "ollama":
        connection = HTTPConnection("127.0.0.1", 11434, timeout=90)
        path = "/api/chat"
        payload["stream"] = False
    else:
        raise ValueError("Unknown provider")
    streaming = delta and provider in ("anthropic", "openai", "gemini", "google")
    if streaming:
        if provider in ("google", "gemini"):
            path = path.replace(":generateContent", ":streamGenerateContent?alt=sse")
        else:
            payload["stream"] = True
    try:
        connection.request("POST", path, json.dumps(payload), headers)
        response = connection.getresponse()
        if response.status != 200:
            raise ProviderError(response, provider + " chat")
        if streaming:
            return stream_text(provider, response, delta)
        data = json.load(response)
        if provider in ("gemini", "google"):
            candidates = data.get("candidates") or [{}]
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            if not text:
                raise RuntimeError("Gemini returned no text. Check model capabilities and safety settings.")
            return text
        if provider == "anthropic":
            return "\n".join(b["text"] for b in data["content"] if b["type"] == "text")
        if provider == "ollama":
            return data["message"]["content"]
        return data["choices"][0]["message"]["content"]
    finally:
        connection.close()


def stream_text(provider, response, delta):
    chunks = []
    finished = False
    for line in response:
        if not line.startswith(b"data:"):
            continue
        raw = line[5:].strip()
        if raw == b"[DONE]":
            finished = True
            break
        event = json.loads(raw)
        if "error" in event:
            raise RuntimeError("Provider interrupted the stream.")
        if provider == "anthropic":
            if event.get("type") == "message_stop":
                finished = True
                break
            text = event.get("delta", {}).get("text", "")
        elif provider == "openai":
            choices = event.get("choices") or [{}]
            text = choices[0].get("delta", {}).get("content")
        else:
            item = (event.get("candidates") or [{}])[0]
            finished = item.get("finishReason") == "STOP"
            text = "".join(p.get("text", "") for p in item.get("content", {}).get("parts", [])
                           if not p.get("thought"))
        if text:
            chunks.append(text)
            delta(text)
    if not finished or not chunks:
        raise RuntimeError("Incomplete response. Check the selected model or retry.")
    return "".join(chunks)
