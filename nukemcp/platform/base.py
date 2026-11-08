from __future__ import annotations

import os
import re
import shutil
from pathlib import Path


PRODUCT_NAMES = ("Nuke", "NukeX", "NukeStudio", "NukeAssist", "Hiero")


def version_from_text(value: str) -> str:
    match = re.search(r"(\d{2,4}(?:\.\d+)?v\d+)", value, re.IGNORECASE)
    if match:
        return match.group(1)
    match = re.search(r"(\d{2,4}\.\d+)", value)
    return match.group(1) if match else "Unknown"


def executable_product(path: Path) -> str:
    name = path.name.lower()
    if "nukestudio" in name:
        return "Nuke Studio"
    if "nukeassist" in name:
        return "Nuke Assist"
    if "nukex" in name:
        return "NukeX"
    if "hiero" in name:
        return "Hiero"
    return "Nuke"


def add_candidate(found: dict[str, dict], executable: Path, source: str) -> None:
    try:
        resolved = executable.expanduser().resolve()
    except OSError:
        resolved = executable.expanduser()

    if not resolved.is_file():
        return
    key = os.path.normcase(str(resolved))
    root = resolved.parent
    # macOS executables live inside the app bundle; retain the bundle as root.
    for parent in resolved.parents:
        if parent.suffix.lower() == ".app":
            root = parent
            break
    found[key] = {
        "product": executable_product(resolved),
        "executable": str(resolved),
        "install_root": str(root),
        "version_hint": version_from_text(str(resolved)),
        "source": source,
    }


def path_executables(names: list[str]) -> list[Path]:
    results = []
    for name in names:
        value = shutil.which(name)
        if value:
            results.append(Path(value))
    return results


def home_nuke_directory() -> Path:
    # Foundry's HOME override is honored where present.
    home = os.environ.get("HOME")
    if os.name == "nt":
        home = os.environ.get("HOME") or os.environ.get("USERPROFILE")
        if not home:
            drive = os.environ.get("HOMEDRIVE", "")
            path = os.environ.get("HOMEPATH", "")
            home = drive + path
    return Path(home).expanduser() / ".nuke" if home else Path.home() / ".nuke"
