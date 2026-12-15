"""Check a recorded six-tool outage or reproduce the missing writes locally with Git and SQLite."""

import argparse
import hashlib
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import bundle, checkpoint
from .arena import LabError
from .recovery_view import exact
from .report import ROOT, read_recording

LAB = [sys.executable, str(ROOT / "duet-lab")]
EXAMPLE = ROOT / "examples/approved-copies.json"
ORDER = "preflight_time events_time stopped offline_start offline_end back observe_at approved final_at reverified restart_b postrestart_at".split()
SCOPE = ["--pair", "shop", "--window", "exercise-1"]
LOCAL = ("gitduet", "sqliteduet")
# OCI graph totals and SQLite file sizes stayed equal across two different revisions.
OBSERVED = {
    "couchduet": (
        dict(attachments=1, documents=2, tombstones=0),
        dict(attachments=1, documents=3, tombstones=0),
    ),
    "s3duet": (dict(objects=3, bytes=1280006), dict(objects=4, bytes=1280015)),
    "natsduet": (dict(messages=3), dict(messages=4)),
    "gitduet": (dict(refs=3), dict(refs=4)),
    "ociduet": (dict(blobs=3, manifests=3, total_bytes=11829),) * 2,
    "sqliteduet": (dict(snapshot_bytes=16384),) * 2,
}


def require(ok):
    if not ok:
        raise LabError("The observations do not match the standby exercise.")


def receipts(total, missing, survivor=False):
    report = dict(
        schema=1,
        pair="shop",
        window="orders-2",
        acknowledged=total,
        exceptions=missing,
        b=dict(records=total - missing, missing=missing, changed=0, extra=0),
    )
    if survivor:
        return dict(report, scope="single_node", unobserved="a", node="b", matches_client=missing == 0)
    return dict(
        report,
        a=dict(records=total, missing=0, changed=0, extra=0),
        matched=missing == 0,
        nodes_disagree=missing,
    )


def replay(data):
    """Check the shape, ordering and counts of this fixed experiment. No live keys are published."""
    try:
        require(
            set(data)
            == {
                "schema",
                "timeline",
                "hypervisor",
                "service_images",
                "workers",
                "system",
                "runtime",
                "tls",
                "service_nodes",
                "tools",
                "receipts",
                "observations",
            }
        )
        require(exact([data[k] for k in ("schema", "service_nodes", "workers")], [1, 2, 2]))
        require(
            (data["system"], data["runtime"], data["hypervisor"], data["tls"])
            == ("Rocky Linux 9.8", "rootless Podman 5.8.2", "KubeVirt", "TLSv1.3")
        )
        images = data["service_images"]
        require(set(images) == set(OBSERVED) - set(LOCAL))
        require(
            all(re.fullmatch(r"docker\.io/[a-z0-9/]+@sha256:[0-9a-f]{64}", s) for s in images.values())
        )
        times = data["timeline"]
        require(set(times) == set(ORDER))
        events = [datetime.fromisoformat(times[k]) for k in ORDER]
        require(all(t.tzinfo == timezone.utc for t in events) and events == sorted(set(events)))
        require(set(data["tools"]) == set(OBSERVED))
        preserved = 0
        for name, (first, recovered) in OBSERVED.items():
            item = data["tools"][name]
            require(
                set(item)
                == {
                    "commit",
                    "source_sha256",
                    "first",
                    "reviewed_after_recovery",
                    "original_still_verifies",
                }
            )
            require(
                re.fullmatch("[a-f0-9]{40}", item["commit"])
                and re.fullmatch("[a-f0-9]{64}", item["source_sha256"])
            )
            require(exact(item["first"], first) and exact(item["reviewed_after_recovery"], recovered))
            require(item["original_still_verifies"] is (name in ("sqliteduet", "ociduet")))
            preserved += int(item["original_still_verifies"])
        n = len(OBSERVED)
        require(
            exact(
                data["observations"],
                dict(
                    original_items_verified_with_a_stopped=n,
                    new_items_verified=n,
                    automatic_promotion=False,
                    traffic_opened=False,
                    revoked_signer_refusals=n,
                    untrusted_issuer_refusals=len(images),
                    previous_plan_refusals=n - 1,
                    previous_challenge_refusals=1,
                ),
            )
        )
        r = data["receipts"]
        require(
            exact(
                r,
                dict(
                    b_alone=receipts(2 * n, n, True),
                    before=receipts(2 * n, n),
                    after=receipts(2 * n, 0),
                    after_b_restart=receipts(2 * n, 0),
                ),
            )
        )
        return dict(
            verified=n,
            acknowledged=r["b_alone"]["acknowledged"],
            present=r["b_alone"]["b"]["records"],
            repaired=r["after_b_restart"]["b"]["records"],
            preserved=preserved,
        )
    except (TypeError, KeyError, ValueError, AttributeError, OverflowError, RecursionError) as exc:
        raise LabError("Malformed approved-copy recording.") from exc


def local_drill(directory, expected):
    """Retain only the exact bytes from the reviewed checkout or bundle."""
    try:
        if directory is not None:
            programs = bundle.drill_files(directory, expected, LOCAL)
        else:
            tools = bundle.inventory(LOCAL)
            programs = bundle.decode(bundle.build(tools, None), bundle.layout(tools)[0])
    except OSError as exc:
        raise LabError("Cannot read the two reviewed tools.") from exc
    with tempfile.TemporaryDirectory(prefix="duet clients ") as d:
        for name in LOCAL:
            program = Path(d) / name
            program.write_bytes(programs["bin/" + name])
        exercise(Path(d))


def sample_receipts(call, root, kind, git, sqlite):
    """The two services use independent IDs. This lab never claims cross-service atomicity."""
    rows = {}
    for line in call(
        "git", "-C", git, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/"
    ).splitlines():
        ref, oid = line.split()
        rows["git." + ref.split(b"/")[-1].decode("ascii")] = oid
    with closing(sqlite3.connect((root / sqlite).as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        for (row_id,) in db.execute("SELECT id FROM orders ORDER BY id"):
            rows[f"order.{row_id}"] = str(row_id).encode("ascii")
    expected = {"git.main", "order.42"}
    if kind == "client":
        expected.update({"order.43", "git.release"})
    require(set(rows) == expected)
    text = "".join(k + "\t" + hashlib.sha256(v).hexdigest() + "\n" for k, v in sorted(rows.items()))
    (root / (kind + ".tsv")).write_text(text)
    return call(
        *LAB,
        "seal",
        "--pair",
        "shop",
        "--window",
        "orders-2",
        "--key-file",
        "window.key",
        "--source",
        kind,
        "--input",
        kind + ".tsv",
        "--count",
        str(len(rows)),
        "--out",
        kind + ".ledger",
        "--json",
    )


def exercise(clients):
    with tempfile.TemporaryDirectory(prefix="standby test ") as temp:
        root = Path(temp)
        env = dict(
            PATH=os.environ.get("PATH", os.defpath),
            HOME=temp,
            TMPDIR=temp,
            LC_ALL="C",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_ALLOW_PROTOCOL="file",
        )

        def call(*argv, status=0):
            if isinstance(argv[0], Path) and argv[0].parent == clients:
                argv = (sys.executable, "-I", *argv)
            proc = subprocess.run(
                argv, env=env, cwd=root, capture_output=True, stdin=subprocess.DEVNULL, timeout=60
            )
            if proc.returncode != status or (status == 2 and proc.stdout):
                raise LabError(
                    f"Standby exercise failed for {Path(argv[0]).name} at exit {proc.returncode}"
                )
            return proc.stdout

        git, sqlite = (clients / name for name in ("gitduet", "sqliteduet"))
        call("git", "init", "-q", "-b", "main", "A")
        call("git", "init", "-q", "-b", "main", "--bare", "B.git")
        (root / "A" / "sample").write_text("order 42\n")
        call("git", "-C", "A", "add", "sample")
        call(
            "git",
            "-C",
            "A",
            "-c",
            "user.name=Example",
            "-c",
            "user.email=example@example.invalid",
            "-c",
            "core.hooksPath=" + os.devnull,
            "commit",
            "-qm",
            "fixture",
        )
        plan = call(git, "plan", "A", "B.git", "--json")
        (root / "repo.json").write_bytes(plan)
        call(git, "apply", "A", "B.git", "--approve", json.loads(plan)["approval"])
        db = sqlite3.connect(root / "A.sqlite")
        try:
            db.executescript(
                "PRAGMA application_id=993; PRAGMA user_version=27;"
                "CREATE TABLE orders(id INTEGER PRIMARY KEY); INSERT INTO orders VALUES(42);"
            )
        finally:
            db.close()
        key = root / "local.key"
        key.write_bytes(secrets.token_bytes(32))
        key.chmod(0o600)
        challenge = secrets.token_hex(32)
        (root / "challenge").write_text(challenge + "\n")
        call(
            sqlite,
            "snapshot",
            "A.sqlite",
            "--out",
            "B.db",
            "--pair",
            "shop",
            "--key-file",
            "local.key",
            "--challenge",
            challenge,
        )
        receipt = (root / "B.db.duet.json").read_bytes()
        (root / "receipt.json").write_bytes(receipt)
        call(
            *LAB,
            "checkpoint",
            "build",
            *SCOPE,
            "--item",
            "repo",
            "repo.json",
            "--item",
            "orders",
            "receipt.json",
            "--out",
            "record",
        )
        call("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", "signer")
        call("ssh-keygen", "-Y", "sign", "-f", "signer", "-n", checkpoint.NAMESPACE, "record")
        # A later write in each application succeeds after checkpoint approval.
        call("git", "-C", "A", "branch", "release")
        with closing(sqlite3.connect(root / "A.sqlite")) as live:
            live.execute("INSERT INTO orders VALUES(43)")
            live.commit()
        ledger_key = root / "window.key"
        ledger_key.write_bytes(secrets.token_bytes(32))
        ledger_key.chmod(0o600)
        client = sample_receipts(call, root, "client", "A", "A.sqlite")
        (root / "paid.json").write_bytes(client)
        call(
            *LAB,
            "checkpoint",
            "build",
            "--pair",
            "shop",
            "--window",
            "orders-2",
            "--item",
            "paid",
            "paid.json",
            "--out",
            "receipts",
        )
        call("ssh-keygen", "-Y", "sign", "-f", "signer", "-n", checkpoint.NAMESPACE, "receipts")
        (root / "signer").unlink()
        public = (root / "signer.pub").read_text()
        (root / "signers").write_text(f'reviewer namespaces="{checkpoint.NAMESPACE}" ' + public)
        revoked = root / "revoked"
        revoked.write_text("# no revocations\n")
        (root / "A").rename(root / "stopped")
        (root / "A.sqlite").unlink()
        audit = [
            *LAB,
            "audit-standby",
            *SCOPE,
            "--record",
            "record",
            "--allowed-signers",
            "signers",
            "--identity",
            "reviewer",
            "--revoked-keys",
            "revoked",
            "--max-age-seconds",
            "300",
            "--json",
        ]
        repo = [
            *audit,
            "--tool",
            git,
            "--item",
            "repo",
            "--input",
            "repo.json",
            "--target",
            "B.git",
            "--expect-head",
            "refs/heads/main",
        ]
        orders = [
            *audit,
            "--tool",
            sqlite,
            "--item",
            "orders",
            "--input",
            "receipt.json",
            "--target",
            "B.db",
            "--key-file",
            "local.key",
            "--challenge-file",
            "challenge",
            "--max-snapshot-age-seconds",
            "300",
        ]
        for cmd, tool, metrics in [
            (repo, git.name, dict(refs=1)),
            (orders, sqlite.name, dict(snapshot_bytes=json.loads(receipt)["bytes"])),
        ]:
            if json.loads(call(*cmd)) != dict(
                schema=1,
                tool=tool,
                scope="one_standby_item",
                signature_verified=True,
                verified=True,
                other_items=1,
                metrics=metrics,
            ):
                raise LabError("Unexpected standby result.")
        print("Two signed checks matched the approved copies with A offline.")
        sample_receipts(call, root, "b", "B.git", "B.db")
        result = json.loads(
            call(
                *LAB,
                "audit-window",
                "--pair",
                "shop",
                "--window",
                "orders-2",
                "--record",
                "receipts",
                "--allowed-signers",
                "signers",
                "--identity",
                "reviewer",
                "--revoked-keys",
                "revoked",
                "--max-age-seconds",
                "300",
                "--survivor",
                "b",
                "--client",
                "client.ledger",
                "--b",
                "b.ledger",
                "--key-file",
                "window.key",
                "--json",
                status=1,
            )
        )
        require(
            result["signature_verified"] is True and exact(result["comparison"], receipts(4, 2, True))
        )
        print("B held 2 of 4 confirmed operations. The release branch and order 43 were missing.")
        # An additional ref changes B even when it points at the same commit.
        call("git", "-C", "B.git", "tag", "unexpected", "main")
        changed = json.loads(call(*repo, status=1))
        if changed["verified"] is not False or changed["metrics"] != {"refs": 2}:
            raise LabError("An extra ref escaped detection.")
        key.write_bytes(secrets.token_bytes(32))
        call(*orders, status=2)
        revoked.write_text(public)
        call(*repo, status=2)
        print(
            "The exercise detected the extra tag, wrong key and revoked signing key. No traffic changed."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--bundle-dir", type=Path, help="run with a reviewed unpacked directory")
    source.add_argument(
        "--fetch", action="store_true", help="fetch the two pinned clients and run a temporary local test"
    )
    parser.add_argument("--expect-sha256", help="required independent archive digest with --bundle-dir")
    args = parser.parse_args()
    if (args.bundle_dir is None) != (args.expect_sha256 is None):
        parser.error("use --bundle-dir with --expect-sha256")
    if args.fetch or args.bundle_dir is not None:
        local_drill(args.bundle_dir, args.expect_sha256)
        return
    r = replay(read_recording(EXAMPLE))
    print(f"Two-VM recording. B matched {r['verified']} reviewed copies with A off.")
    print(
        f"B contained {r['present']} of {r['acknowledged']} confirmed operations. Traffic stayed closed."
    )
    print(f"After manual recovery and a service restart, B held all {r['repaired']} operations.")
    print("Two older copies still verified. Select the right recovery point and reconcile the receipts.")


if __name__ == "__main__":
    try:
        main()
    except (LabError, OSError, ValueError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(
            f"Copy exercise stopped. {exc if isinstance(exc, LabError) else 'Check the prerequisites and inputs.'}",
            file=sys.stderr,
        )
        sys.exit(1)
