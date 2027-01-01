"""Build the selected release from reviewed sources. Run only after validating the complete artifact."""

import argparse
import hashlib
import json
import os
import shutil
import socket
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


def check_postgres_drain(folder, env):
    # RC2 also reports 0.1.0. Both an unknown option and a failed health check
    # exit 1, so inspect the actual report without configuring either endpoint.
    result = subprocess.run(
        [folder / "bin/pgduet", "--config", "/dev/null", "check", "--app-role", "orders_app",
         "--writer", "none", "--check-drain", "--json"],
        env=dict(env, PGDUET_PSQL="false"), cwd=folder.parent,
        capture_output=True, check=False, text=True, timeout=15,
    )
    expected = {
        "schema": 1, "tool": "pgduet", "healthy": False, "nodes": {"a": False, "b": False},
        "reasons": ["a_unconfigured", "b_unconfigured"], "metrics": {},
    }
    reason = "The installed pgduet must accept --check-drain and report both unconfigured nodes."
    try:
        report = json.loads(result.stdout)
    except ValueError:
        raise SystemExit(reason) from None
    if (result.returncode != 1 or result.stderr
            or json.dumps(report, sort_keys=True) != json.dumps(expected, sort_keys=True)):
        raise SystemExit(reason)


def check_postgres_probe(folder, env):
    # --help is handled by Bash. Hold the port so the installed Python helper
    # must report the bind failure before starting its first PostgreSQL check.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as held:
        held.bind(("127.0.0.1", 0))
        held.listen()
        port = str(held.getsockname()[1])
        result = subprocess.run(
            [
                folder / "bin/pgduet", "--config", "/dev/null", "serve", "--node", "a",
                "--listen", "127.0.0.1:" + port,
            ],
            env=dict(env, PGDUET_A_DSN="unused", PGDUET_B_DSN="unused", PGDUET_PSQL="false"),
            cwd=folder.parent,
            capture_output=True,
            check=False,
            text=True,
            timeout=15,
        )
    reason = "pgduet: error: cannot listen on 127.0.0.1 port " + port + ":"
    if result.returncode != 1 or result.stdout or not result.stderr.startswith(reason):
        raise SystemExit("The installed pgduet probe did not refuse an occupied address.")


def first_use(archive, digest):
    def cli(action, *options):
        output = subprocess.check_output(
            [*LAB, action, *options, "--archive", archive, "--json"],
            timeout=120,
            env={"PATH": "", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return json.loads(output)

    prerequisites = cli("doctor")
    if not prerequisites["ready"] or prerequisites["sha256"] != digest:
        raise SystemExit("SQLite exercise prerequisites did not verify.")
    sample = cli("demo")
    if (
        sample["first_check"] is not True
        or sample["confirmed"] != [42, 43]
        or sample["first_restore"] != [42]
        or sample["missing"] != [43]
        or sample["stale_request_refused"] is not True
        or sample["second_restore"] != [42, 43]
    ):
        raise SystemExit("The SQLite exercise deviated from the published steps.")
    repeat = cli("demo", "--same-data")
    if repeat != {
        "schema": 1,
        "tool": "sqliteduet",
        "client_sha256": sample["client_sha256"],
        "identical_payloads": True,
        "stale_request_refused": True,
        "wrong_digest_refused": True,
        "first_restore": [42, 43, 44],
        "second_restore": [42, 43, 44],
    }:
        raise SystemExit("The two requests for the same orders gave an unexpected result.")
    # Compare the human-readable examples with the real client.
    for language, suffix in (("en", ""), ("ko", "-KO")):
        chapter = (ROOT / "wiki" / f"First-restore{suffix}.md").read_text(encoding="utf-8")
        actual = subprocess.check_output(
            [*LAB, "demo", "--archive", archive, "--lang", language],
            env={"PATH": "", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"},
            timeout=120,
        ).decode("utf-8")
        quoted = [line[3:-1] for line in chapter.splitlines() if line.startswith("> `") and line.endswith("`")]
        if not quoted or actual.splitlines() != quoted:
            raise SystemExit(f"Review the expected output in First-restore{suffix}.md.")
        second = subprocess.check_output(
            [*LAB, "demo", "--same-data", "--archive", archive, "--lang", language],
            env={"PATH": "", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"},
            timeout=120,
        ).decode("utf-8")
        if not second or f"```text\n{second}```" not in chapter:
            raise SystemExit(f"Review the two-request exercise in First-restore{suffix}.md.")
    print("First use verified with an empty PATH and disposable SQLite orders.")


def exercise_deploy(folder, archive, digest, tools):
    # Repack the same reviewed Valkey bytes to exercise a change of tool selection offline.
    root = folder.parent / "release root"
    sources = folder.parent / "sources"
    client = sources / "valkeyduet" / "bin" / "valkeyduet"
    client.parent.mkdir(parents=True)
    shutil.copyfile(folder / "bin" / "valkeyduet", client)
    single = folder.parent / "single.tar"
    one = ["--tool", "valkeyduet"]
    check("build", *one, "--checkouts", sources, "--out", single)
    initial = hashlib.sha256(single.read_bytes()).hexdigest()

    def deploy(operation, *options):
        cmd = [*LAB, "deploy", operation, "--root", str(root), *map(str, options)]
        if operation == "path":
            data = subprocess.check_output(cmd, text=True, timeout=30)
            return Path(data.rstrip("\n"))
        return json.loads(subprocess.check_output([*cmd, "--json"], timeout=30))

    def switch(before, after, *flags):
        pair = ["--from", before, "--to", after]
        plan = deploy("switch", *pair)
        if plan["applied"] or plan["active"] != before or deploy("status")["active"] != before:
            raise SystemExit("Preview changed the active selection.")
        change = deploy("switch", *pair, "--apply", *flags)
        if not change["applied"] or change["active"] != after or deploy("status")["active"] != after:
            raise SystemExit("Switch did not activate the reviewed version.")
        if after != "none":
            directory = deploy("path", "--expect-sha256", after)
            if not directory.is_absolute() or not directory.samefile(root / "versions" / after):
                raise SystemExit("Active path does not select one release.")
            return directory

    deploy("stage", single, *one, "--expect-sha256", initial)
    previous = switch("none", initial)
    deploy("stage", archive, "--expect-sha256", digest)
    complete = switch(initial, digest)
    if deploy("status")["tools"] != tools:
        raise SystemExit("Active tool list differs from the release.")
    if switch(digest, initial, "--allow-remove") != previous:
        raise SystemExit("Rollback changed the previous directory.")
    if switch(initial, digest) != complete:
        raise SystemExit("Reselection changed the reviewed directory.")
    print("Offline preview, activation, rollback and reselection verified.")
    return complete


def exercise_signed_rollout(archive, digest, env):
    result = subprocess.run(
        [sys.executable, "-B", ROOT / "examples/signed_rollout.py", archive, digest],
        env=env,
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
        timeout=120,
    )
    codes = [line.split(" ", 1)[0] for line in result.stdout.splitlines()]
    if codes != ["1", "0", "2", "2"]:
        raise SystemExit("Review the signed rollout exercise and the two refusals.")
    print("Signed rollout verified with two temporary keys.")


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
        first_use(output, digest)
        folder = exercise_deploy(folder, output, digest, report["tools"])
        if report != check("verify", folder, *pin):
            raise SystemExit("The active selection did not verify.")
        env = {"HOME": temp, "PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1", "LC_ALL": "C"}
        exercise_signed_rollout(output, digest, env)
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
        check_postgres_drain(folder, env)
        check_postgres_probe(folder, env)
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
