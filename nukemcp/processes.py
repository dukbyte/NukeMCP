from __future__ import annotations

import os
import re
import subprocess

from .models import RunningProcess


PATTERN = re.compile(r"(nuke|hiero)", re.IGNORECASE)


def discover_running_processes() -> tuple[list[RunningProcess], list[str]]:
    results: list[RunningProcess] = []
    notes: list[str] = []
    if os.name == "nt":
        command = ["tasklist", "/FO", "CSV", "/NH"]
    else:
        command = ["ps", "-A", "-o", "pid=,comm="]

    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=5, check=False)
        if completed.returncode != 0:
            return results, ["Could not query the process list; process detection was skipped."]
        for line in completed.stdout.splitlines():
            if not PATTERN.search(line):
                continue
            if os.name == "nt":
                # tasklist CSV: "image.exe","pid",...
                parts = [part.strip().strip('"') for part in line.split(",")]
                name = parts[0] if parts else line.strip()
                try:
                    pid = int(parts[1]) if len(parts) > 1 else None
                except ValueError:
                    pid = None
            else:
                parts = line.strip().split(None, 1)
                try:
                    pid = int(parts[0])
                except (ValueError, IndexError):
                    pid = None
                name = parts[1] if len(parts) > 1 else line.strip()
            results.append(RunningProcess(pid=pid, name=name))
    except (OSError, subprocess.TimeoutExpired):
        notes.append("Process-list utility was unavailable or timed out; process detection was skipped.")
    return results, notes
