"""Restore two synthetic checkpoints only after disposing of the live pair."""

import hashlib
import os
import stat
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import ledger
from .arena import Arena, LabError
from .events import EventTrial
from .isolated import Isolated
from .trials import until

MAX_BYTES = 32 * 1024 * 1024


@dataclass(frozen=True)
class Artifact:
    path: Path
    size: int
    sha256: str

    @classmethod
    def capture(cls, path):
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        try:
            meta = os.fstat(fd)
            if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_uid != os.geteuid():
                raise LabError("Expected a single, owned checkpoint file.")
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)
        return cls.measure(path)

    @classmethod
    def measure(cls, path):
        digest = hashlib.sha256()
        with ledger.snapshot(path) as src:
            meta = os.fstat(src.fileno())
            if (
                meta.st_nlink != 1
                or meta.st_uid != os.geteuid()
                or stat.S_IMODE(meta.st_mode) not in (0o400, 0o600)
            ):
                raise LabError("Expected a single private checkpoint file.")
            size = meta.st_size
            if not 0 < size <= MAX_BYTES:
                raise LabError("Unexpected size for the test checkpoint.")
            remaining = size
            while remaining:
                chunk = src.read(min(remaining, 128 * 1024))
                if not chunk:
                    raise LabError("Incomplete checkpoint.")
                remaining -= len(chunk)
                digest.update(chunk)
        return cls(path, size, digest.hexdigest())

    def check(self):
        if self.measure(self.path) != self:
            raise LabError("The checkpoint changed during the drill.")


def compare(root, key, engine, window, client, a, b):
    """Use the same on-disk format and verifier as the operator commands."""
    paths, digests = {}, {}
    for role, records in zip(ledger.ROLES, (client, a, b)):
        path = root / (window + "-" + role)
        with path.open("xb") as output:
            for i, payload in sorted(records.items()):
                line = f"tx-{i:08d}\t{hashlib.sha256(payload).hexdigest()}\n"
                output.write(line.encode("ascii"))
        sealed = path.with_suffix(".ledger")
        digests[role] = ledger.seal(path, sealed, key, engine, window, role, len(records))
        paths[role] = sealed
    pin = digests["client"]
    report = ledger.reconcile(paths, key, engine, window, client_sha256=pin)
    # Exercise the same command path an operator has when one export is unavailable.
    for role in ("a", "b"):
        view = ledger.inspect_survivor(paths["client"], role, paths[role], key, engine, window, pin)
        faults = sum(report[role][k] for k in ("missing", "changed", "extra"))
        if (
            view[role] != report[role]
            or view["acknowledged"] != report["acknowledged"]
            or view["exceptions"] != faults
            or view["matches_client"] != (faults == 0)
        ):
            raise LabError("The single-node check disagrees with the full comparison.")
    return report


def drill(root, engine, binary, image):
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    started = time.monotonic()
    key = os.urandom(32)
    receipts = {}

    with Arena(root, engine) as arena:
        print(f"  Disposable pair named {arena.prefix}-*", flush=True)
        trial = EventTrial(arena, binary, image)
        trial.start()

        def append(i):
            trial.write_event(i)
            # Only a successful server response adds a receipt to the independent client log.
            receipts[i] = f"v{i}".encode("ascii")

        def checkpoint():
            until(
                lambda: trial.probe()["healthy"] and all(trial.events(n) == receipts for n in "ab"),
                "a healthy pair with every acknowledged event",
            )
            path = root / f"checkpoint-{len(receipts)}"
            trial.backup(path)
            backup = Artifact.capture(path)
            print(f"  Saved {backup.size} bytes after {len(receipts)} acknowledgements.", flush=True)
            return backup

        append(1)
        append(2)
        baseline = receipts.copy()
        old = checkpoint()
        trial.cut()
        append(3)
        append(4)
        until(lambda: not trial.probe()["healthy"], "the disconnected pair to report a fault")
        a, b = trial.events("a"), trial.events("b")
        interrupted = compare(root, key, engine, "partitioned", receipts, a, b)
        if (
            a != receipts
            or b != baseline
            or interrupted["b"]["missing"] != 2
            or interrupted["exceptions"] != 2
        ):
            raise LabError("Expected two writes to be absent on the isolated replica.")
        print("  Link cut. Two of four acknowledgements are missing on B.", flush=True)
        trial.heal()
        new = checkpoint()
        trial.verify()
        healed = compare(root, key, engine, "reconnected", receipts, trial.events("a"), trial.events("b"))
        if not healed["matched"]:
            raise LabError("The reconnected pair disagrees with client acknowledgements.")

    # This boundary is deliberate. A cleanup failure prevents either restore.
    print("  Pair removed. Restoring each checkpoint separately with networking disabled.", flush=True)
    copies, reports = [], []
    for artifact, expected in ((old, baseline), (new, receipts)):
        t0 = time.monotonic()
        artifact.check()
        with Isolated(root, engine, image) as scratch:
            records = scratch.read(artifact)
        artifact.check()
        if records != expected:
            raise LabError(f"Restored records differ from the {len(expected)}-event checkpoint.")
        copies.append(records)
        reports.append(
            dict(
                after=len(expected),
                bytes=artifact.size,
                sha256=artifact.sha256,
                restore_ms=round(1000 * (time.monotonic() - t0)),
            )
        )

    # Here the two input roles represent successive recoveries of A, not live nodes.
    restored = compare(root, key, engine, "restored", receipts, *copies)
    for report, role in zip(reports, ("a", "b")):
        report.update(restored[role])
        print(
            f"  Restored {report['records']}/4 events. Missing {report['missing']}, "
            f"changed {report['changed']}, extra {report['extra']}.",
            flush=True,
        )
    if restored["exceptions"] != 2 or restored["a"]["missing"] != 2 or restored["b"]["missing"]:
        raise LabError("Expected the earlier copy alone to omit two later writes.")
    return dict(
        observed_at=timestamp,
        acknowledged=len(receipts),
        partitioned=interrupted,
        reconnected=healed,
        restores=reports,
        verified=True,
        duration_ms=round((time.monotonic() - started) * 1000),
    )
