"""A healthy replication link cannot account for a missing application receipt."""

import argparse
import contextlib
import fcntl
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from duet_lab import checkpoint, ledger
from duet_lab.report import ROOT


def row(n, payload=None):
    return "test-request-%02d\t%s\n" % (n, hashlib.sha256((payload or str(n)).encode()).hexdigest())


@unittest.skipUnless(shutil.which("ssh-keygen"), "requires OpenSSH")
class AuditWindow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="two servers ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "exporter"
        self.out.mkdir()
        self.metric = self.out / "duet_window_shop.prom"
        self.key = os.urandom(32)
        (self.root / "secret").write_bytes(self.key)
        (self.root / "secret").chmod(0o600)
        self.batch = "confidential-window"
        self.signer = "private-recovery-team"
        self.run_ssh("-q", "-t", "ed25519", "-C", "fixture", "-N", "", "-f", "sign")
        self.pub = (self.root / "sign.pub").read_text()
        (self.root / "allowed").write_text(self.signer + " " + self.pub)
        (self.root / "revoked").write_text("# no revocations yet\n")
        self.scope = ["--pair", "shop", "--window", self.batch]
        self.cmd = [
            "audit-window",
            *self.scope,
            "--key-file",
            "secret",
            "--allowed-signers",
            "allowed",
            "--identity",
            self.signer,
            "--max-age-seconds",
            "600",
            "--revoked-keys",
            "revoked",
            "--record",
            "record",
            "--a",
            "a",
            "--b",
            "b",
            "--client",
            "client",
        ]
        self.cli = [*self.cmd, "--directory", "exporter", "--json"]

    def run_ssh(self, *args, stdin=None):
        return subprocess.run(
            ["ssh-keygen", *args], check=True, input=stdin, cwd=self.root, capture_output=True, timeout=12
        ).stdout

    def lab(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, ROOT / "duet-lab", *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=25,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        for word in (self.signer, "Traceback", "test-request-", self.pub.strip(), str(self.root)):
            self.assertNotIn(word, result.stdout + result.stderr)
        if code == 2:
            self.assertEqual(result.stdout, "")
        return result.stdout

    def seal(self, role, *values):
        data = self.root / "events.tsv"
        data.write_text("".join(values))
        target = self.root / role
        target.unlink(missing_ok=True)
        digest = ledger.seal(data, target, self.key, "shop", self.batch, role, len(values))
        (self.root / (role + ".json")).write_text(
            json.dumps(
                dict(
                    schema=1,
                    pair="shop",
                    window=self.batch,
                    source=role,
                    count=len(values),
                    sha256=digest,
                )
            )
        )
        return digest

    def record(self, *items):
        path = self.root / "record"
        path.unlink(missing_ok=True)
        options = []
        for name, file in items:
            options.extend(["--item", name, file + ".json"])
        self.lab("checkpoint", "build", *self.scope, *options, "--out", "record")
        self.sign()

    def sign(self):
        raw = (self.root / "record").read_bytes()
        sig = self.run_ssh("-Y", "sign", "-n", checkpoint.NAMESPACE, "-f", "sign", stdin=raw)
        (self.root / "record.sig").write_bytes(sig)

    def standard(self):
        self.digest = self.seal("client", row(1), row(2))
        self.seal("a", row(1), row(2))
        self.seal("b", row(1), row(2))
        self.record(("paid", "client"))

    def sample(self):
        text = self.metric.read_text()
        self.assertEqual(stat.S_IMODE(self.metric.stat().st_mode), 0o644)
        for word in ("test-request", self.signer, self.batch, self.key.hex(), "sha256", str(self.root)):
            self.assertNotIn(word, text)
        self.assertTrue(text.endswith("\n"))
        self.assertEqual(list(self.out.glob("*.prom")), [self.metric])
        return text

    def failure(self, *args):
        self.lab(*args, code=2)
        text = self.sample()
        self.assertIn('duet_collector_success{tool="duet-lab",pair="shop"} 0', text)
        self.assertNotIn("duet_window_exceptions", text)
        self.assertNotIn("duet_window_valid_until_timestamp_seconds", text)

    def test_signed_equal_nodes_missing_a_confirmed_event_must_raise_an_exception(self):
        self.standard()
        self.assertIn("review", self.lab(*self.cmd).lower())
        self.assertFalse(self.metric.exists())
        result = json.loads(self.lab(*self.cli))
        created = json.loads((self.root / "record").read_bytes())["created_at"]
        self.assertEqual(result["record_created_at"], created)
        self.assertEqual(result["valid_until"], created + 600)
        self.assertTrue(result["signature_verified"])
        self.assertEqual(result["scope"], "receipts_only")
        self.assertTrue(result["comparison"]["matched"])
        text = self.sample()
        self.assertIn('duet_window_exceptions{tool="duet-lab",pair="shop"} 0', text)
        self.assertIn(
            'duet_window_valid_until_timestamp_seconds{tool="duet-lab",pair="shop"} '
            + str(created + 600),
            text,
        )
        self.assertNotIn(self.digest, text)
        for node in ("a", "b"):
            self.seal(node, row(1))
        changed = json.loads(self.lab(*self.cli, code=1))["comparison"]
        self.assertEqual(changed["exceptions"], 1)
        self.assertEqual(changed["nodes_disagree"], 0)
        text = self.sample()
        self.assertIn('duet_collector_success{tool="duet-lab",pair="shop"} 1', text)
        self.assertIn('duet_window_exceptions{tool="duet-lab",pair="shop"} 1', text)
        for n in "ab":
            self.assertIn('duet_window_missing{tool="duet-lab",pair="shop",node="' + n + '"} 1', text)
        self.assertIn("Hold", self.lab(*self.cmd, code=1))
        (self.root / "b").unlink()
        self.failure(*self.cli)

    def test_a_signed_attempt_cannot_be_omitted_even_if_every_ledger_supplied_matches(self):
        self.standard()
        self.seal("uncertain", row(3))
        self.record(("paid", "client"), ("waiting", "uncertain"))
        self.failure(*self.cli)
        args = [*self.cli, "--uncertain", "uncertain"]
        for stage in ("absent", "partial", "present", "different"):
            if stage == "partial":
                self.seal("a", row(1), row(2), row(3))
            if stage == "present":
                self.seal("b", row(1), row(2), row(3))
            if stage == "different":
                self.seal("b", row(1), row(2), row(3, "other"))
            result = json.loads(self.lab(*args, code=1))["comparison"]
            self.assertEqual(result["uncertain"][stage], 1)
            self.assertFalse(result["matched"])
            self.assertIn(
                'duet_window_uncertain{tool="duet-lab",pair="shop",outcome="' + stage + '"} 1',
                self.sample(),
            )
        self.record(("paid", "client"))
        self.failure(*args)
        self.record(("paid", "client"), ("waiting", "uncertain"), ("other", "client"))
        self.failure(*args)

    def test_reject_changed_signed_records_wrong_key_bad_scope_or_revoked_operator(self):
        self.standard()
        self.lab(*self.cli)
        for option, value in [
            ("--window", "other"),
            ("--identity", "other"),
            ("--allowed-signers", "missing"),
            ("--a", "b"),
            ("--client", "b"),
            ("--record", "record.sig"),
        ]:
            cmd = self.cli.copy()
            cmd[cmd.index(option) + 1] = value
            self.failure(*cmd)
        self.failure(*self.cli, "--signature", "missing")
        (self.root / "secret").chmod(0o644)
        self.failure(*self.cli)
        (self.root / "secret").chmod(0o600)
        (self.root / "revoked").write_text(self.pub)
        self.failure(*self.cli)
        (self.root / "revoked").write_text("# policy\n")
        path = self.root / "record"
        raw = json.loads(path.read_bytes())
        for dt in (3600, -3600):
            path.write_text(json.dumps(dict(raw, created_at=raw["created_at"] + dt)))
            self.sign()
            self.failure(*self.cli)
        path.write_text(json.dumps(raw))
        self.failure(*self.cli)
        self.sign()
        self.lab(*self.cli)
        self.seal("client", row(1))
        self.failure(*self.cli)

    def test_repeated_inputs_cannot_publish_a_clean_window(self):
        self.standard()
        for earlier in (
            "--window=yesterday",
            "--pair=other",
            "--max-age-seconds=0",
            "--record=other",
            "--directory=other",
        ):
            with self.subTest(earlier=earlier):
                self.lab("audit-window", earlier, *self.cli[1:], code=2)
                self.assertEqual(list(self.out.iterdir()), [])

        self.lab(*self.cli, "--client-item", "paid", "--client-item=paid", code=2)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_no_acks_with_custom_names_and_an_independent_tree(self):
        self.seal("no-acks")
        self.seal("a", row(1))
        self.seal("b")
        self.seal("uncertain", row(1))
        (self.root / "tree.json").write_text(
            json.dumps(
                dict(schema=1, path="/sample", files=1, bytes=5, directories=0, tree_sha256="a" * 64)
            )
        )
        self.record(("done", "no-acks"), ("pending", "uncertain"), ("site", "tree"))
        args = [*self.cli, "--uncertain", "uncertain"]
        args[args.index("--client") + 1] = "no-acks"
        self.failure(*args)
        self.failure(*args, "--client-item", "done", "--uncertain-item", "done")
        self.failure(*args, "--client-item", "pending", "--uncertain-item", "done")
        r = json.loads(self.lab(*args, "--client-item", "done", "--uncertain-item", "pending", code=1))
        self.assertEqual(r["other_items"], 1)
        self.assertEqual(r["comparison"]["acknowledged"], 0)
        self.assertEqual(r["comparison"]["uncertain"]["partial"], 1)

    def test_recheck_signature_after_reading_all_inputs(self):
        from duet_lab import window

        self.standard()
        parser = argparse.ArgumentParser()
        window.options(parser.add_subparsers(dest="action"))
        absolute = [self.cli[0]]
        for key, val in zip(self.cmd[1::2], self.cmd[2::2]):
            absolute.extend(
                [
                    key,
                    str(self.root / val)
                    if key
                    in (
                        "--client",
                        "--record",
                        "--allowed-signers",
                        "--revoked-keys",
                        "--a",
                        "--b",
                        "--key-file",
                    )
                    else val,
                ]
            )
        args = parser.parse_args([*absolute, "--directory", str(self.out), "--json"])
        real = ledger.reconcile

        def revoke(*args, **kwargs):
            report = real(*args, **kwargs)
            (self.root / "revoked").write_text(self.pub)
            return report

        with (
            mock.patch.object(ledger, "reconcile", side_effect=revoke) as called,
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(window.command(args, parser), 2)
        called.assert_called_once()
        self.assertEqual(out.getvalue(), "")
        self.assertIn('duet_collector_success{tool="duet-lab",pair="shop"} 0', self.sample())

        # A different, valid signature over a second approval cannot authorize
        # a comparison made with the original client's digest.
        (self.root / "revoked").write_text("# empty list\n")

        def replace_review(*args, **kwargs):
            report = real(*args, **kwargs)
            self.seal("client", row(1))
            self.record(("paid", "client"))
            return report

        with (
            mock.patch.object(ledger, "reconcile", side_effect=replace_review) as called,
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(window.command(args, parser), 2)
        called.assert_called_once()
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("duet_window_exceptions", self.sample())
        changed = json.loads(self.lab(*self.cli, code=1))["comparison"]
        self.assertEqual(changed["a"]["extra"], 1)

    def test_refuse_busy_directory_and_foreign_or_aliased_files(self):
        self.standard()
        self.lab(*self.cli)
        original = self.metric.read_bytes()
        with (self.out / ("." + self.metric.name + ".lock")).open("ab") as fp:
            fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.lab(*self.cli, code=2)
        self.assertEqual(original, self.metric.read_bytes())
        self.metric.unlink()
        victim = self.root / "secret"
        self.metric.symlink_to(victim)
        self.lab(*self.cli, code=2)
        self.assertTrue(self.metric.is_symlink())
        self.metric.unlink()
        os.link(victim, self.metric)
        self.lab(*self.cli, code=2)
        self.assertTrue(os.path.samefile(victim, self.metric))
        self.assertEqual(victim.read_bytes(), self.key)
        self.metric.unlink()
        self.metric.write_bytes(b"other exporter\n")
        self.lab(*self.cli, code=2)
        self.assertEqual(self.metric.read_bytes(), b"other exporter\n")
        self.metric.write_bytes(original)
        args = self.cli.copy()
        args[args.index("--b") + 1] = str(self.metric)
        self.lab(*args, code=2)
        self.assertEqual(original, self.metric.read_bytes())

    def test_a_signed_survivor_can_never_publish_a_two_node_result(self):
        self.standard()
        self.lab(*self.cli)
        original = self.metric.read_bytes()
        common = self.cmd[: self.cmd.index("--a")] + ["--client", "client"]
        for node, lost in (("a", "b"), ("b", "a")):
            with self.subTest(node=node):
                single = [*common, "--survivor", node, "--" + node, node]
                self.lab(*common, "--" + node, node, code=2)
                self.lab(*single, "--" + lost, lost, code=2)
                self.lab(*common, "--survivor", lost, "--" + node, node, code=2)
                self.lab(*single, "--directory", "exporter", code=2)
                (self.root / lost).unlink()
                report = json.loads(self.lab(*single, "--json"))
                self.assertEqual(report["scope"], "survivor_receipts_only")
                self.assertTrue(report["signature_verified"])
                self.assertTrue(report["comparison"]["matches_client"])
                self.assertEqual(report["comparison"]["unobserved"], lost)
                self.assertNotIn("matched", report["comparison"])
                self.assertNotIn("nodes_disagree", report["comparison"])
                self.assertIn(lost.upper() + " was not inspected", self.lab(*single))
                self.seal(node, row(1))
                result = json.loads(self.lab(*single, "--json", code=1))
                self.assertEqual(result["comparison"][node]["missing"], 1)
                self.assertFalse(result["comparison"]["matches_client"])
                self.assertEqual(original, self.metric.read_bytes())
                for name in "ab":
                    self.seal(name, row(1), row(2))

    def test_missing_server_is_no_reason_to_drop_a_signed_uncertain_ledger(self):
        self.standard()
        self.seal("uncertain", row(3))
        self.record(("paid", "client"), ("waiting", "uncertain"))
        (self.root / "a").unlink()
        args = list(self.cmd)
        idx = args.index("--a")
        args[idx : idx + 2] = ["--survivor", "b"]
        self.lab(*args, code=2)
        args.extend(["--uncertain", "uncertain"])
        for outcome in ("absent", "present", "different"):
            if outcome != "absent":
                self.seal("b", row(1), row(2), row(3, "stale" if outcome == "different" else None))
            result = json.loads(self.lab(*args, "--json", code=1))["comparison"]
            self.assertEqual(result["uncertain"][outcome], 1)
            self.assertEqual(result["exceptions"], 1)
            self.assertIn("Hold", self.lab(*args, code=1))
        (self.root / "revoked").write_text(self.pub)
        self.lab(*args, code=2)
        self.assertFalse(self.metric.exists())
