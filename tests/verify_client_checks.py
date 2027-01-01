"""Recompute the dated client index from reviewed reports and independent client sources."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from duet_lab import clients, identify, sources
from duet_lab.arena import LabError
from duet_lab.report import ROOT


def verify(checkouts):
    pins, trials = identify.trial_index()
    reports = ROOT / "examples" / "client-checks" / identify.SAMPLE
    for name, pin in sorted(pins.items()):
        def read(path):
            if path in pin["reports"]:
                return clients.read_member(reports, name, path)
            if checkouts is not None:
                return clients.read_member(checkouts, name, path)
            return sources.fetch(
                f"https://raw.githubusercontent.com/fjvbn2003/{name}/{pin['commit']}/{path}"
            )

        clients.verify_tree(name, pin, trials[name], read)
    file_count = sum(len(pin["files"]) for pin in pins.values())
    report_count = sum(len(pin["reports"]) for pin in pins.values())
    print(f"{identify.SAMPLE} · {len(pins)} clients · {file_count} files · {report_count} reports")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument("--fetch", action="store_true", help="read pinned client files from GitHub")
    origin.add_argument("--checkouts", type=Path, help="directory containing TOOL/bin/TOOL")
    args = parser.parse_args()
    try:
        verify(args.checkouts)
    except (OSError, LabError, ValueError) as exc:
        raise SystemExit(f"Trial verification failed. {exc}") from exc
