from __future__ import annotations

from pathlib import Path

from .base import add_candidate, path_executables


def discover(found: dict[str, dict], searched: list[str], notes: list[str]) -> None:
    roots = [
        Path("/usr/local"),
        Path("/opt"),
        Path("/usr"),
        Path.home() / "Applications",
        Path.home() / "nuke",
    ]
    names = ("Nuke", "NukeX", "NukeStudio", "NukeAssist", "Hiero")
    for root in roots:
        searched.append(str(root / "Nuke*"))
        if not root.exists():
            continue
        try:
            for folder in root.glob("Nuke*"):
                if folder.is_dir():
                    for name in names:
                        add_candidate(found, folder / name, "standard-or-common-prefix")
        except PermissionError:
            notes.append(f"Permission denied while scanning {root}; skipped.")

    for executable in path_executables(list(names)):
        add_candidate(found, executable, "PATH")

    notes.append("Linux Nuke installers can use a custom prefix or the current working directory; this scan cannot guarantee discovery of every installation.")
