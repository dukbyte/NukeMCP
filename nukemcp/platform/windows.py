from __future__ import annotations

import os
from pathlib import Path

from .base import add_candidate, path_executables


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
                    for name in ("Nuke.exe", "NukeX.exe", "NukeStudio.exe", "NukeAssist.exe", "Hiero.exe"):
                        add_candidate(found, folder / name, "standard-install-directory")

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
                                    candidate = Path(str(location).strip('"'))
                                    if candidate.is_file():
                                        add_candidate(found, candidate, "windows-uninstall-registry")
                                    elif candidate.is_dir():
                                        for exe in candidate.glob("*.exe"):
                                            if any(x in exe.name.lower() for x in ("nuke", "hiero")):
                                                add_candidate(found, exe, "windows-uninstall-registry")
                        except OSError:
                            continue
            except OSError:
                continue
    except ImportError:
        notes.append("Windows registry discovery is unavailable in this Python environment.")
