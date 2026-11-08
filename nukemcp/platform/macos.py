from __future__ import annotations

from pathlib import Path

from .base import add_candidate, path_executables


def discover(found: dict[str, dict], searched: list[str], notes: list[str]) -> None:
    roots = [Path("/Applications"), Path.home() / "Applications"]
    bundle_names = ("Nuke", "NukeX", "NukeStudio", "NukeAssist", "Hiero")
    for root in roots:
        searched.append(str(root / "*.app"))
        if not root.exists():
            continue
        try:
            for bundle in root.glob("*.app"):
                if not any(token.lower() in bundle.name.lower() for token in bundle_names):
                    continue
                macos_dir = bundle / "Contents" / "MacOS"
                if macos_dir.is_dir():
                    for executable in macos_dir.iterdir():
                        if executable.is_file() and any(token.lower() in executable.name.lower() for token in bundle_names):
                            add_candidate(found, executable, "macOS-application-bundle")
        except PermissionError:
            notes.append(f"Permission denied while scanning {root}; skipped.")

    for executable in path_executables(list(bundle_names)):
        add_candidate(found, executable, "PATH")
