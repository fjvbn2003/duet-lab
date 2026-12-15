"""Require operator approval of the actual directory reference used by the probe."""

import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "duet-checkpoint@fjvbn2003.github.io"


@unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH is needed for signature checks")
class SignedTree(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "duet_weedduet_shop.prom"
        self.calls = self.root / "calls"
        self.ref = self.root / "tree.json"
        self.record = self.root / "record"
        self.scope = ["--pair", "shop", "--window", "b1"]
        self.ref.write_text(
            json.dumps(
                dict(
                    schema=1,
                    path="/buckets/private-orders",
                    files=12,
                    directories=0,
                    bytes=27,
                    tree_sha256="c" * 64,
                )
            )
        )
        self.tool = self.root / "weedduet"
        self.command = [
            "collect",
            *self.scope,
            "--directory",
            ".",
            "--deadline",
            "8",
            "--tree-reference",
            self.ref,
            "--tree-checkpoint",
            self.record,
            "--item-name",
            "orders",
            "--allowed-signers",
            "signers",
            "--identity",
            "ops",
            "--max-record-age-seconds",
            "120",
        ]
        self.execute(
            "checkpoint", "build", *self.scope, "--out", self.record, "--item", "orders", self.ref
        )
        self.cli("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", "key", "-C", "fixture")
        self.public = (self.root / "key.pub").read_text()
        (self.root / "signers").write_text(f'ops namespaces="{NAMESPACE}" ' + self.public)
        self.sign()
        self.helper()

    def cli(self, *args, stdin=None):
        return subprocess.run(
            [str(a) for a in args],
            check=True,
            capture_output=True,
            cwd=self.root,
            timeout=15,
            input=stdin,
        ).stdout

    def execute(self, *args, expected=0):
        result = subprocess.run(
            [ROOT / "duet-lab", *map(str, args)],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        for value in ("private-orders", "c" * 64, "ssh-ed25519", "Traceback"):
            self.assertNotIn(value, result.stdout + result.stderr)
        return result

    def helper(self, check="pass"):
        self.tool.write_text(f"""#!/usr/bin/env python3
import json,sys,time
with open("calls","a") as stream:
    print(sys.argv[1],file=stream)
if sys.argv[1]=="verify":
    print(json.dumps(dict(files_a=12,files_b=12,tree_sha256="c"*64,
      counts=dict(only_a=0,only_b=0,kind_mismatch=0,content_differs=0,unreadable_a=0,unreadable_b=0))))
elif sys.argv[1]=="check":
    {check}
    print(json.dumps(dict(schema=1,tool="weedduet",healthy=True,reasons=[],nodes=dict(a=True,b=True),
                         metrics=dict(heartbeat_age_seconds=1))))
else: raise SystemExit(4)
""")
        self.tool.chmod(0o700)

    def sign(self):
        output = self.cli(
            "ssh-keygen", "-Y", "sign", "-f", "key", "-n", NAMESPACE, stdin=self.record.read_bytes()
        )
        (self.root / "record.sig").write_bytes(output)

    def collect(self, *args, expected=2):
        self.execute(*(args or self.command), self.tool, expected=expected)
        text = self.out.read_text()
        suffix = '{tool="weedduet",pair="shop"} '
        self.assertIn("duet_collector_success" + suffix + str(int(expected == 0)), text)
        self.assertIn("duet_healthy" + suffix + str(int(expected == 0)), text)
        if expected == 0:
            self.assertIn("duet_weedduet_tree_reference_signed" + suffix + "1", text)
        else:
            self.assertNotIn("duet_weedduet_tree_reference_signed", text)
            self.assertNotIn("duet_weedduet_tree_verified", text)
        for private in ("private-orders", "tree.json", "c" * 64, "ops", "b1", "orders"):
            self.assertNotIn(private, text)

    def test_signature_and_exact_bytes_checked_before_connecting_and_cached_success_replaced(self):
        (self.root / "key").unlink()
        self.collect(expected=0)
        self.assertEqual(self.calls.read_text().splitlines(), ["verify", "check"])
        self.ref.write_bytes(self.ref.read_bytes() + b" ")
        self.collect()
        self.assertEqual(self.calls.read_text().splitlines(), ["verify", "check"])

    def test_revocation_corruption_wrong_scope_or_incomplete_policy_never_contacts_nodes(self):
        (self.root / "revoked").write_text(self.public)
        self.collect(*self.command, "--revoked-keys", "revoked")
        for item in [
            "--allowed-signers",
            "--identity",
            "--item-name",
            "--tree-checkpoint",
            "--window",
            "--max-record-age-seconds",
        ]:
            i = self.command.index(item)
            with self.subTest(missing=item):
                self.collect(*self.command[:i], *self.command[i + 2 :])
        for old, new in [("ops", "other"), ("b1", "b2"), ("orders", "wrong"), ("120", "0")]:
            self.collect(*[new if arg == old else arg for arg in self.command])
        (self.root / "record.sig").write_text("bad signature")
        self.collect()
        self.assertFalse(self.calls.exists())

    def test_even_a_signed_record_must_match_the_digest_and_clock(self):
        pristine = self.record.read_text()
        for variant in ("digest", "age", "future", "tool"):
            doc = json.loads(pristine)
            if variant == "digest":
                doc["items"][0]["expect_sha256"] = "d" * 64
            if variant == "age":
                doc["created_at"] -= 180
            if variant == "future":
                doc["created_at"] += 180
            if variant == "tool":
                doc["items"][0]["tool"] = "s3duet"
            self.record.write_text(json.dumps(doc))
            self.sign()
            self.collect()
        self.assertFalse(self.calls.exists())

    def test_change_during_heartbeat_prevents_a_success_sample(self):
        self.helper("open('tree.json','w').close()")
        self.collect()
        self.assertEqual(self.calls.read_text().splitlines(), ["verify", "check"])

    def test_key_revoked_during_a_probe_is_rechecked_before_publication(self):
        (self.root / "revoked").write_text("# no revocations yet\n")
        self.helper("open('revoked','w').write(open('key.pub').read())")
        self.collect(*self.command, "--revoked-keys", "revoked")
        self.assertEqual(self.calls.read_text().splitlines(), ["verify", "check"])

    def test_expiry_during_probe_is_checked_again(self):
        self.helper("time.sleep(3)")
        row = json.loads(self.record.read_text())
        row["created_at"] = int(time.time()) - 118
        self.record.write_text(json.dumps(row))
        self.sign()
        self.collect()
        self.assertEqual(self.calls.read_text().splitlines(), ["verify", "check"])


if __name__ == "__main__":
    unittest.main()
