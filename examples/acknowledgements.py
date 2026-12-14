"""Exercise the CLI with a client receipt log and two synthetic node exports."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parents[1] / "duet-lab"


def example(root, million):
    key = root / "key"
    with key.open("xb") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(os.urandom(32))

    def run(action, window, *args, expect=0):
        proc = subprocess.run(
            [
                sys.executable,
                LAB,
                action,
                "--pair",
                "orders",
                "--window",
                window,
                "--key-file",
                key,
                *args,
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if proc.returncode != expect:
            raise SystemExit(f"{action} exited {proc.returncode}, expected {expect}. {proc.stderr}")
        return proc.stdout

    def compare(window, exports, expected):
        ledgers = []
        for role, (count, records) in exports.items():
            source, sealed = root / "input.tsv", root / f"{window}-{role}.ledger"
            with source.open("wb") as f:
                for event, payload in records:
                    f.write(
                        event.encode("ascii")
                        + b"\t"
                        + hashlib.sha256(payload).hexdigest().encode()
                        + b"\n"
                    )
            run(
                "seal",
                window,
                "--source",
                role,
                "--input",
                source,
                "--count",
                str(count),
                "--out",
                sealed,
            )
            ledgers.extend(["--" + role, sealed])
        details = root / f"{window}-exceptions.tsv"
        report = json.loads(
            run("reconcile", window, *ledgers, "--json", "--details", details, expect=int(expected > 0))
        )
        if report["exceptions"] != expected or len(details.read_text().splitlines()) != expected + 1:
            raise SystemExit("Unexpected number of exceptions.")
        if expected:
            print(json.dumps(report, sort_keys=True, indent=2))
            if not million:
                print(details.read_text(), end="")
        else:
            print(f"{report['acknowledged']} acknowledgements match both exports in the second example.")
        return report

    if million:

        def events(role):
            for i in range(1_000_000):
                if role == "b" and i % 10000 == 2:
                    continue
                event = f"txn-{i:09d}"
                content = b"wrong" if role == "a" and i % 50000 == 1 else event.encode() + b"-ok"
                yield event, content

        report = compare(
            "scale",
            {
                "client": (1_000_000, events("client")),
                "a": (1_000_000, events("a")),
                "b": (999_900, events("b")),
            },
            120,
        )
        if report["a"]["changed"] != 20 or report["b"]["missing"] != 100:
            raise SystemExit("The planted differences were misclassified.")
        return

    receipts = [(f"r-{i:03d}", f"charge-{i}".encode()) for i in range(1, 5)]
    compare(
        "incident",
        {
            "client": (4, receipts),
            "a": (4, [*receipts[:2], receipts[3], ("r-005", b"unknown")]),
            "b": (3, [*receipts[:2], ("r-004", b"other")]),
        },
        3,
    )
    compare("clean", {source: (4, receipts) for source in ("client", "a", "b")}, 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--million",
        action="store_true",
        help="plant 120 differences in a million events, reserve 400 MiB of temporary space",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        example(Path(folder), args.million)
