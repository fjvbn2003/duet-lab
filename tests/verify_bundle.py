"""Build the selected release from reviewed sources. Run only after validating the complete artifact."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB = [sys.executable, str(ROOT / "duet-lab")]
RECORD = ROOT / "examples/duet-tools.sha256"


def check(*args):
    output = subprocess.check_output([*LAB, "bundle", *map(str, args), "--json"], timeout=450)
    return json.loads(output)


def verify(output, origin):
    report = check("build", *origin, "--out", output)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    if RECORD.read_bytes() != (digest + "  duet-tools.tar\n").encode("ascii"):
        raise SystemExit(
            "Archive differs from the reviewed digest. Inspect source changes before approving it."
        )
    if (
        report["sha256"] != digest
        or len(report["tools"]) != 12
        or output.stat().st_size != report["bytes"]
    ):
        raise SystemExit("Inconsistent bundle report.")
    pin = ["--expect-sha256", digest]
    with tempfile.TemporaryDirectory(prefix="duet verification ") as temp:
        folder = Path(temp) / "clients"
        if (
            not report
            == check("verify", output, *pin)
            == check("unpack", output, *pin, "--directory", folder)
        ):
            raise SystemExit("The staged files differ from the reviewed package.")
        if report != check("verify", folder, *pin):
            raise SystemExit("The staged files did not verify.")
        env = {"HOME": temp, "PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1", "LC_ALL": "C"}
        for name in report["tools"]:
            program = folder / "bin" / name
            subprocess.run(
                [program, "--help"], cwd=temp, check=True, timeout=15, env=env, stdout=subprocess.DEVNULL
            )
            version = subprocess.check_output(
                [program, "--version"], cwd=temp, timeout=15, env=env, text=True
            )
            if not version.startswith(name + " "):
                raise SystemExit("Unexpected driver version.")
            print(version.strip())
        subprocess.run(
            [sys.executable, "-m", "duet_lab.copies", "--bundle-dir", folder, *pin],
            cwd=ROOT,
            timeout=180,
            check=True,
            env=env,
        )
        if report != check("verify", folder, *pin):
            raise SystemExit("The staged directory changed during the smoke test.")
    print("All twelve commands verified", digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument("--fetch", action="store_true")
    origin.add_argument("--checkouts", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    source = ["--fetch"] if args.fetch else ["--checkouts", args.checkouts]
    if args.out:
        verify(args.out, source)
    else:
        with tempfile.TemporaryDirectory() as temp:
            verify(Path(temp) / "duet-tools.tar", source)
