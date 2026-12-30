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


def signed_pins(root, window, metadata):
    """Sign synthetic receipts only. Real reviewers use their own separate trust store."""
    work = root / window
    work.mkdir(mode=0o700)
    items = []
    for name, raw in metadata.items():
        receipt = work / (name + ".json")
        receipt.write_text(raw)
        items.extend(["--item", name, receipt.name])
    namespace = "duet-checkpoint@fjvbn2003.github.io"

    def execute(*command):
        return subprocess.run(
            command,
            cwd=work,
            check=True,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
        ).stdout.strip()

    checkpoint = (sys.executable, LAB, "checkpoint")
    scope = ("--pair", "orders", "--window", window)
    execute(*checkpoint, "build", *scope, *items, "--out", "record.json")
    record = json.loads((work / "record.json").read_bytes())
    expected = {k: json.loads(raw)["sha256"] for k, raw in metadata.items()}
    if {row["name"]: row["expect_sha256"] for row in record["items"]} != expected:
        raise SystemExit("The example record does not match the synthetic receipt.")
    execute("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "fixture", "-f", "fixture")
    public = (work / "fixture.pub").read_text()
    (work / "allowed").write_text(f'reviewer namespaces="{namespace}" {public}')
    execute("ssh-keygen", "-Y", "sign", "-n", namespace, "-f", "fixture", "record.json")
    (work / "fixture").unlink()
    pins = {}
    for name in metadata:
        pins[name] = execute(
            *checkpoint,
            "verify",
            "record.json",
            *scope,
            "--allowed-signers",
            "allowed",
            "--identity",
            "reviewer",
            "--max-age-seconds",
            "600",
            "--select",
            name,
            "duet-lab",
            "--input",
            name + ".json",
        )
    if pins != expected:
        raise SystemExit("Signature check returned an unexpected hash.")
    target = "a signed client hash" if len(pins) == 1 else "two signed client hashes"
    print(f"Checked {target} without a private signing key.")
    return pins


def example(root, million, signed=False, uncertain=False):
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
        sealed_paths, metadata = {}, {}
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
            raw = run(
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
                "--json",
            )
            if role == "no-acks":
                role = "client"
            sealed_paths[role] = sealed
            if role in ("client", "uncertain"):
                metadata[role] = raw
        if signed:
            pins = signed_pins(root, window, metadata)
        else:
            pins = {k: json.loads(raw)["sha256"] for k, raw in metadata.items()}
        client = []
        for role, pin in pins.items():
            client.extend(["--" + role, sealed_paths[role], "--" + role + "-sha256", pin])
        details = root / f"{window}-exceptions.tsv"
        report = json.loads(
            run(
                "reconcile",
                window,
                *client,
                "--a",
                sealed_paths["a"],
                "--b",
                sealed_paths["b"],
                "--json",
                "--details",
                details,
                expect=int(expected > 0),
            )
        )
        with details.open("rb") as rows:
            line_count = sum(1 for _ in rows)
        if report["exceptions"] != expected or line_count != expected + 1:
            raise SystemExit("Unexpected number of exceptions.")

        def audit(nodes, comparison, *options):
            inputs = []
            for role in (*metadata, *nodes):
                inputs.extend(["--" + role, sealed_paths[role]])
                if role in metadata:
                    inputs.extend(["--" + role + "-item", role])
            result = json.loads(
                run(
                    "audit-window",
                    window,
                    "--record",
                    root / window / "record.json",
                    "--allowed-signers",
                    root / window / "allowed",
                    "--identity",
                    "reviewer",
                    "--max-age-seconds",
                    "600",
                    *inputs,
                    *options,
                    "--json",
                    expect=int(comparison["exceptions"] > 0),
                )
            )
            if result["comparison"] != comparison or not result["signature_verified"]:
                raise SystemExit("The signed audit disagreed with the pinned comparison.")

        if signed:
            export = root / window / "metrics"
            export.mkdir(mode=0o700)
            audit(("a", "b"), report, "--directory", export)
            sample = (export / "duet_window_orders.prom").read_text().splitlines()
            for name in ("exceptions", "nodes_disagree"):
                if f'duet_window_{name}{{tool="duet-lab",pair="orders"}} {report[name]}' not in sample:
                    raise SystemExit("The published counts differed from the comparison.")
            print(
                f"Signed audit found {expected} exceptions and {report['nodes_disagree']} node differences."
            )
        # The A file is no longer available to the single-node command.
        sealed_paths["a"].unlink()
        counts = report["b"]
        pending = report.get("uncertain", {}).get("records", 0)
        errors = sum(counts[k] for k in ("missing", "changed", "extra")) + pending
        survivor = json.loads(
            run(
                "inspect-survivor",
                window,
                *client,
                "--b",
                sealed_paths["b"],
                "--json",
                expect=int(errors > 0),
            )
        )
        if survivor["b"] != counts or survivor["exceptions"] != errors or survivor["unobserved"] != "a":
            raise SystemExit("The single-node check disagreed with the full comparison.")
        if signed:
            audit(("b",), survivor, "--survivor", "b")
            print("Verified B alone against the same signed record. A was not inspected.")
        if pending:
            print(f"{report['acknowledged']} acknowledgements, {pending} unresolved attempts.")
            print("B alone", json.dumps(survivor["uncertain"], sort_keys=True))
        if expected:
            print(json.dumps(report, sort_keys=True, indent=2))
            if not pending:
                print(
                    f"B alone had {counts['missing']} missing, {counts['changed']} changed, {counts['extra']} extra."
                )
            if not million:
                print(details.read_text(), end="")
        else:
            print(f"{report['acknowledged']} acknowledgements match both exports in the second example.")
        return report, survivor

    if uncertain:
        # A four-attempt cycle. Both have the payload, just A has it,
        # neither has it, and A has a different payload from B.
        copies = 10_000 if million else 1
        confirmed = 1_000_000 if million else 0

        def attempts(role):
            if role != "uncertain":
                for i in range(confirmed):
                    name = f"ok-{i:09d}"
                    yield name, name.encode()
            if role in ("client", "no-acks"):
                return
            for i in range(copies * 4):
                if (role == "b" and i % 4 in (1, 2)) or (role == "a" and i % 4 == 2):
                    continue
                name = f"try-{i:09d}"
                yield name, b"other" if role == "a" and i % 4 == 3 else name.encode()

        success = "client" if confirmed else "no-acks"
        report, survivor = compare(
            "attempts",
            {
                success: (confirmed, attempts(success)),
                "uncertain": (copies * 4, attempts("uncertain")),
                "a": (confirmed + copies * 3, attempts("a")),
                "b": (confirmed + copies * 2, attempts("b")),
            },
            copies * 4,
        )
        if (
            report["acknowledged"] != confirmed
            or report["uncertain"]
            != dict(records=4 * copies, present=copies, partial=copies, absent=copies, different=copies)
            or survivor["uncertain"]
            != dict(records=4 * copies, present=2 * copies, partial=0, absent=2 * copies, different=0)
        ):
            raise SystemExit("The planted attempts were misclassified.")
        return

    if million:

        def events(role):
            for i in range(1_000_000):
                if role == "b" and i % 10000 == 2:
                    continue
                event = f"txn-{i:09d}"
                content = b"wrong" if role == "a" and i % 50000 == 1 else event.encode() + b"-ok"
                yield event, content

        report, _ = compare(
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

    charges = incident()
    compare("incident", charges, 3)
    compare("clean", {source: charges["client"] for source in ("client", "a", "b")}, 0)


def incident():
    """The synthetic exports shown in the receipt walkthrough."""
    receipts = [(f"r-{i:03d}", f"charge-{i}".encode()) for i in range(1, 5)]
    return {
        "client": (4, receipts),
        "a": (4, [*receipts[:2], receipts[3], ("r-005", b"unknown")]),
        "b": (3, [*receipts[:2], ("r-004", b"other")]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--signed",
        action="store_true",
        help="use an ephemeral OpenSSH key for the synthetic client record",
    )
    parser.add_argument(
        "--million",
        action="store_true",
        help="use a million confirmed events, reserve 400 MiB of temporary space",
    )
    parser.add_argument(
        "--uncertain",
        action="store_true",
        help="exercise all four outcomes with zero successes or, with --million, 40,000 attempts",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        example(Path(folder), args.million, args.signed, args.uncertain)
