"""Verify an independently signed observation from each member of a disposable pair."""

import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from duet_lab import __main__ as cli
from duet_lab import bundle

NAMESPACE = "duet-client-status@fjvbn2003.github.io"
REQUEST = "9e" * 32
NOW = 1750000000


class ClientPair:
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="client observation ")
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.archive = self.home / "approved.tar"
        script = b"#!/bin/sh\nexit 99\n"
        self.clients = {"s3duet": {"commit": "c" * 40, "files": {"bin/s3duet": bundle.sha(script)}}}
        _, metadata = bundle.layout(self.clients)
        raw = bundle.encode({"bin/s3duet": script, **metadata})
        self.archive.write_bytes(raw)
        self.pin = bundle.sha(raw)
        self.common = ["--pair", "orders", "--challenge", REQUEST]
        self.roots = {side: self.home / ("host " + side) for side in "ab"}
        for name, value in (("inventory", self.clients), ("fetch", None)):
            mock = patch.object(bundle, name, return_value=value)
            obj = mock.start()
            self.addCleanup(mock.stop)
            if name == "fetch":
                obj.side_effect = AssertionError("no fetching")
        for root in self.roots.values():
            self.call("stage", self.archive, "--expect-sha256", self.pin, "--tool", "s3duet", "--root", root)
            self.call("switch", "--root", root, "--from", "none", "--to", self.pin, "--apply")

    def call(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        command = ["duet-lab", "deploy", *map(str, args)]
        with patch("sys.argv", command), redirect_stdout(out), redirect_stderr(err):
            try:
                result = cli.entrypoint()
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, code, err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        self.assertNotIn("DO_NOT_PRINT", err.getvalue() + out.getvalue())
        if code == 2:
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue().strip())
            return err.getvalue()
        if code == 0:
            self.assertEqual(err.getvalue(), "")
        return out.getvalue()

    def capture(self, side="a", *flags, code=0):
        with patch("time.time", return_value=NOW):
            return self.call(
                "capture", "--root", self.roots[side], "--node", side, *self.common, *flags, code=code
            )


class Capture(ClientPair, unittest.TestCase):
    def test_observation_contains_only_the_verified_selection_and_request(self):
        expected = json.loads(self.call("status", "--root", self.roots["a"], "--json"))
        self.assertEqual(
            json.loads(self.capture()),
            {
                "schema": 1,
                "kind": "duet-client-status",
                "pair": "orders",
                "node": "a",
                "challenge": REQUEST,
                "observed_at": NOW,
                "status": expected,
            },
        )
        self.assertEqual(expected["active"], self.pin)
        self.assertEqual({p.name for p in self.roots["a"].iterdir()}, {"ACTIVE", "versions"})

    def test_capture_refuses_ambiguous_request_or_modified_installation(self):
        for option in ("--node", "--pair", "--challenge", "--root"):
            self.capture("a", option, "b", code=2)
        for value in ["", "incomplete", "a" * 63, "A" * 64, "0" * 64, "9" * 64 + "\n"]:
            self.common[-1] = value
            self.capture(code=2)
        self.common = ["--pair", "bad pair", "--challenge", REQUEST]
        self.capture(code=2)
        self.common[1] = "orders"
        (self.roots["a"] / "ACTIVE").write_bytes(b"truncated")
        self.assertEqual(self.capture(code=1), "")


@unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH is needed to verify signatures")
class SignedPair(ClientPair, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.keys = {side: self.home / ("test " + side) for side in "ab"}
        self.paths = {side: self.home / (side + ".json") for side in "ab"}
        for side, secret in self.keys.items():
            subprocess.run(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test key", "-f", secret],
                check=True,
            )
            self.sign(side, self.capture(side).encode())
        self.flags = [
            self.archive,
            "--expect-sha256",
            self.pin,
            "--tool",
            "s3duet",
            *self.common,
            "--max-age-seconds",
            "120",
            "--a",
            self.paths["a"],
            "--b",
            self.paths["b"],
            "--a-key",
            self.public("a"),
            "--b-key",
            self.public("b"),
        ]

    def public(self, side):
        return self.keys[side].with_suffix(".pub")

    def sign(self, side, data, key=None, namespace=NAMESPACE):
        path = self.paths[side]
        path.write_bytes(data)
        signature = subprocess.check_output(
            ["ssh-keygen", "-Y", "sign", "-n", namespace, "-f", self.keys[key or side]],
            input=data,
            stderr=subprocess.DEVNULL,
        )
        Path(str(path) + ".sig").write_bytes(signature)

    def verify(self, *options, code=0, at=NOW + 15, human=False):
        argv = ["compare-signed", *self.flags, *options]
        if not human:
            argv.append("--json")
        with patch("time.time", return_value=at):
            text = self.call(*argv, code=code)
        return text if human or code == 2 else json.loads(text)

    def test_verified_same_selection_has_distinct_signers(self):
        result = self.verify()
        self.assertEqual(result["scope"], "signed-client-status")
        self.assertTrue(result["reports_agree"] and result["matches_expected"])
        self.assertEqual(result["pair"], "orders")
        self.assertEqual(result["challenge"], REQUEST)
        self.assertEqual(result["checked_at"], NOW + 15)
        nodes = result["nodes"]
        self.assertNotEqual(nodes["a"]["signer"], nodes["b"]["signer"])
        for node in nodes.values():
            self.assertTrue(node["signer"].startswith("SHA256:"))
            self.assertEqual(node["observed_at"], NOW)
            self.assertEqual(node["age_seconds"], 15)
        self.assertIn("service", self.verify(human=True).lower())
        self.assertNotIn("file_sha256", str(result))

    def test_authenticated_mismatch_is_distinct_from_no_verdict(self):
        self.call(
            "switch",
            "--root",
            self.roots["b"],
            "--from",
            self.pin,
            "--to",
            "none",
            "--allow-remove",
            "--apply",
        )
        self.sign("b", self.capture("b").encode())
        r = self.verify(code=1)
        self.assertFalse(r["reports_agree"] or r["matches_expected"])
        self.assertEqual(r["nodes"]["b"]["missing_files"], ["bin/s3duet"])
        self.assertTrue(r["nodes"]["a"]["matches_expected"])
        self.verify("--to", "none", code=2)

    def test_one_request_per_pair_bounded_by_verification_time(self):
        self.verify(at=NOW)
        self.verify(at=NOW + 120)
        self.verify(at=NOW + 121, code=2)
        self.verify(at=NOW - 1, code=2)
        for option, value in [
            ("--challenge", "1" * 64),
            ("--pair", "shop"),
            ("--max-age-seconds", "0"),
            ("--max-age-seconds", "-1"),
            ("--expect-sha256", "1" * 64),
        ]:
            i = self.flags.index(option) + 1
            first = self.flags[i]
            self.flags[i] = value
            self.verify(code=2)
            self.flags[i] = first

    def test_no_fallback_to_unsigned_comparison(self):
        a = self.paths["a"]
        self.call(
            "compare",
            self.archive,
            "--a",
            a,
            "--b",
            self.paths["b"],
            "--expect-sha256",
            self.pin,
            "--tool",
            "s3duet",
            "--json",
            code=2,
        )
        self.sign("a", self.call("status", "--root", self.roots["a"], "--json").encode())
        self.verify(code=2)
        self.sign("a", self.capture().encode())
        Path(str(a) + ".sig").unlink()
        self.verify(code=2)

    def test_work_request_node_pair_and_timestamp_must_each_be_bound(self):
        original = json.loads(self.capture())
        for field, value in [
            ("node", "b"),
            ("pair", "archive"),
            ("challenge", "e" * 64),
            ("schema", True),
            ("observed_at", NOW + 16),
            ("observed_at", True),
            ("observed_at", NOW - 106),
            ("kind", "duet-lab-standby"),
            ("status", {"schema": 1}),
            ("extra", "DO_NOT_PRINT"),
        ]:
            self.sign("a", json.dumps({**original, field: value}).encode())
            self.verify(code=2)
        self.sign("a", b'{"pair":"orders",' + self.capture().encode()[1:])
        self.verify(code=2)

    def test_pinned_keys_cannot_be_substituted_or_shared(self):
        self.sign("b", self.paths["b"].read_bytes(), key="a")
        self.verify(code=2)
        self.public("b").write_bytes(self.public("a").read_bytes().replace(b"test key", b"other"))
        self.verify(code=2)

    def test_explicit_revocation_does_not_depend_on_comment(self):
        revoked = self.home / "revoked"
        revoked.write_bytes(self.public("a").read_bytes().replace(b"test key", b"revoked"))
        self.verify("--revoked-keys", revoked, code=2)
        self.verify("--revoked-keys", self.home / "missing", code=2)

    def test_modified_bytes_wrong_namespace_or_wrong_signer(self):
        a = self.paths["a"]
        raw = a.read_bytes()
        a.write_bytes(raw + b" ")
        self.verify(code=2)
        self.sign("a", raw, namespace="duet-checkpoint@fjvbn2003.github.io")
        self.verify(code=2)
        self.sign("a", raw, key="b")
        self.verify(code=2)
        self.sign("b", raw, key="b")
        self.sign("a", raw)
        self.verify(code=2)

    def test_each_path_is_bounded_regular_and_checked_after_use(self):
        for path in (self.paths["a"], self.public("b"), Path(str(self.paths["a"]) + ".sig")):
            raw = path.read_bytes()
            copy = self.home / "other"
            copy.write_bytes(raw)
            path.unlink()
            path.symlink_to(copy)
            self.verify(code=2)
            path.unlink()
            os.mkfifo(path)
            self.verify(code=2)
            path.unlink()
            path.write_bytes(b"D" * 65537)
            self.verify(code=2)
            path.write_bytes(raw)

    def test_a_key_file_is_not_a_list_of_alternative_signers(self):
        raw = self.public("a").read_bytes()
        for invalid in [
            raw + self.public("b").read_bytes(),
            b"not a key\n",
            raw + b"extra",
            b"prefix " + raw,
            b"\0" + raw,
            b"-----BEGIN " + b"OPENSSH PRIVATE KEY-----",
        ]:
            self.public("a").write_bytes(invalid)
            self.verify(code=2)

    def test_failure_of_openssh_returns_no_verdict(self):
        with patch.dict(os.environ, {"PATH": ""}):
            self.verify(code=2)
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("ssh-keygen", 15)):
            self.verify(code=2)

    def test_repeated_expectations_are_never_overridden(self):
        for option in (
            "--a",
            "--b",
            "--a-key",
            "--b-key",
            "--pair",
            "--challenge",
            "--max-age-seconds",
        ):
            self.verify(option, self.flags[self.flags.index(option) + 1], code=2)

    def test_expiration_while_verifying_b_blocks_the_whole_result(self):
        # The two signatures take us past the last valid second.
        now = [NOW + 120]
        run = subprocess.run

        def wait(args, *more, **kwargs):
            if "-I" in args and args[args.index("-I") + 1] == "b":
                now[0] += 1
            return run(args, *more, **kwargs)

        with patch("time.time", side_effect=lambda: now[0]), patch("subprocess.run", side_effect=wait):
            self.call("compare-signed", *self.flags, "--json", code=2)
        self.assertEqual(now[0], NOW + 121)

    def test_replacement_of_a_during_b_invalidates_verified_bytes(self):
        run = subprocess.run
        for target in [self.paths["a"], Path(str(self.paths["a"]) + ".sig"), self.public("a")]:
            other = self.home / "replacement"
            other.write_bytes(target.read_bytes())

            def replace(args, *more, other=other, target=target, **kwargs):
                if "-I" in args and args[args.index("-I") + 1] == "b":
                    other.replace(target)
                return run(args, *more, **kwargs)

            with self.subTest(target=target.name), patch("subprocess.run", side_effect=replace):
                self.verify(code=2)
                self.assertFalse(other.exists())

    def test_valid_signatures_do_not_override_a_file_difference(self):
        forged = json.loads(self.capture())
        forged["status"]["file_sha256"]["bin/s3duet"] = "7" * 64
        self.sign("a", json.dumps(forged).encode())
        result = self.verify(code=1)
        self.assertEqual(result["nodes"]["a"]["active"], self.pin)
        self.assertEqual(result["nodes"]["a"]["changed_files"], ["bin/s3duet"])
        self.assertFalse(result["matches_expected"])

    def test_unrelated_revocation_and_a_krl_are_respected(self):
        other = self.home / "unrelated"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "other", "-f", other], check=True
        )
        self.verify("--revoked-keys", other.with_suffix(".pub"))
        krl = self.home / "revoked.krl"
        subprocess.run(["ssh-keygen", "-q", "-k", "-f", krl, self.public("b")], check=True)
        self.verify("--revoked-keys", krl, code=2)
        self.verify("--revoked-keys", krl, "--revoked-keys", other.with_suffix(".pub"), code=2)

    def test_plain_ecdsa_and_rsa_keys_can_be_pinned(self):
        for algorithm, bits in (("ecdsa", "256"), ("rsa", "3072")):
            with self.subTest(algorithm=algorithm):
                key = self.home / (algorithm + " test")
                subprocess.run(
                    ["ssh-keygen", "-q", "-t", algorithm, "-b", bits, "-N", "", "-C", "test", "-f", key],
                    check=True,
                )
                self.keys["b"] = key
                self.flags[-1] = self.public("b")
                self.sign("b", self.capture("b").encode())
                self.verify()
