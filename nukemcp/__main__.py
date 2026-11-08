from __future__ import annotations

import argparse
from pathlib import Path

from .scanner import run_scan
from .reporting import print_report, write_json_report


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="nukemcp-discover",
        description="Read-only discovery of Nuke-family installations and .nuke folders.",
    )
    parser.add_argument("--json-report", metavar="FILE", help="Write a machine-readable JSON report.")
    parser.add_argument("--verbose", action="store_true", help="Show additional discovery notes.")
    args = parser.parse_args()

    report = run_scan(verbose=args.verbose)
    print_report(report, verbose=args.verbose)

    if args.json_report:
        output = Path(args.json_report).expanduser().resolve()
        write_json_report(report, output)
        print(f"\nJSON report written to: {output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
