from __future__ import annotations

import json
from pathlib import Path

from .models import DiscoveryReport


def print_report(report: DiscoveryReport, verbose: bool = False) -> None:
    line = "=" * 72
    print(line)
    print("NUKEMCP — ENVIRONMENT DISCOVERY")
    print(line)
    print(f"Platform:       {report.platform}")
    print(f"Python:         {report.python_version}")
    print(f"Home:           {report.home_directory}")
    print(f".nuke folder:   {report.nuke_user_directory}")
    print(f".nuke exists:   {'Yes' if report.nuke_user_directory_exists else 'No'}")

    print("\nNUKE INSTALLATION CANDIDATES")
    if not report.installations:
        print("  No candidates found.")
    for index, item in enumerate(report.installations, 1):
        print(f"  {index}. {item.product} — {item.version_hint}")
        print(f"     Executable: {item.executable}")
        print(f"     Root:       {item.install_root}")
        print(f"     Found via:  {item.source}")

    print("\nRUNNING NUKE-FAMILY PROCESSES")
    if not report.running_processes:
        print("  No matching process found (or process detection was unavailable).")
    for process in report.running_processes:
        print(f"  PID {process.pid if process.pid is not None else '?'} — {process.name}")

    print("\nPROPOSED INSTALLATION PLAN (READ-ONLY)")
    for step in report.installation_plan:
        print(f"  - {step}")

    if report.notes:
        print("\nNOTES")
        for note in report.notes:
            print(f"  - {note}")

    if verbose and report.searched_locations:
        print("\nSEARCH LOCATIONS")
        for location in report.searched_locations:
            print(f"  - {location}")
    print(line)


def write_json_report(report: DiscoveryReport, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
