"""Practice a signed client rollout locally with two temporary installs and disposable keys."""

import argparse
import json
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "duet-lab"
NAMESPACE = "duet-client-status@fjvbn2003.github.io"


def run(command, *, data=b"", expected=0, reason=b""):
    env = os.environ.copy()
    env.pop("SSH_AUTH_SOCK", None)
    result = subprocess.run(command, input=data, check=False, capture_output=True, timeout=60, env=env)
    if result.returncode != expected or (expected == 2 and (result.stdout or reason not in result.stderr)):
        step = command[4] if command[0] == sys.executable else "OpenSSH"
        raise ValueError(f"Check {step} (exit {result.returncode}).")
    return result.stdout


def deploy(*args, expected=0, reason=b""):
    return run([sys.executable, "-B", CLI, "deploy", *args], expected=expected, reason=reason)


def exercise(directory, archive, pin):
    approved = ["--expect-sha256", pin]
    reports = {"a": directory / "a.json", "b": directory / "b.json"}
    for side in reports:
        deploy("stage", archive, *approved, "--root", directory / side)
        run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-C", "practice", "-N", "", "-f", directory / f"{side}.key"]
        )

    def select(side):
        deploy("switch", "--root", directory / side, "--from", "none", "--to", pin, "--apply")

    def observe(request):
        for side, path in reports.items():
            raw = deploy(
                "capture",
                "--root",
                directory / side,
                "--node",
                side,
                "--pair",
                "practice",
                "--challenge",
                request,
            )
            path.write_bytes(raw)
            key = directory / f"{side}.key"
            signature = run(["ssh-keygen", "-Y", "sign", "-n", NAMESPACE, "-f", key], data=raw)
            path.with_suffix(".json.sig").write_bytes(signature)
        return request

    def compare(request, expected, reason=b""):
        out = deploy(
            "compare-signed",
            archive,
            *approved,
            "--a",
            reports["a"],
            "--b",
            reports["b"],
            "--a-key",
            directory / "a.key.pub",
            "--b-key",
            directory / "b.key.pub",
            "--pair",
            "practice",
            "--challenge",
            request,
            "--max-age-seconds",
            "300",
            "--json",
            expected=expected,
            reason=reason,
        )
        if expected != 2:
            result = json.loads(out)
            selected = {k for k, row in result["nodes"].items() if row["matches_expected"]}
            if selected != ({"a", "b"} if expected == 0 else {"b"}):
                raise ValueError("Unexpected client selection.")

    select("b")
    first = observe(secrets.token_hex(32))
    compare(first, 1)
    print("1  Only B has selected the approved tools.")
    select("a")
    second = observe(secrets.token_hex(32))
    compare(second, 0)
    print("0  A and B both match.")
    third = secrets.token_hex(32)
    compare(third, 2, b"does not belong to this node, pair or request")
    print("2  Different request. No verdict.")
    observe(third)
    for suffix in (".json", ".json.sig"):
        reports["b"].with_suffix(suffix).write_bytes(reports["a"].with_suffix(suffix).read_bytes())
    compare(third, 2, b"Invalid signed inputs for B. OpenSSH")
    print("2  A's report and signature copied into B's place. No verdict.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="the current full duet-tools.tar")
    parser.add_argument("sha256", help="independently approved SHA-256 of that tar")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="duet-practice-") as tmp:
            exercise(Path(tmp), args.archive, args.sha256)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print("Walkthrough stopped.", exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
