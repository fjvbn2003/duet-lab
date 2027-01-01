"""Test signed, offline recovery records using only disposable identities."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ENTRY = Path(__file__).resolve().parents[1] / "duet-lab"
NAMESPACE = "duet-checkpoint@fjvbn2003.github.io"
DIGEST = "d" * 64


def plan():
    return dict(
        schema=1,
        tool="gitduet",
        approval="a" * 64,
        standby_sha256=DIGEST,
        create=["refs/heads/private-project"],
        changes=[dict(action="create", ref="refs/heads/private-project", current=None, source="0" * 40)],
        advance=[],
        retain=[],
        blocked=[],
    )


def receipt():
    return dict(
        schema=2,
        pair="shop",
        started_at=int(time.time()),
        bytes=4096,
        sha256="b" * 64,
        application_id=993,
        user_version=27,
        challenge="c" * 64,
        hmac_sha256="e" * 64,
    )


def client_receipt():
    return dict(schema=1, source="client", count=12, pair="shop", window="batch-9", sha256=DIGEST)


def tree():
    return dict(
        schema=1, path="/buckets/private-orders", files=12, directories=0, bytes=27, tree_sha256="c" * 64
    )


class Fixture:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "private input.json"
        self.source.write_text(json.dumps(plan()))
        self.db = self.root / "db.duet.json"
        self.db.write_text(json.dumps(receipt()))
        self.out = self.root / "record.json"
        self.scope = ["--pair", "shop", "--window", "batch-9"]
        self.build = ["build", *self.scope, "--out", self.out, "--item", "repo", self.source]

    def invoke(self, *args, status=0):
        proc = subprocess.run(
            [sys.executable, str(ENTRY), "checkpoint", *map(str, args)],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, status, (proc.stdout, proc.stderr))
        self.assertNotIn("Traceback", proc.stderr)
        if status:
            self.assertEqual(proc.stdout, "")
            self.assertNotIn("private-project", proc.stderr)
            self.assertNotIn(DIGEST, proc.stderr)
        return proc.stdout


class Checkpoint(Fixture, unittest.TestCase):
    def test_repeated_pair_cannot_redirect_a_new_record(self):
        self.invoke(*self.build, "--pair=other", status=2)
        self.assertFalse(self.out.exists())

    def test_build_uses_only_labels_and_digests_and_never_overwrites(self):
        self.invoke(*self.build, "--item", "orders", self.db)
        data = self.out.read_text()
        doc = json.loads(data)
        self.assertEqual([x["name"] for x in doc["items"]], ["orders", "repo"])
        self.assertEqual(
            doc["items"][1]["input_sha256"], hashlib.sha256(self.source.read_bytes()).hexdigest()
        )
        self.assertEqual(doc["items"][1]["expect_sha256"], DIGEST)
        self.assertEqual(doc["items"][0]["tool"], "sqliteduet")
        self.assertEqual(doc["items"][0]["expect_sha256"], "b" * 64)
        for text in (
            "private-project",
            "approval",
            "a" * 64,
            "c" * 64,
            "e" * 64,
            "challenge",
            str(self.root),
        ):
            self.assertNotIn(text, data)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        self.invoke(*self.build, status=1)
        self.assertEqual(self.out.read_text(), data)

    def test_rejects_missing_duplicate_or_blocked_inputs(self):
        for other in (
            {**plan(), "schema": True},
            {**plan(), "tool": "unknown"},
            {**plan(), "tool": []},
            {**plan(), "blocked": ["refs/tags/v1"]},
            {**plan(), "standby_sha256": "ab"},
            {**plan(), "approval": DIGEST.upper()},
            {**plan(), "extra": 1},
            {**receipt(), "pair": "other"},
            {**receipt(), "schema": 1},
            {**receipt(), "bytes": True},
            {**receipt(), "challenge": None},
            {**receipt(), "hmac_sha256": "00"},
            {"verified": True},
            [plan()],
        ):
            self.source.write_text(json.dumps(other))
            self.invoke(*self.build, status=1)
            self.assertFalse(self.out.exists())
        self.source.write_text(json.dumps(plan())[:-1] + ',"tool":"gitduet"}')
        self.invoke(*self.build, status=1)
        self.source.write_text(json.dumps(plan()))
        self.invoke(*self.build, "--item", "repo", self.db, status=1)
        self.invoke(*self.build, "--item", "not a label", self.db, status=1)
        self.assertFalse(self.out.exists())

    def test_read_network_plans_and_reject_conflicts(self):
        from duet_lab.arena import LabError
        from duet_lab.checkpoint import from_input
        from duet_lab.protocol import METRICS

        root = "sha256:" + DIGEST
        for tool, fields in {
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
            "ociduet": dict(missing=[], objects=[dict(digest=root)], root=root),
        }.items():
            with self.subTest(tool=tool):
                row = dict(
                    tool=tool,
                    schema=1,
                    source="https://a.example.org/repo",
                    target="https://b.example.org/repo",
                    approval="a" * 64,
                    standby_sha256=DIGEST,
                    metrics=dict.fromkeys(METRICS[tool], 0),
                    **fields,
                )
                if tool == "ociduet":
                    row["target"] += "@" + root
                self.assertEqual(from_input(json.dumps(row).encode(), "shop"), (tool, DIGEST))
                invalid = {"root": "sha256:" + "a" * 64} if tool == "ociduet" else {"blocked": True}
                for bad in [invalid, dict(standby_sha256="0"), dict(metrics=None), dict(approval=None)]:
                    with self.assertRaises(LabError):
                        from_input(json.dumps({**row, **bad}).encode(), "shop")

    def test_only_a_closed_client_receipt_in_this_window_and_a_complete_tree(self):
        for fields, changes in (
            (
                client_receipt(),
                [
                    {"schema": True},
                    {"source": "a"},
                    {"source": "b"},
                    {"pair": "other"},
                    {"window": "yesterday"},
                    {"count": True},
                    {"count": 0},
                    {"count": 2**63},
                    {"sha256": None},
                    {"extra": 1},
                ],
            ),
            (
                tree(),
                [
                    {"schema": True},
                    {"path": "/../orders"},
                    {"files": 0},
                    {"bytes": None},
                    {"directories": True},
                    {"tree_sha256": "b" * 63},
                    {"approval": "c" * 64},
                ],
            ),
        ):
            for diff in changes:
                with self.subTest(diff=diff):
                    self.source.write_text(json.dumps(dict(fields, **diff)))
                    self.invoke(*self.build, status=1)
                    self.assertFalse(self.out.exists())

    def test_safe_paths(self):
        self.source.unlink()
        self.source.symlink_to(self.db)
        self.invoke(*self.build, status=1)
        self.source.unlink()
        os.mkfifo(self.source)
        self.invoke(*self.build, status=1)
        self.source.unlink()
        self.source.write_text(json.dumps(plan()))
        self.out.symlink_to(self.root / "missing")
        self.invoke(*self.build, status=1)
        self.assertFalse(self.out.exists())


@unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH is needed for signature checks")
class Signature(Fixture, unittest.TestCase):
    def prepare(self):
        self.invoke(*self.build, "--item", "orders", self.db)
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", "key", "-C", "fixture"],
            check=True,
            cwd=self.root,
            stdin=subprocess.DEVNULL,
            timeout=15,
        )
        self.public = (self.root / "key.pub").read_text()
        (self.root / "signers").write_text(f'reviewer namespaces="{NAMESPACE}" ' + self.public)
        self.verify = [
            "verify",
            self.out,
            *self.scope,
            "--identity",
            "reviewer",
            "--allowed-signers",
            "signers",
            "--max-age-seconds",
            "600",
        ]
        self.sign()

    def test_repeated_selection_cannot_return_a_different_approved_item(self):
        self.prepare()
        self.invoke(*self.verify, "--select", "repo", "gitduet", "--select", "orders", "sqliteduet", status=2)

    def sign(self, namespace=NAMESPACE):
        signature = subprocess.run(
            ["ssh-keygen", "-Y", "sign", "-n", namespace, "-f", "key"],
            input=self.out.read_bytes(),
            check=True,
            cwd=self.root,
            capture_output=True,
            timeout=15,
        )
        (self.root / "record.json.sig").write_bytes(signature.stdout)

    def test_signed_client_pin_and_tree_do_not_include_application_ids_or_paths(self):
        self.source.write_text(json.dumps(client_receipt()))
        self.db.write_text(json.dumps(tree()))
        self.prepare()
        published = self.out.read_text()
        self.assertNotIn("private-orders", published)
        self.assertNotIn('"count"', published)
        for name, tool, inp, expected in [
            ("orders", "weedduet", self.db, "c" * 64),
            ("repo", "duet-lab", self.source, DIGEST),
        ]:
            args = [*self.verify, "--select", name, tool, "--input", inp]
            self.assertEqual(self.invoke(*args), expected + "\n")
            inp.write_bytes(inp.read_bytes() + b" ")
            self.invoke(*args, status=1)
        self.invoke(*self.verify, "--select", "repo", "weedduet", status=1)

    def test_valid_signature_cannot_relabel_a_receipt_for_another_window(self):
        self.source.write_text(json.dumps(client_receipt()))
        self.prepare()
        row = json.loads(self.out.read_text())
        row["window"] = "newer"
        self.out.write_text(json.dumps(row))
        self.sign()
        args = ["newer" if x == "batch-9" else x for x in self.verify]
        self.invoke(*args, "--select", "repo", "duet-lab", "--input", self.source, status=1)

    def test_keyless_recovery_and_exact_selection(self):
        self.prepare()
        (self.root / "key").unlink()
        result = self.invoke(*self.verify, "--select", "repo", "gitduet", "--input", self.source)
        self.assertEqual(result, DIGEST + "\n")
        self.source.write_text("changed")
        self.invoke(*self.verify, "--select", "repo", "gitduet", "--input", self.source, status=1)
        self.source.unlink()
        self.db.unlink()
        doc = json.loads(self.invoke(*self.verify, "--json"))
        self.assertTrue(doc["signature_verified"])
        self.assertEqual(doc["identity"], "reviewer")
        self.assertEqual(self.invoke(*self.verify, "--select", "orders", "sqliteduet"), "b" * 64 + "\n")
        self.assertIn("gitduet", self.invoke(*self.verify))
        self.invoke(*self.verify, "--select", "orders", "gitduet", status=1)
        self.invoke(*self.verify, "--select", "other", "gitduet", status=1)
        self.invoke(*self.verify, "--input", "unbound", status=2)

    def test_reject_wrong_pair_window_identity_revocation_namespace_and_altered_bytes(self):
        self.prepare()
        for flag, value in [
            ("--pair", "other"),
            ("--window", "batch-8"),
            ("--identity", "other"),
            ("--identity", "*"),
        ]:
            args = self.verify.copy()
            args[args.index(flag) + 1] = value
            self.invoke(*args, status=1)
        self.invoke(*self.verify, "--revoked-keys", "key.pub", status=1)
        self.sign("file")
        self.invoke(*self.verify, status=1)
        self.sign()
        self.out.write_bytes(self.out.read_bytes() + b" ")
        self.invoke(*self.verify, status=1)
        (self.root / "record.json.sig").unlink()
        self.invoke(*self.verify, status=1)

    def test_signed_record_must_reproduce_the_digest_from_a_supplied_plan(self):
        self.prepare()
        doc = json.loads(self.out.read_text())
        item = next(item for item in doc["items"] if item["name"] == "repo")
        item["expect_sha256"] = "9" * 64
        self.out.write_text(json.dumps(doc))
        self.sign()
        self.invoke(*self.verify, "--select", "repo", "gitduet", "--input", self.source, status=1)

    def test_valid_signature_still_needs_fresh_unambiguous_data(self):
        self.prepare()
        doc = json.loads(self.out.read_text())
        for change in (
            dict(created_at=int(time.time()) - 601),
            dict(created_at=int(time.time()) + 300),
            dict(created_at=True),
            dict(items=[]),
            dict(items=doc["items"] * 2),
            dict(schema=True),
            dict(kind="another-format"),
            dict(items=[{**doc["items"][0], "url": "not allowed"}]),
        ):
            self.out.write_text(json.dumps({**doc, **change}))
            self.sign()
            self.invoke(*self.verify, status=1)
