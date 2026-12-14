"""Client acknowledgements and two independent, immutable event exports."""

import hashlib
import hmac
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from duet_lab import ledger
from duet_lab.arena import LabError

ROOT = Path(__file__).resolve().parents[1]
KEY = bytes(range(32))


def row(operation, content=b"paid"):
    return operation.encode("ascii") + b"\t" + hashlib.sha256(content).hexdigest().encode() + b"\n"


class Ledger(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.key = self.base / "key"
        self.key.write_bytes(KEY)
        self.key.chmod(0o600)
        self.files = {role: self.base / (role + ".ledger") for role in ("client", "a", "b")}

    def command(self, action, *args, expect=0):
        p = subprocess.run(
            [
                str(ROOT / "duet-lab"),
                action,
                "--pair",
                "orders",
                "--window",
                "batch-42",
                "--key-file",
                str(self.key),
                *args,
            ],
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(p.returncode, expect, p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        if expect == 2:
            self.assertEqual(p.stdout, "")
        return p

    def seal(self, role, data, count=None, expect=0):
        path = self.base / "export.tsv"
        path.write_bytes(data)
        count = data.count(b"\n") if count is None else count
        return self.command(
            "seal",
            "--source",
            role,
            "--count",
            str(count),
            "--input",
            path,
            "--out",
            self.files[role],
            expect=expect,
        )

    def compare(self, *args, expect=0, source=None):
        files = source or self.files
        return self.command(
            "reconcile",
            "--client",
            files["client"],
            "--a",
            files["a"],
            "--b",
            files["b"],
            "--json",
            *args,
            expect=expect,
        )

    def identical(self):
        for role in self.files:
            self.seal(role, row("private-request"))

    def test_independent_hmac_and_private_mode(self):
        body = row("r-01") + row("r-02")
        self.seal("client", body)
        header = b"DUET1\torders\tbatch-42\tclient\t2\n"
        tag = hmac.new(KEY, header + body, hashlib.sha256).hexdigest().encode()
        result = self.files["client"]
        self.assertEqual(result.read_bytes(), header + body + b"HMAC-SHA256\t" + tag + b"\n")
        self.assertEqual(result.stat().st_mode & 0o777, 0o600)
        self.seal("client", row("other"), expect=2)
        self.assertTrue(result.read_bytes().startswith(header + body))

    def test_three_matching_streams_and_no_ids_in_summary(self):
        self.identical()
        p = self.compare()
        self.assertNotIn("private-request", p.stdout + p.stderr)
        summary = json.loads(p.stdout)
        self.assertEqual(
            summary,
            {
                "schema": 1,
                "pair": "orders",
                "window": "batch-42",
                "matched": True,
                "acknowledged": 1,
                "exceptions": 0,
                "nodes_disagree": 0,
                "a": {"records": 1, "changed": 0, "missing": 0, "extra": 0},
                "b": {"records": 1, "changed": 0, "missing": 0, "extra": 0},
            },
        )

    def test_missing_changed_and_unacknowledged_operations_including_identical_losses(self):
        self.seal("client", row("r1") + row("r2") + row("r3") + row("r4"))
        self.seal("a", row("r1") + row("r2", b"wrong") + row("r5") + row("r6"))
        self.seal("b", row("r1") + row("r2") + row("r3") + row("r5", b"other") + row("r7"))
        details = self.base / "exceptions.tsv"
        p = self.compare("--details", details, expect=1)
        self.assertNotIn("r4", p.stdout + p.stderr)
        result = json.loads(p.stdout)
        self.assertFalse(result["matched"])
        self.assertEqual((result["exceptions"], result["nodes_disagree"]), (6, 5))
        self.assertEqual(result["a"], {"records": 4, "changed": 1, "missing": 2, "extra": 2})
        self.assertEqual(result["b"], {"records": 5, "changed": 0, "missing": 1, "extra": 2})
        self.assertEqual(details.stat().st_mode & 0o777, 0o600)
        self.assertEqual(
            details.read_text().splitlines(),
            [
                "id\tclient\ta\tb\tnodes",
                "r2\tack\tchanged\tmatch\tdifferent",
                "r3\tack\tmissing\tmatch\tdifferent",
                "r4\tack\tmissing\tmissing\tequal",
                "r5\tunknown\textra\textra\tdifferent",
                "r6\tunknown\textra\tabsent\tdifferent",
                "r7\tunknown\tabsent\textra\tdifferent",
            ],
        )

    def test_seal_requires_valid_count_order_and_canonical_records(self):
        malformed = [
            (b"", 0),
            (row("r"), 0),
            (row("r"), 2),
            (row("r"), -1),
            (row("r") + row("r"), 2),
            (row("z") + row("a"), 2),
            (row("private-request")[:-1], 1),
            (row("=SUM(1)"), 1),
            (row("x" * 129), 1),
            (row("r").upper(), 1),
            (b"\xff" * 8192, 1),
        ]
        for data, count in malformed:
            with self.subTest(count=count, length=len(data)):
                p = self.seal("client", data, count=count, expect=2)
                self.assertNotIn("private-request", p.stderr)
                self.assertFalse(self.files["client"].exists())
        self.assertEqual(sorted(p.name for p in self.base.iterdir()), ["export.tsv", "key"])

    def test_fully_empty_nodes_are_evidence_of_loss(self):
        self.seal("client", row("r"))
        for node in ("a", "b"):
            self.seal(node, b"")
        report = json.loads(self.compare(expect=1).stdout)
        self.assertEqual(report["exceptions"], 1)
        self.assertEqual(report["nodes_disagree"], 0)
        self.assertEqual(report["b"]["missing"], 1)

    def test_bad_tag_torn_tail_and_trailing_bytes_never_publish_details(self):
        self.identical()
        path = self.files["b"]
        valid = path.read_bytes()
        details = self.base / "details"
        before = set(self.base.iterdir())
        for bad in (
            valid.replace(b"private", b"PRIVATE"),
            valid[:-1],
            valid[:-40],
            valid + b"\n",
            b"",
            b"X" * 5000,
        ):
            path.write_bytes(bad)
            p = self.compare("--details", details, expect=2)
            self.assertNotIn("private-request", p.stderr)
            self.assertEqual(set(self.base.iterdir()), before)

    def test_wrong_window_pair_role_or_key(self):
        self.identical()
        self.compare("--window", "batch-43", expect=2)
        self.compare("--pair", "other", expect=2)
        self.compare(source={**self.files, "a": self.files["b"]}, expect=2)
        self.key.write_bytes(KEY[::-1])
        self.compare(expect=2)

    def test_secret_size_permissions_and_unsafe_paths(self):
        self.key.chmod(0o644)
        self.seal("a", row("r"), expect=2)
        self.key.chmod(0o600)
        self.key.write_bytes(b"short")
        self.seal("a", row("r"), expect=2)
        self.key.write_bytes(KEY)
        self.identical()
        link = self.base / "link"
        link.symlink_to(self.files["a"])
        self.compare(source={**self.files, "a": link}, expect=2)
        self.compare("--details", link, expect=2)
        self.compare("--details", self.files["client"], expect=2)
        fifo = self.base / "fifo"
        os.mkfifo(fifo)
        self.compare(source={**self.files, "b": fifo}, expect=2)
        self.compare()

    def test_key_permissions_must_be_owner_read_or_read_write_only(self):
        self.key.chmod(0o700)
        self.seal("a", row("r"), expect=2)
        self.key.chmod(0o400)
        self.seal("a", row("r"))

    def test_rename_before_publication_refuses_results(self):
        self.identical()
        details = self.base / "report.tsv"
        merge = ledger.merge

        def replace_read_file(*args):
            result = merge(*args)
            snapshot = self.files["client"]
            other = self.base / "another"
            other.write_bytes(snapshot.read_bytes())
            other.replace(snapshot)
            return result

        with patch.object(ledger, "merge", side_effect=replace_read_file):
            with self.assertRaisesRegex(LabError, "changed"):
                ledger.reconcile(self.files, KEY, "orders", "batch-42", details)
        self.assertFalse(details.exists())

    def test_invalid_data_with_valid_mac_and_header_is_refused(self):
        self.identical()
        prefix = b"DUET1\torders\tbatch-42\ta\t2\n"
        for body in (row("r") + row("r"), row("z") + row("a"), row("r") + b"\x00" * 210):
            msg = prefix + body
            tag = hmac.new(KEY, msg, hashlib.sha256).hexdigest().encode()
            self.files["a"].write_bytes(msg + b"HMAC-SHA256\t" + tag + b"\n")
            self.compare(expect=2)

    def test_small_randomized_union_matches_set_arithmetic(self):
        import random

        rng = random.Random(3779)
        for _ in range(50):
            data = {
                source: {i: rng.choice((b"x", b"y")) for i in range(100) if rng.random() < 0.75}
                for source in self.files
            }
            report = ledger.merge({n: iter(sorted(d.items())) for n, d in data.items()}, None)
            c, a, b = [data[t] for t in ledger.ROLES]
            self.assertEqual(report["acknowledged"], len(c))
            self.assertEqual(
                report["nodes_disagree"], len(a.keys() | b.keys()) - len(a.items() & b.items())
            )
            self.assertEqual(
                report["exceptions"],
                len(c.keys() | a.keys() | b.keys()) - len(c.items() & a.items() & b.items()),
            )
            for n, src in [("a", a), ("b", b)]:
                self.assertEqual(report[n]["missing"], len(c.keys() - src.keys()))
                self.assertEqual(report[n]["extra"], len(src.keys() - c.keys()))
                self.assertEqual(
                    report[n]["changed"], len(c.keys() & src.keys()) - len(c.items() & src.items())
                )

    def test_error_when_output_exists_offers_no_destructive_flag(self):
        self.identical()
        result = self.compare("--details", self.files["a"], expect=2)
        self.assertIn("already exists", result.stderr)
        self.assertNotIn("--replace", result.stderr)
        self.assertNotIn("invalid choice", result.stderr)

    def test_end_to_end_example_keeps_its_data_private(self):
        result = subprocess.run(
            [os.sys.executable, str(ROOT / "examples/acknowledgements.py")],
            text=True,
            capture_output=True,
            timeout=30,
            cwd=self.base,
            env={**os.environ, "TMPDIR": str(self.base)},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("r-003\tack\tmissing\tmissing\tequal", result.stdout)
        self.assertIn("r-004\tack\tmatch\tchanged\tdifferent", result.stdout)
        self.assertIn("r-005\tunknown\textra\tabsent\tdifferent", result.stdout)
        self.assertIn("4 acknowledgements match", result.stdout)
        self.assertEqual(list(self.base.iterdir()), [self.key])
