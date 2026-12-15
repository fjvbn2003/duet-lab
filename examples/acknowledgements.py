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


def signed_pin(root, window, metadata):
    """Sign synthetic receipts only. Real reviewers use their own separate trust store."""
    work = root / window
    work.mkdir(mode=0o700)
    (work / "receipt.json").write_text(metadata)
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
    execute(*checkpoint, "build", *scope, "--item", "paid", "receipt.json", "--out", "record.json")
    record = json.loads((work / "record.json").read_bytes())
    if record["items"][0]["expect_sha256"] != json.loads(metadata)["sha256"]:
        raise SystemExit("The example record does not match the synthetic receipt.")
    execute("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "fixture", "-f", "fixture")
    public = (work / "fixture.pub").read_text()
    (work / "allowed").write_text(f'reviewer namespaces="{namespace}" {public}')
    execute("ssh-keygen", "-Y", "sign", "-n", namespace, "-f", "fixture", "record.json")
    (work / "fixture").unlink()
    digest = execute(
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
        "paid",
        "duet-lab",
        "--input",
        "receipt.json",
    )
    print("Checked a signed client hash without a private signing key.")
    return digest


def example(root, million, signed=False):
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
        ledgers, sealed_paths, fingerprints = [], {}, {}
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
            metadata = run(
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
            fingerprints[role] = json.loads(metadata)["sha256"]
            if signed and role == "client":
                fingerprints[role] = signed_pin(root, window, metadata)
            sealed_paths[role] = sealed
            ledgers.extend(["--" + role, sealed])
        details = root / f"{window}-exceptions.tsv"
        report = json.loads(
            run(
                "reconcile",
                window,
                *ledgers,
                "--client-sha256",
                fingerprints["client"],
                "--json",
                "--details",
                details,
                expect=int(expected > 0),
            )
        )
        if report["exceptions"] != expected or len(details.read_text().splitlines()) != expected + 1:
            raise SystemExit("Unexpected number of exceptions.")
        # The A file is no longer available to the single-node command.
        sealed_paths["a"].unlink()
        counts = report["b"]
        errors = sum(counts[k] for k in ("missing", "changed", "extra"))
        survivor = json.loads(
            run(
                "inspect-survivor",
                window,
                "--client",
                sealed_paths["client"],
                "--client-sha256",
                fingerprints["client"],
                "--b",
                sealed_paths["b"],
                "--json",
                expect=int(errors > 0),
            )
        )
        if survivor["b"] != counts or survivor["exceptions"] != errors or survivor["unobserved"] != "a":
            raise SystemExit("The single-node check disagreed with the full comparison.")
        if expected:
            print(json.dumps(report, sort_keys=True, indent=2))
            print(
                f"B alone had {counts['missing']} missing, {counts['changed']} changed, {counts['extra']} extra."
            )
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
        "--signed",
        action="store_true",
        help="use an ephemeral OpenSSH key for the synthetic client record",
    )
    parser.add_argument(
        "--million",
        action="store_true",
        help="plant 120 differences in a million events, reserve 400 MiB of temporary space",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        example(Path(folder), args.million, args.signed)
