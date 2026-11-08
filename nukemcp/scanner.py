from __future__ import annotations

import platform as platform_module
import sys
from pathlib import Path

from .models import DiscoveryReport, Installation
from .platform.base import home_nuke_directory
from .processes import discover_running_processes
from .planning import build_installation_plan


def run_scan(verbose: bool = False) -> DiscoveryReport:
    system = platform_module.system().lower()
    found: dict[str, dict] = {}
    searched: list[str] = []
    notes: list[str] = []

    if system == "windows":
        from .platform.windows import discover
    elif system == "darwin":
        from .platform.macos import discover
    elif system == "linux":
        from .platform.linux import discover
    else:
        discover = None
        notes.append(f"Unsupported or unrecognized operating system: {system}")

    if discover:
        discover(found, searched, notes)

    installations = [
        Installation(**item)
        for item in sorted(found.values(), key=lambda x: (x["product"], x["version_hint"], x["executable"]))
    ]
    running, process_notes = discover_running_processes()
    notes.extend(process_notes)

    nuke_dir = home_nuke_directory()
    report = DiscoveryReport(
        platform=platform_module.platform(),
        platform_release=platform_module.release(),
        python_version=sys.version.split()[0],
        home_directory=str(Path.home()),
        nuke_user_directory=str(nuke_dir),
        nuke_user_directory_exists=nuke_dir.is_dir(),
        installations=installations,
        running_processes=running,
        notes=notes,
        searched_locations=searched if verbose else [],
    )
    report.installation_plan = build_installation_plan(report)
    return report
