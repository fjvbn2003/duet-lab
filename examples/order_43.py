"""Restore two SQLite backups and check which copy of B the Lab actually reads."""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

LAB = Path(__file__).resolve().parents[1] / "duet-lab"
ORDERS = [(42, 1700), (43, 2600)]


def backups(root):
    """Take a backup before order 43 and another at close, then restore each."""
    with closing(sqlite3.connect(":memory:")) as live:
        live.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, cents INTEGER NOT NULL)")
        for name, row in zip(("b.after", "b.at-close"), ORDERS):
            live.execute("INSERT INTO orders VALUES (?, ?)", row)
            live.commit()
            with closing(sqlite3.connect(root / (name + ".db"))) as saved:
                live.backup(saved)

    copies = {}
    for name in ("b.at-close", "b.after"):
        with closing(sqlite3.connect(":memory:")) as restored:
            with closing(sqlite3.connect(root / (name + ".db"))) as saved:
                saved.backup(restored)
            if restored.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise SystemExit("The SQLite backup failed its integrity check.")
            copies[name] = restored.execute("SELECT id, cents FROM orders ORDER BY id").fetchall()
    return copies


def exercise(root):
    exports = {"client": ORDERS, "a": ORDERS, **backups(root)}
    if exports["b.at-close"] != ORDERS or exports["b.after"] != ORDERS[:1]:
        raise SystemExit("Unexpected contents in the synthetic backups.")
    for label, name in [("B at close", "b.at-close"), ("B restored", "b.after")]:
        print(f"{label:<12}", *(order for order, _ in exports[name]))

    with (root / "key").open("xb") as key:
        os.fchmod(key.fileno(), 0o600)
        key.write(os.urandom(32))

    def run(action, *args):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                LAB,
                action,
                "--pair",
                "orders",
                "--window",
                "close-042",
                "--key-file",
                "key",
                "--json",
                *args,
            ],
            cwd=root,
            text=True,
            check=False,
            capture_output=True,
            timeout=15,
        )

    for name, rows in exports.items():
        with (root / "input.tsv").open("w", encoding="ascii") as stream:
            for order, cents in rows:
                digest = hashlib.sha256(f"{order} USD {cents}".encode("ascii")).hexdigest()
                print(f"r-{order:03d}\t{digest}", file=stream)
        sealed = run(
            "seal",
            "--source",
            name.split(".")[0],
            "--count",
            str(len(rows)),
            "--input",
            "input.tsv",
            "--out",
            name,
        )
        if sealed.returncode:
            raise SystemExit(f"Could not seal the synthetic {name} export.")
        if name == "client":
            client_digest = json.loads(sealed.stdout)["sha256"]

    print("Exit    reconcile arguments for B")
    saved = {name: (root / name).read_bytes() for name in exports}
    for index, (args, expected) in enumerate(
        [
            (["--b", "b.at-close"], 0),
            (["--b", "b.after"], 1),
            (["--b", "b.after", "--b", "b.at-close"], 2),
            (["--b", "b.at-close", "--b", "b.after"], 2),
        ]
    ):
        path = root / f"exceptions-{index}.tsv"
        result = run(
            "reconcile",
            "--client",
            "client",
            "--client-sha256",
            client_digest,
            "--a",
            "a",
            *args,
            "--details",
            path.name,
        )
        if result.returncode != expected:
            raise SystemExit(f"Expected exit {expected}, got {result.returncode} for {' '.join(args)}.")
        if expected == 2:
            if "Supply --b only once." not in result.stderr or result.stdout or path.exists():
                raise SystemExit("Expected the duplicate option to stop the comparison.")
        else:
            report = json.loads(result.stdout)
            missing = ["r-043\tack\tmatch\tmissing\tdifferent"] if expected == 1 else []
            if report["b"]["missing"] != expected or path.read_text().splitlines()[1:] != missing:
                raise SystemExit("The missing order and the report disagree.")
        if any((root / name).read_bytes() != original for name, original in saved.items()):
            raise SystemExit("An export changed during the exercise.")
        print(f"{result.returncode:<7}", *args)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="order-43-") as directory:
        exercise(Path(directory))
