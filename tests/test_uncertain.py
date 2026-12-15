"""Keep unresolved client attempts distinct from acknowledgements even when both replicas agree."""

import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from duet_lab import ledger
from duet_lab.arena import LabError
from duet_lab.report import ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Uncertain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.key = os.urandom(32)
        (self.home / "key").write_bytes(self.key)
        (self.home / "key").chmod(0o600)
        self.scope = ["--pair", "shop", "--window", "batch-9"]
        self.out = self.home / "differences.tsv"

    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, ROOT / "duet-lab", *args],
            text=True,
            capture_output=True,
            timeout=30,
            cwd=self.home,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("request-", result.stdout + result.stderr)
        if code == 2:
            self.assertEqual(result.stdout, "")
            self.assertFalse(self.out.exists())
        return result.stdout

    def seal(self, role, values, *, code=0):
        text = "".join(f"request-{i}\t{sha(v.encode())}\n" for i, v in sorted(values.items()))
        (self.home / "input").write_text(text)
        result = self.cli(
            "seal",
            *self.scope,
            "--key-file",
            "key",
            "--source",
            role,
            "--input",
            "input",
            "--count",
            str(len(values)),
            "--out",
            role,
            "--json",
            code=code,
        )
        if code:
            self.assertFalse((self.home / role).exists())
            return
        receipt = json.loads(result)
        self.assertEqual(receipt["source"], role)
        self.assertEqual(receipt["sha256"], sha((self.home / role).read_bytes()))
        (self.home / (role + ".json")).write_text(result)
        return receipt["sha256"]

    def fixture(self):
        client = self.seal("client", {1: "ok", 7: "ok"})
        pending = self.seal("uncertain", {2: "ok", 3: "ok", 4: "ok", 5: "new", 6: "ok"})
        self.seal("a", {1: "ok", 2: "ok", 3: "ok", 5: "old", 6: "ok", 7: "changed", 8: "extra"})
        self.seal("b", {1: "ok", 2: "ok", 5: "old", 6: "other", 9: "extra"})
        self.base = [*self.scope, "--key-file", "key", "--client", "client", "--details", self.out]
        self.expected = [
            "--client-sha256",
            client,
            "--uncertain",
            "uncertain",
            "--uncertain-sha256",
            pending,
        ]

    def test_attempts_are_always_reported_with_all_outcomes_and_no_extra_double_counting(self):
        self.fixture()
        r = json.loads(
            self.cli("reconcile", *self.base, "--a", "a", "--b", "b", *self.expected, "--json", code=1)
        )
        self.assertEqual(r["schema"], 2)
        self.assertEqual(r["uncertain"], dict(records=5, present=1, partial=1, absent=1, different=2))
        self.assertEqual(r["acknowledged"], 2)
        self.assertEqual(r["a"], dict(records=7, missing=0, changed=1, extra=1))
        self.assertEqual(r["b"], dict(records=5, missing=1, changed=0, extra=1))
        self.assertEqual(r["exceptions"], 8)
        self.assertEqual(r["nodes_disagree"], 5)
        self.assertFalse(r["matched"])
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        self.assertEqual(
            self.out.read_text().splitlines(),
            [
                "id\tclient\ta\tb\tnodes",
                "request-2\tuncertain\tpresent\tpresent\tequal",
                "request-3\tuncertain\tpresent\tabsent\tdifferent",
                "request-4\tuncertain\tabsent\tabsent\tequal",
                "request-5\tuncertain\tdifferent\tdifferent\tequal",
                "request-6\tuncertain\tpresent\tdifferent\tdifferent",
                "request-7\tack\tchanged\tmissing\tdifferent",
                "request-8\tunknown\textra\tabsent\tdifferent",
                "request-9\tunknown\tabsent\textra\tdifferent",
            ],
        )

    def test_only_observed_nodes_count_and_unresolved_receipts_block_match(self):
        self.fixture()
        for node, expect in [("a", (3, 1, 1)), ("b", (1, 2, 2))]:
            p, absent, different = expect
            r = json.loads(
                self.cli(
                    "inspect-survivor", *self.base, "--" + node, node, *self.expected, "--json", code=1
                )
            )
            self.assertEqual(
                r["uncertain"], dict(records=5, present=p, partial=0, absent=absent, different=different)
            )
            self.assertFalse(r["matches_client"])
            self.assertNotIn(r["unobserved"], r)
            self.assertNotIn("nodes_disagree", r)
            self.out.unlink()

    def test_even_agreement_on_every_value_needs_operator_followup(self):
        success = self.seal("client", {1: "ok"})
        uncertain = self.seal("uncertain", {2: "ok"})
        for node in ("a", "b"):
            self.seal(node, {1: "ok", 2: "ok"})
        args = [
            "reconcile",
            *self.scope,
            "--key-file",
            "key",
            "--client",
            "client",
            "--client-sha256",
            success,
            "--uncertain",
            "uncertain",
            "--uncertain-sha256",
            uncertain,
            "--a",
            "a",
            "--b",
            "b",
        ]
        result = self.cli(*args, code=1)
        self.assertIn("1 uncertain", result)
        self.assertIn("before retrying", result)
        self.assertNotIn("All three exports match", result)
        r = json.loads(self.cli(*args, "--json", code=1))
        self.assertEqual(r["nodes_disagree"], 0)
        self.assertEqual(r["exceptions"], 1)
        self.assertEqual(r["uncertain"]["present"], 1)
        self.assertFalse(r["matched"])

    def test_missing_receipt_torn_tail_or_relabelled_role_never_publishes_details(self):
        self.fixture()
        left = ["reconcile", *self.base, "--a", "a", "--b", "b"]
        for pos in [0, 2, 4]:
            self.cli(*left, *(self.expected[:pos] + self.expected[pos + 2 :]), code=2)
        for pos, replace in [(1, "f" * 64), (5, "0" * 64), (5, "ABC"), (3, "a")]:
            args = self.expected[:]
            args[pos] = replace
            self.cli(*left, *args, code=2)
        p = self.home / "uncertain"
        data = p.read_bytes()
        for changed in [
            data[:-3],
            data + b"unexpected",
            (self.home / "a").read_bytes(),
            (self.home / "client").read_bytes(),
        ]:
            p.write_bytes(changed)
            self.cli(*left, *self.expected[:-1], sha(changed), code=2)

    def test_repeated_id_across_success_and_uncertain_is_an_invalid_export(self):
        self.seal("uncertain", {}, code=2)
        self.fixture()
        (self.home / "uncertain").unlink()
        new = self.seal("uncertain", {7: "ok"})
        self.cli("inspect-survivor", *self.base, "--a", "a", *self.expected[:-1], new, code=2)

    def test_zero_successes_need_an_explicit_sealed_zero_and_pinned_attempts(self):
        self.seal("client", {}, code=2)
        self.seal("no-acks", {2: "ok"}, code=2)
        zero = self.seal("no-acks", {})
        attempt = self.seal("uncertain", {2: "ok"})
        self.seal("a", {})
        self.seal("b", {})
        left = [*self.scope, "--key-file", "key", "--client", "no-acks", "--client-sha256", zero]
        pending = ["--uncertain", "uncertain", "--uncertain-sha256", attempt]
        for cmd in (["reconcile", "--a", "a", "--b", "b"], ["inspect-survivor", "--b", "b"]):
            for opts in ([], pending[:2], pending[2:], pending[:3] + ["e" * 64]):
                self.cli(*cmd, *left, *opts, "--details", self.out, code=2)
            for invalid in ("a", "b", "uncertain"):
                replaced = left[:-3] + [
                    invalid,
                    "--client-sha256",
                    sha((self.home / invalid).read_bytes()),
                ]
                self.cli(*cmd, *replaced, *pending, "--details", self.out, code=2)
            result = json.loads(self.cli(*cmd, *left, *pending, "--json", code=1))
            self.assertEqual(result["acknowledged"], 0)
            self.assertEqual(
                result["uncertain"], dict(records=1, present=0, partial=0, absent=1, different=0)
            )
            self.assertEqual(result["exceptions"], 1)
            self.assertFalse(result["matched" if cmd[0] == "reconcile" else "matches_client"])
        record = self.home / "no-acks"
        record.write_bytes(record.read_bytes()[:-1])
        self.cli(
            "reconcile",
            "--a",
            "a",
            "--b",
            "b",
            *left[:-1],
            sha(record.read_bytes()),
            *pending,
            "--details",
            self.out,
            code=2,
        )

    def test_zero_success_receipt_can_be_reviewed_and_has_exactly_zero_rows(self):
        digest = self.seal("no-acks", {})
        self.seal("uncertain", {1: "ok"})
        args = [
            "checkpoint",
            "build",
            *self.scope,
            "--item",
            "acknowledged",
            "no-acks.json",
            "--item",
            "waiting",
            "uncertain.json",
            "--out",
            "window",
        ]
        self.cli(*args)
        area = self.home / "window"
        self.assertIn(digest, area.read_text())
        area.unlink()
        source = self.home / "no-acks.json"
        row = json.loads(source.read_bytes())
        for bad in (
            dict(source="client"),
            dict(source="uncertain"),
            dict(count=True),
            dict(count=1),
            dict(count=-1),
        ):
            source.write_text(json.dumps(dict(row, **bad)))
            self.assertEqual(self.cli(*args, code=1), "")
            self.assertFalse(area.exists())

    @unittest.skipUnless(shutil.which("ssh-keygen"), "requires OpenSSH")
    def test_signed_example_for_known_and_unknown_replies(self):
        proc = subprocess.run(
            [sys.executable, ROOT / "examples/acknowledgements.py", "--signed", "--uncertain"],
            env={**os.environ, "TMPDIR": str(self.home)},
            cwd=self.home,
            capture_output=True,
            text=True,
            timeout=40,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("4 unresolved attempts", proc.stdout)
        self.assertIn("0 acknowledgements", proc.stdout)
        self.assertIn("B alone", proc.stdout)
        self.assertIn("Signed audit found 4 exceptions", proc.stdout)
        self.assertIn("Verified B alone against the same signed record.", proc.stdout)
        self.assertIn("two signed client hashes", proc.stdout)
        self.assertNotIn("ssh-ed25519", proc.stdout + proc.stderr)
        self.assertEqual(list(self.home.iterdir()), [self.home / "key"])

    def test_check_snapshot_after_consuming_the_last_row(self):
        self.fixture()
        files = {name: self.home / name for name in ledger.ROLES}
        pending = self.home / "uncertain"
        original = ledger.merge

        def swap(*args, **kwargs):
            result = original(*args, **kwargs)
            copy = self.home / "other"
            copy.write_bytes(pending.read_bytes())
            os.replace(copy, pending)
            return result

        with mock.patch.object(ledger, "merge", side_effect=swap), self.assertRaises(LabError):
            ledger.reconcile(
                files,
                self.key,
                "shop",
                "batch-9",
                self.out,
                self.expected[1],
                uncertain=pending,
                uncertain_sha256=self.expected[-1],
            )
        self.assertFalse(self.out.exists())

    @unittest.skipUnless(shutil.which("ssh-keygen"), "requires OpenSSH")
    def test_signed_attempt_record_selects_the_correct_ledger_without_exposing_ids(self):
        self.fixture()
        self.cli(
            "checkpoint",
            "build",
            *self.scope,
            "--item",
            "paid",
            "client.json",
            "--item",
            "waiting",
            "uncertain.json",
            "--out",
            "record",
        )
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-C", "fixture", "-N", "", "-f", "sign"],
            cwd=self.home,
            timeout=15,
            check=True,
        )
        public = (self.home / "sign.pub").read_text()
        (self.home / "allowed").write_text("reviewer " + public)
        subprocess.run(
            [
                "ssh-keygen",
                "-Y",
                "sign",
                "-n",
                "duet-checkpoint@fjvbn2003.github.io",
                "-f",
                "sign",
                "record",
            ],
            cwd=self.home,
            timeout=15,
            check=True,
            capture_output=True,
        )
        (self.home / "sign").unlink()
        cmd = [
            "checkpoint",
            "verify",
            "record",
            *self.scope,
            "--max-age-seconds",
            "300",
            "--allowed-signers",
            "allowed",
            "--identity",
            "reviewer",
            "--select",
            "waiting",
            "duet-lab",
            "--input",
        ]
        self.assertEqual(self.cli(*cmd, "uncertain.json").strip(), self.expected[-1])
        self.assertEqual(self.cli(*cmd, "client.json", code=1), "")
        self.assertNotIn("request-", (self.home / "record").read_text())

    def test_mixed_attempts_agree_with_a_set_comparison(self):
        rng = random.Random(21)
        for _ in range(75):
            ids = [f"k{i:03}".encode() for i in range(50)]
            sources = {
                role: {i: rng.choice((b"x", b"y")) for i in ids if rng.choice([True, False])}
                for role in ledger.ROLES
            }
            c, a, b = [sources[k] for k in ledger.ROLES]
            pending = sources["uncertain"] = {
                i: b"x" for i in ids if i not in c and rng.choice([True, False])
            }
            result = ledger.merge(
                {role: iter(sorted(items.items())) for role, items in sources.items()},
                None,
                include_uncertain=True,
            )
            wrong = {k for k in pending if any(k in site and site[k] != pending[k] for site in (a, b))}
            complete = (pending.keys() & a.keys() & b.keys()) - wrong
            partial = (pending.keys() & (a.keys() ^ b.keys())) - wrong
            absent = pending.keys() - a.keys() - b.keys()
            self.assertEqual(
                result["uncertain"],
                dict(
                    records=len(pending),
                    present=len(complete),
                    partial=len(partial),
                    absent=len(absent),
                    different=len(wrong),
                ),
            )
            self.assertEqual(result["a"]["extra"], len(a.keys() - c.keys() - pending.keys()))
            self.assertEqual(result["nodes_disagree"], sum(a.get(k) != b.get(k) for k in ids))
            self.assertEqual(
                result["exceptions"],
                sum(k in pending or not c.get(k) == a.get(k) == b.get(k) for k in ids),
            )
