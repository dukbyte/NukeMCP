from __future__ import annotations

from pathlib import Path

from .models import DiscoveryReport


def build_installation_plan(report: DiscoveryReport) -> list[str]:
    target = Path(report.nuke_user_directory)
    plan = [
        f"Proposed Bridge location: {target / 'NukeMCP'}.",
        "Before installation, inspect existing init.py and menu.py and create timestamped backups.",
        "Integrate a small managed loader block; never replace existing startup scripts.",
        "Load the Bridge only after confirming the detected Nuke version and embedded Python/Qt environment.",
        "Keep the Bridge listener bound to localhost and require authentication.",
        "Do not expose the local Bridge directly to the public internet.",
    ]
    if report.nuke_user_directory_exists:
        plan.insert(1, "The .nuke directory already exists; preserve all existing user files.")
    else:
        plan.insert(1, "The .nuke directory was not found; create it only after the user approves installation.")
    if not report.installations:
        plan.append("No installation candidate was found. Ask the user to locate Nuke manually or add its executable path to the scanner configuration.")
    return plan
