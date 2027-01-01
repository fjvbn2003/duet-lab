"""Signed, read-only standby checks. These fixtures do not start services."""

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

from test_checkpoint import DIGEST, NAMESPACE, Fixture

from duet_lab import bundle, standby
from duet_lab.protocol import METRICS

REVIEWED = {
    "couchduet": dict(changes=[], blocked=False),
    "s3duet": dict(changes=[], prefix="2026/", blocked=False),
    "natsduet": dict(
        first_pending=None,
        last_pending=None,
        reason=None,
        blocked=False,
        source_sha256="0" * 64,
        target_sha256="2" * 64,
    ),
    "ociduet": dict(missing=[], objects=[dict(digest="sha256:" + DIGEST)], root="sha256:" + DIGEST),
}
COUNTS = {
    "couchduet": dict(attachments=1, documents=2, tombstones=3),
    "s3duet": dict(objects=3, bytes=17),
    "natsduet": dict(messages=2),
    "ociduet": dict(blobs=2, manifests=1, total_bytes=256),
    "gitduet": dict(refs=2),
}


def report(tool, verified=True):
    return dict(tool=tool, schema=1, verified=verified, metrics=COUNTS[tool].copy())


@unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH is required")
class Standby(Fixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.programs = {}
        self.signers = self.root / "signers"
        self.revoked = self.root / "revocations"
        self.revoked.write_text("# empty\n")
        self.approved = self.root / "approved"
        self.approved.mkdir()
        self.original = {"gitduet": self.source, "sqliteduet": self.db}
        self.targets = {"gitduet": str(self.root / "bare git"), "sqliteduet": str(self.root / "db")}
        self.challenge = self.root / "request"
        self.challenge.write_text("c" * 64 + "\n")
        self.key = self.root / "backup.key"
        self.key.write_bytes(os.urandom(32))
        self.key.chmod(0o600)
        items = []
        for tool, fields in REVIEWED.items():
            target = ("tls" if tool == "natsduet" else "https") + "://private-b.invalid/example"
            if tool == "ociduet":
                target += "@sha256:" + DIGEST
            self.targets[tool] = target
            path = self.approved / (tool + ".json")
            path.write_text(
                json.dumps(
                    dict(
                        tool=tool,
                        schema=1,
                        source="https://private-a.invalid/source",
                        target=target,
                        approval="a" * 64,
                        standby_sha256=DIGEST,
                        metrics=dict.fromkeys(METRICS[tool], 0),
                        **fields,
                    )
                )
            )
            self.original[tool] = path
            items.extend(["--item", tool, path])
        self.names = {"gitduet": "repo", "sqliteduet": "orders", **{tool: tool for tool in REVIEWED}}
        self.invoke(*self.build, "--item", "orders", self.db, *items)
        self.shell("-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", "key")
        self.public = (self.root / "key.pub").read_text()
        self.signers.write_text(f'reviewer namespaces="{NAMESPACE}" ' + self.public)
        self.shell("-Y", "sign", "-n", NAMESPACE, "-f", "key", "record.json")
        (self.root / "key").unlink()
        self.pins = {}
        for name in self.names:
            binary = self.root / name
            source = b"# local test fixture\n"
            binary.write_bytes(source)
            self.programs[name] = binary
            self.pins[name] = {"files": {"bin/" + name: hashlib.sha256(source).hexdigest()}}
        self.policy = [
            "audit-standby",
            *self.scope,
            "--record",
            self.out,
            "--allowed-signers",
            self.signers,
            "--revoked-keys",
            self.revoked,
            "--identity",
            "reviewer",
            "--max-age-seconds",
            "600",
            "--deadline",
            "60",
        ]

    def shell(self, *args):
        subprocess.run(
            ["ssh-keygen", *args],
            cwd=self.root,
            check=True,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=10,
        )

    def arguments(self, tool):
        args = [
            *self.policy,
            "--item",
            self.names[tool],
            "--tool",
            self.programs[tool],
            "--input",
            self.original[tool],
            "--target",
            self.targets[tool],
        ]
        if tool == "s3duet":
            args.extend(["--prefix", "2026/"])
        if tool == "sqliteduet":
            args.extend(
                [
                    "--key-file",
                    self.key,
                    "--challenge-file",
                    self.challenge,
                    "--max-snapshot-age-seconds",
                    "120",
                ]
            )
        return [*args, "--json"]

    def execute(self, args, code=0, *, pins=True):
        parser = argparse.ArgumentParser()
        standby.options(parser.add_subparsers())
        args = parser.parse_args(list(map(str, args)))
        with contextlib.ExitStack() as stack:
            if pins:
                stack.enter_context(mock.patch.object(bundle, "inventory", return_value=self.pins))
            out = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            err = stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            status = standby.command(args)
        message = out.getvalue() + err.getvalue()
        self.assertEqual(status, code, message)
        for word in (
            str(self.root),
            "private-a",
            "private-b",
            "private-project",
            DIGEST,
            "c" * 64,
            "e" * 64,
            "private service error",
            self.public.strip(),
            "not-a-token",
        ):
            self.assertNotIn(word, message)
        if code == 2:
            self.assertEqual(out.getvalue(), "")
            return err.getvalue()
        return json.loads(out.getvalue()) if args.json else out.getvalue()

    def process(self, tool, *, before=None, value=None, code=0):
        def reply(argv, **kw):
            if before:
                before()
            self.assertEqual(argv[0], sys.executable)
            self.assertIn("-I", argv[:3])
            self.assertLessEqual(kw["timeout"], 60)
            self.assertEqual(argv[-1], self.targets[tool])
            self.assertNotIn("private-a", str(argv))
            self.assertNotIn("not-a-token", str(argv))
            self.assertNotIn("standby_sha256", str(argv))
            self.assertNotIn("apply", argv)
            self.assertNotIn("restore", argv)
            self.assertIn("verify" if tool == "sqliteduet" else "audit", argv)
            if tool == "ociduet":
                self.assertNotIn("--expect-sha256", argv)
                self.assertTrue(argv[-1].endswith("@sha256:" + DIGEST))
            else:
                self.assertEqual(argv.count("--expect-sha256"), 1)
                self.assertEqual(
                    argv[argv.index("--expect-sha256") + 1], "b" * 64 if tool == "sqliteduet" else DIGEST
                )
            self.assertNotIn("S3DUET_A_SECRET_ACCESS_KEY", kw["env"])
            self.assertNotIn("GITHUB_TOKEN", kw["env"])
            if tool == "sqliteduet":
                self.assertIn("c" * 64, argv)
                self.assertIn("993", argv)
                self.assertIn("27", argv)
                self.assertIn("120", argv)
                self.assertIn(str(self.key), argv)
                body = json.loads(self.db.read_bytes())
            else:
                self.assertIn("--json", argv)
                body = report(tool)
            if tool == "s3duet":
                self.assertIn("--prefix=2026/", argv)
                self.assertEqual(kw["env"].get("S3DUET_B_SECRET_ACCESS_KEY"), "not-a-token")
            else:
                self.assertNotIn("S3DUET_B_SECRET_ACCESS_KEY", kw["env"])
            return subprocess.CompletedProcess(
                argv, code, json.dumps(body if value is None else value), "private service error"
            )

        return mock.patch.object(standby, "run", side_effect=reply)

    def test_read_one_verified_copy_without_using_the_approval_as_a_digest(self):
        env = dict(
            S3DUET_A_SECRET_ACCESS_KEY="secret-on-a",
            S3DUET_B_SECRET_ACCESS_KEY="not-a-token",
            GITHUB_TOKEN="not-a-token",
        )
        with mock.patch.dict(os.environ, env):
            for tool in self.names:
                with self.subTest(tool=tool), self.process(tool) as launched:
                    result = self.execute(self.arguments(tool))
                    launched.assert_called_once()
                    self.assertTrue(result["verified"])
                    self.assertTrue(result["signature_verified"])
                    self.assertEqual(result["scope"], "one_standby_item")
                    self.assertEqual(result["other_items"], 5)
                    self.assertEqual(result["tool"], tool)
                    self.assertEqual(result["metrics"], COUNTS.get(tool, {"snapshot_bytes": 4096}))

    def test_reject_a_different_program_and_check_the_approved_bytes_before_launch(self):
        cmd = self.arguments("gitduet")
        with mock.patch.object(standby, "run") as launched:
            self.execute(cmd, 2, pins=False)
            self.programs["gitduet"].write_bytes(b"print('private-project')")
            self.execute(cmd, 2)
            self.programs["gitduet"].unlink()
            self.programs["gitduet"].symlink_to(self.programs["s3duet"])
            self.execute(cmd, 2)
            launched.assert_not_called()

    def test_missing_or_replaced_original_scope_and_origin_must_stop_before_the_audit(self):
        with mock.patch.object(standby, "run") as launched:
            for tool, flag, replacement in [
                ("sqliteduet", "--challenge-file", self.db),
                ("s3duet", "--prefix", "other/"),
                ("s3duet", "--target", "https://private-somewhere.invalid/example"),
                ("ociduet", "--target", self.targets["ociduet"].split("@")[0] + ":latest"),
                ("natsduet", "--window", "other"),
                ("couchduet", "--item", "repo"),
                ("gitduet", "--input", self.db),
                ("gitduet", "--pair", "other"),
                ("gitduet", "--identity", "other"),
                ("gitduet", "--record", self.source),
                ("sqliteduet", "--max-snapshot-age-seconds", 0),
            ]:
                args = self.arguments(tool)
                args[args.index(flag) + 1] = replacement
                self.execute(args, 2)
            for tool, flag in [
                ("s3duet", "--prefix"),
                ("sqliteduet", "--challenge-file"),
                ("sqliteduet", "--key-file"),
                ("sqliteduet", "--max-snapshot-age-seconds"),
            ]:
                args = self.arguments(tool)
                i = args.index(flag)
                self.execute(args[:i] + args[i + 2 :], 2)
            self.execute(self.arguments("gitduet") + ["--tls-first"], 2)
            self.execute(self.arguments("couchduet") + ["--expect-head", "refs/heads/main"], 2)
            self.source.write_bytes(self.source.read_bytes() + b"\n")
            self.execute(self.arguments("gitduet"), 2)
            self.revoked.write_text(self.public)
            self.execute(self.arguments("ociduet"), 2)
            launched.assert_not_called()

    def test_recheck_approval_after_reading_and_fail_closed_on_malformed_counts(self):
        cmd = self.arguments("gitduet")
        mismatch = report("gitduet", False)
        with self.process("gitduet", value=mismatch, code=1):
            result = self.execute(cmd, 1)
            self.assertFalse(result["verified"])
            self.assertIn("Hold", self.execute(cmd[:-1], 1))
        for invalid, code in [
            (mismatch, 0),
            (report("gitduet"), 1),
            (report("ociduet"), 0),
            (dict(report("gitduet"), metrics={"refs": True}), 0),
            (dict(report("gitduet"), schema=True), 0),
            (dict(report("gitduet"), extra="private service error"), 0),
            ({}, 1),
        ]:
            with self.process("gitduet", value=invalid, code=code):
                self.execute(cmd, 2)
        with self.process("sqliteduet", value=dict(json.loads(self.db.read_bytes()), user_version=40)):
            self.execute(self.arguments("sqliteduet"), 2)
        with self.process("gitduet", before=lambda: self.revoked.write_text(self.public)) as launched:
            self.execute(cmd, 2)
            launched.assert_called_once()

    def test_reject_late_changes_and_expired_records_even_after_a_valid_response(self):
        cmd = self.arguments("gitduet")
        issued = json.loads(self.out.read_bytes())["created_at"]
        # Authenticate before and after the scan. An expired record cannot clear B.
        with mock.patch("time.time", side_effect=[issued, issued + 601]), self.process("gitduet") as proc:
            self.execute(cmd, 2)
            proc.assert_called_once()
        with self.process("gitduet", before=lambda: self.source.write_bytes(b"changed")) as proc:
            self.execute(cmd, 2)
            proc.assert_called_once()
        sqlite = self.arguments("sqliteduet")
        with self.process("sqliteduet", before=lambda: self.challenge.write_text("a" * 64)) as proc:
            self.execute(sqlite, 2)
            proc.assert_called_once()

    def test_repeated_standby_target_or_limits_stop_before_reading(self):
        parser = argparse.ArgumentParser()
        standby.options(parser.add_subparsers())
        cmd = list(map(str, self.arguments("s3duet")))
        for first in ["--target=other", "--deadline=300", "--prefix=", "--item=other"]:
            with self.subTest(first=first), contextlib.redirect_stderr(io.StringIO()) as err:
                with self.assertRaises(SystemExit) as failure:
                    parser.parse_args([cmd[0], first, *cmd[1:]])
                self.assertEqual(failure.exception.code, 2)
                self.assertNotIn(self.targets["s3duet"], err.getvalue())

    def test_reject_incompatible_options_and_enforce_a_single_deadline(self):
        with mock.patch.object(standby, "run") as launched:
            short = self.arguments("gitduet")
            short[short.index("--deadline") + 1] = "2"
            self.execute(short, 2)
            for tool, extra in [
                ("natsduet", ["--allow-loopback-plaintext"]),
                ("s3duet", ["--tls-first"]),
                ("natsduet", ["--max-bytes", "0"]),
                ("gitduet", ["--max-bytes", "1"]),
                ("gitduet", ["--max-items", "1"]),
                ("gitduet", ["--expect-head", "HEAD"]),
                ("gitduet", ["--ca-file", self.source]),
                ("sqliteduet", ["--allow-loopback-plaintext"]),
            ]:
                with self.subTest(tool=tool, extra=extra):
                    self.execute(self.arguments(tool) + extra, 2)
            launched.assert_not_called()
        with self.process("gitduet", before=lambda: self.programs["gitduet"].write_bytes(b"changed")):
            self.execute(self.arguments("gitduet"), 2)

    def test_plaintext_exception_only_accepts_a_matching_loopback_ip(self):
        from duet_lab.arena import LabError

        args = argparse.Namespace(
            allow_loopback_plaintext=True,
            ca_file=None,
            tls_first=False,
            max_items=None,
        )
        for host in (
            "localhost",
            "192.0.2.1",
            "b.invalid",
            "user@127.0.0.1",
            "[2001:db8::3]",
            "127.0.0.1@b.invalid",
        ):
            args.target = "http://" + host + "/shop"
            with self.subTest(host=host), self.assertRaises((LabError, ValueError)):
                standby.network(args, "couchduet", vars(args))
        for host in ("127.0.0.1", "[::1]"):
            args.target = "http://" + host + "/shop"
            self.assertEqual(standby.network(args, "couchduet", vars(args)), ["--allow-http"])
        args.target = "nats://127.0.0.1:4333/SHOP"
        self.assertEqual(standby.network(args, "natsduet", vars(args)), ["--allow-plaintext"])

    def test_failure_reports_the_failed_stage_without_disclosing_inputs(self):
        cmd = self.arguments("gitduet")
        self.assertIn("client file", self.execute(cmd, 2, pins=False))
        with self.process("gitduet", value={}):
            self.assertIn("response from B", self.execute(cmd, 2))
        with self.process("gitduet", before=lambda: self.revoked.write_text(self.public)):
            self.assertIn("final", self.execute(cmd, 2))
        self.assertIn("signer", self.execute(cmd, 2))
        self.revoked.write_text("# empty\n")
        self.source.write_text("private-project")
        self.assertIn("input", self.execute(cmd, 2))
