from __future__ import annotations

import os
import re
from pathlib import Path

from .base import add_candidate, path_executables


LAUNCHER = re.compile(r"(?:Nuke(?:X|Studio|Assist)?|Hiero)(?:\d+(?:\.\d+)*(?:v\d+)?)?\.exe", re.I)


def add_launchers(found, location, source):
    for path in location.iterdir() if location.is_dir() else (location,):
        if LAUNCHER.fullmatch(path.name):
            add_candidate(found, path, source)


def discover(found: dict[str, dict], searched: list[str], notes: list[str]) -> None:
    roots = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
    ]
    for root in roots:
        searched.append(str(root / "Nuke*"))
        if root.exists():
            for folder in root.glob("Nuke*"):
                if folder.is_dir():
                    add_launchers(found, folder, "standard-install-directory")

    for executable in path_executables(["Nuke", "Nuke.exe", "NukeX", "NukeStudio", "Hiero"]):
        add_candidate(found, executable, "PATH")

    try:
        import winreg  # type: ignore

        registry_roots = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ]
        for hive, key_path in registry_roots:
            try:
                with winreg.OpenKey(hive, key_path) as key:
                    count = winreg.QueryInfoKey(key)[0]
                    for i in range(count):
                        try:
                            sub_name = winreg.EnumKey(key, i)
                            with winreg.OpenKey(key, sub_name) as sub:
                                display = winreg.QueryValueEx(sub, "DisplayName")[0]
                                if "foundry" not in display.lower() and "nuke" not in display.lower() and "hiero" not in display.lower():
                                    continue
                                location = None
                                for value_name in ("InstallLocation", "DisplayIcon"):
                                    try:
                                        location = winreg.QueryValueEx(sub, value_name)[0]
                                        if location:
                                            break
                                    except OSError:
                                        pass
                                if location:
                                    candidate = Path(re.sub(r",-?\d+$", "", str(location)).strip('"'))
                                    add_launchers(found, candidate, "windows-uninstall-registry")
                        except OSError:
                            continue
            except OSError:
                continue
    except ImportError:
        notes.append("Windows registry discovery is unavailable in this Python environment.")
