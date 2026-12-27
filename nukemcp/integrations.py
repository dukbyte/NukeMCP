"""User-scope client configuration manager. Run outside Nuke."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

import tomlkit

from .probe import check, launch

CLIENTS = ("codex", "claude", "desktop", "antigravity", "gemini", "opencode")


def opencode_path(home, project=None):
    if project is not None:
        folder = Path(project)
        if not folder.is_absolute() or not folder.is_dir():
            raise ValueError("Choose an existing absolute project folder.")
    elif os.environ.get("OPENCODE_CONFIG"):
        override = Path(os.environ["OPENCODE_CONFIG"]).expanduser()
        if not override.is_absolute() or override.suffix.lower() not in (".json", ".jsonc"):
            raise ValueError("OPENCODE_CONFIG must be an absolute JSON or JSONC file.")
        return override
    else:
        folder = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "opencode"
    files = [folder / name for name in ("opencode.json", "opencode.jsonc")]
    if all(p.exists() for p in files):
        raise ValueError("Both OpenCode files exist. Resolve the conflicting configuration paths.")
    return files[1] if files[1].exists() else files[0]


def unmask(text):
    """Replace JSONC comments and trailing commas with equal-length spaces for offset parsing."""
    tokens = re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*.*?\*/', re.S)
    plain = tokens.sub(lambda m: m[0] if m[0].startswith('"') else ' ' * len(m[0]), text)
    return re.sub(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])',
                  lambda m: ' ' if m[0] == ',' else m[0], plain)


def locations(home):
    app = Path(os.environ.get("APPDATA", home / "AppData/Roaming")) if os.name == "nt" else (
        home / "Library/Application Support" if sys.platform == "darwin" else home / ".config")
    return {"codex": Path(os.getenv("CODEX_HOME", home / ".codex")) / "config.toml",
            "claude": home / ".claude.json", "desktop": app / "Claude/claude_desktop_config.json",
            "antigravity": home / ".gemini/config/mcp_config.json",
            "gemini": home / ".gemini/settings.json"}


def codex_desktop(home):
    local = Path(os.getenv("LOCALAPPDATA", home / "AppData/Local"))
    if any(path.is_file() for path in (local / "Programs/Codex/Codex.exe",
            local / "Codex/Codex.exe", Path("/Applications/Codex.app/Contents/MacOS/Codex"),
            home / "Applications/Codex.app/Contents/MacOS/Codex")):
        return True
    if os.name != "nt":
        return False
    shell = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        result = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command",
            "if (Get-AppxPackage -Name OpenAI.Codex -ErrorAction Stop) { exit 0 } else { exit 1 }"],
            timeout=5, creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def detected(client, home):
    if client == "codex":
        return bool(shutil.which("codex")) or codex_desktop(home)
    if client == "desktop":
        return any(path.exists() for path in (
            Path(os.getenv("LOCALAPPDATA", home / "AppData/Local")) / "AnthropicClaude/claude.exe",
            Path("/Applications/Claude.app"), home / "Applications/Claude.app")) or bool(shutil.which("claude-desktop"))
    return bool(shutil.which("agy" if client == "antigravity" else client))


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON keys")
    return data


def reject_constant(_):
    raise ValueError("Non-finite JSON number")


def parse(raw, toml, oc=False):
    text = raw.decode("utf-8-sig")
    if oc:
        text = unmask(text)
    try:
        doc = tomlkit.parse(text) if toml else json.loads(text, object_pairs_hook=unique,
                                                         parse_constant=reject_constant)
    except Exception:
        raise ValueError("Invalid or ambiguous configuration. File left unchanged.") from None
    if oc:
        if not isinstance(doc, dict) or not isinstance(doc.get("mcp", {}), dict):
            raise ValueError("Expected an OpenCode v2 mcp object.")
        doc = doc.get("mcp", {})
    section = "servers" if oc else "mcp_servers" if toml else "mcpServers"
    if not isinstance(doc, dict) or not isinstance(doc.get(section, {}), dict):
        raise ValueError("Expected a server mapping")
    return doc, section


def fields(text, start):
    """Offsets of top-level members, so unrelated JSON survives byte-for-byte."""
    decoder = json.JSONDecoder()
    position = start + 1
    offsets = {}
    while True:
        position = re.compile(r"\s*").match(text, position).end()
        if text[position] == "}":
            return offsets
        name, end = decoder.raw_decode(text, position)
        value = re.compile(r"\s*:\s*").match(text, end).end()
        _, end = decoder.raw_decode(text, value)
        offsets[name] = position, value, end
        position = re.compile(r"\s*").match(text, end).end()
        if text[position] == "}":
            return offsets
        position += 1


def json_edit(text, section, value):
    oc = section == "servers"
    plain = unmask(text) if oc else text
    start = plain.index("{")
    top = fields(plain, start)
    if oc:
        if "mcp" in top:
            start = top["mcp"][1]
            top = fields(plain, start)
        else:
            return json_insert(text, start, top, "mcp", {"servers": {"nukemcp": value}})
    key = section
    if section in top:
        start = top[section][1]
        key = "nukemcp"
    else:
        value = {"nukemcp": value}
    current = fields(plain, start)
    if key not in current:
        return json_insert(text, start, current, key, value)
    begin, offset, end = current[key]
    if value is not None:
        return text[:offset] + json.dumps(value) + text[end:]
    names = list(current)
    index = names.index(key)
    if index:
        begin = current[names[index-1]][2]
    elif len(names) > 1:
        end = current[names[1]][0]
    elif oc and text[end:plain.index("}", end)].find(",") >= 0:
        # A single member may have a trailing comma.
        end = plain.index("}", end)
    return text[:begin] + text[end:]


def json_insert(text, start, current, key, value):
    insertion = json.dumps(key) + ": " + json.dumps(value)
    return text[:start+1] + insertion + (", " if current else "") + text[start+1:]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace(path, old, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
        temp.flush()
        os.fsync(temp.fileno())
    staged = Path(temp.name)
    try:
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != old:
            raise ValueError("Config changed. Inspect it again.")
        if old is not None:
            backup = path.with_name(f"{path.name}.nukemcp-{time.time_ns()}-{digest(data)}.bak")
            with os.fdopen(os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as out:
                out.write(old)
                out.flush()
                os.fsync(out.fileno())
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def manage(client, action, path=None, expected=None, project=None):
    home = Path.home()
    oc = client == "opencode"
    if project and not oc:
        raise ValueError("Project scope is supported for OpenCode only.")
    path = path or (opencode_path(home, project) if oc else locations(home)[client])
    toml = client == "codex"
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Refusing non-regular client configuration")
    old = path.read_bytes() if path.exists() else None
    raw = old if old is not None else (b"" if toml else b"{}")
    doc, section = parse(raw, toml, oc)
    entry = dict(expected or launch())
    if oc:
        entry = {"type": "local", "command": [entry["command"], *entry["args"]]}
    if client == "claude":
        entry["type"] = "stdio"
    servers = doc.get(section, {})
    present = "nukemcp" in servers
    exact = servers.get("nukemcp") == entry
    info = dict(client=client, detected=detected(client, home), path=str(path), exists=present,
                installed=exact, expected=entry)
    if action == "status":
        return info
    if action == "test":
        if not exact:
            raise ValueError("Install or repair this entry before testing. Unknown commands are never run.")
        info["diagnostics"] = asyncio.run(asyncio.wait_for(check(launch()), 45))
        return info
    if action == "rollback":
        files = sorted(path.parent.glob(path.name + ".nukemcp-*.bak"))
        if not files or not files[-1].name.endswith(digest(raw) + ".bak") or files[-1].is_symlink():
            raise ValueError("No matching backup or configuration changed. Review manually.")
        data = files[-1].read_bytes()
        parse(data, toml, oc)
    else:
        if action not in ("install", "update", "repair", "remove"):
            raise ValueError("Unknown action")
        if present and action == "install" and not exact:
            raise ValueError("Existing server named nukemcp. Review and explicitly confirm repair.")
        if action == "remove" and not exact:
            raise ValueError("Only a matching managed entry can be removed.")
        if action == "update" and not present:
            raise ValueError("Use install for a missing entry.")
        if exact and action != "remove":
            return info
        target = None if action == "remove" else entry
        if toml:
            if section not in doc:
                doc.add(section, tomlkit.table())
            if target is None:
                del doc[section]["nukemcp"]
            else:
                doc[section]["nukemcp"] = target
            new = tomlkit.dumps(doc)
        else:
            new = json_edit(raw.decode("utf-8-sig"), section, target)
        data = (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + new.encode()
        checked, _ = parse(data, toml, oc)
        original, _ = parse(raw, toml, oc)
        if target is None:
            del original[section]["nukemcp"]
        else:
            if section not in original:
                original[section] = {}
            original[section]["nukemcp"] = target
        if original != checked:
            raise ValueError("Validation failed. Configuration left unchanged.")
    replace(path, old, data)
    return manage(client, "status", path, expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("client", choices=CLIENTS)
    parser.add_argument("action", choices=("status","test","install","update","repair","remove","rollback"))
    parser.add_argument("--project")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if args.action in ("update","repair","remove","rollback") and not args.confirm:
        parser.error("Inspect status and pass --confirm for this change.")
    try:
        print(json.dumps(manage(args.client, args.action, project=args.project)))
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    except Exception as exc:
        print(json.dumps({"error": type(exc).__name__ + " during integration setup."}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
