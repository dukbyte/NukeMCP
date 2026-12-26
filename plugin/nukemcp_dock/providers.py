"""Fixed provider endpoints. API keys stay outside chat history."""
import json
import os
from http.client import HTTPConnection, HTTPSConnection


def complete(provider, model, messages):
    payload = dict(model=model, messages=messages)
    headers = {"Content-Type": "application/json"}
    path = "/v1/chat/completions"
    if provider == "openai":
        headers["Authorization"] = "Bearer " + os.environ["OPENAI_API_KEY"]
        connection = HTTPSConnection("api.openai.com", timeout=90)
    elif provider == "gemini":
        headers["Authorization"] = "Bearer " + os.environ["GEMINI_API_KEY"]
        connection = HTTPSConnection("generativelanguage.googleapis.com", timeout=90)
        path = "/v1beta/openai/chat/completions"
    elif provider == "anthropic":
        headers.update({"x-api-key": os.environ["ANTHROPIC_API_KEY"],
                        "anthropic-version": "2023-06-01"})
        payload.update(system=messages[0]["content"], messages=messages[1:], max_tokens=2048)
        connection = HTTPSConnection("api.anthropic.com", timeout=90)
        path = "/v1/messages"
    elif provider == "lmstudio":
        connection = HTTPConnection("127.0.0.1", 1234, timeout=90)
    elif provider == "ollama":
        connection = HTTPConnection("127.0.0.1", 11434, timeout=90)
        path = "/api/chat"
        payload["stream"] = False
    else:
        raise ValueError("Unknown provider")
    try:
        connection.request("POST", path, json.dumps(payload), headers)
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("HTTP %d" % response.status)
        data = json.load(response)
        if provider == "anthropic":
            return "\n".join(b["text"] for b in data["content"] if b["type"] == "text")
        if provider == "ollama":
            return data["message"]["content"]
        return data["choices"][0]["message"]["content"]
    finally:
        connection.close()
