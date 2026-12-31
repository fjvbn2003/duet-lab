"""Compare two independently collected status reports with one approved client archive."""

import copy
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from duet_lab import __main__ as cli
from duet_lab import bundle, clients


class CompareDeployments(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory(prefix="offline review ")
        self.addCleanup(area.cleanup)
        self.home = Path(area.name)
        self.a = self.home / "a.json"
        self.b = self.home / "b.json"
        self.tar = self.home / "current.tar"
        self.previous = self.home / "rc2.tar"
        self.marker = self.home / "executed"
        current, self.new = self.make(self.tar, True)
        previous, self.old = self.make(self.previous, False)
        for target in [
            patch.object(clients, "selection", return_value=(current, {})),
            patch.object(clients, "rc2_selection", return_value=previous),
            patch.object(bundle, "fetch", side_effect=AssertionError("network access")),
        ]:
            target.start()
            self.addCleanup(target.stop)
        self.addCleanup(lambda: self.assertFalse(self.marker.exists()))
        self.save(self.new, self.new)

    def make(self, path, current):
        data = {
            "bin/pgduet": ("#!/bin/sh\ntouch '" + str(self.marker) + "'\n").encode(),
            "sql/pgduet.sql": b"select 1" if current else b"select 0",
        }
        if current:
            data["lib/serve.py"] = b"raise AssertionError\n"
        hashes = {key: bundle.sha(value) for key, value in data.items()}
        tools = {"pgduet": {"commit": ("b" if current else "a") * 40, "files": hashes}}
        _, meta = bundle.layout(tools)
        raw = bundle.encode({**data, **meta})
        path.write_bytes(raw)
        return tools, {"schema": 1, "active": bundle.sha(raw), "tools": ["pgduet"], "file_sha256": hashes}

    def save(self, a, b):
        for path, value in [(self.a, a), (self.b, b)]:
            path.write_text(json.dumps(value))

    def invoke(self, *flags, code=0, archive=None, pin=None, output=True):
        argv = [
            "duet-lab",
            "deploy",
            "compare",
            str(archive or self.tar),
            "--a",
            str(self.a),
            "--b",
            str(self.b),
            "--expect-sha256",
            pin or self.new["active"],
            "--tool",
            "pgduet",
            *map(str, flags),
        ]
        if output:
            argv.append("--json")
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.argv", argv), redirect_stdout(out), redirect_stderr(err):
            try:
                actual = cli.entrypoint()
            except SystemExit as exc:
                actual = exc.code
        self.assertEqual(actual, code, err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        self.assertNotIn("PRIVATE", out.getvalue() + err.getvalue())
        if code == 2:
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue().strip())
            return err.getvalue()
        self.assertEqual(err.getvalue(), "")
        return json.loads(out.getvalue()) if output else out.getvalue()

    def test_identical_independent_reports_match(self):
        before = {p: p.read_bytes() for p in self.home.iterdir()}
        result = self.invoke()
        self.assertTrue(result["reports_agree"])
        self.assertTrue(result["matches_expected"])
        self.assertEqual(result["expected"], self.new["active"])
        self.assertEqual(result["scope"], "client-status-reports")
        self.assertEqual(result["schema"], 1)
        self.assertEqual(set(result["nodes"]), {"a", "b"})
        self.assertTrue(result["nodes"]["a"]["matches_expected"])
        self.assertNotIn("file_sha256", str(result))
        self.assertIn("Both reports match", self.invoke(output=False))
        self.assertEqual(before, {p: p.read_bytes() for p in self.home.iterdir()})

    def test_identical_old_installations_disagree_with_the_approved_archive(self):
        self.save(self.old, self.old)
        answer = self.invoke(code=1)
        self.assertTrue(answer["reports_agree"])
        self.assertFalse(answer["matches_expected"])
        for n in ["a", "b"]:
            row = answer["nodes"][n]
            self.assertEqual(row["active"], self.old["active"])
            self.assertEqual(row["missing_files"], ["lib/serve.py"])
            self.assertEqual(row["changed_files"], ["sql/pgduet.sql"])
            self.assertEqual(row["extra_files"], [])
        text = self.invoke(code=1, output=False)
        self.assertIn("Reports agree", text)
        self.assertIn("lib/serve.py", text)
        self.assertNotIn("Both reports match", text)

    def test_mixed_pair_is_reported_in_both_directions(self):
        self.save(self.old, self.new)
        result = self.invoke(code=1)
        self.assertFalse(result["reports_agree"])
        self.assertFalse(result["nodes"]["a"]["matches_expected"])
        self.assertTrue(result["nodes"]["b"]["matches_expected"])
        back = self.invoke("--rc2", code=1, archive=self.previous, pin=self.old["active"])
        self.assertTrue(back["nodes"]["a"]["matches_expected"])
        self.assertEqual(back["nodes"]["b"]["extra_files"], ["lib/serve.py"])
        self.assertFalse(back["matches_expected"])
        self.save(self.old, self.old)
        self.assertTrue(
            self.invoke("--rc2", archive=self.previous, pin=self.old["active"])["matches_expected"]
        )

    def test_a_matching_tar_pin_alone_is_insufficient(self):
        for changed in ["bin/pgduet", "lib/serve.py", "sql/pgduet.sql"]:
            b = copy.deepcopy(self.new)
            b["file_sha256"][changed] = "e" * 64
            self.save(b, b)
            result = self.invoke(code=1)
            self.assertTrue(result["reports_agree"])
            self.assertEqual(result["nodes"]["a"]["changed_files"], [changed])

    def test_identical_files_with_a_different_archive_are_still_a_mismatch(self):
        self.save(self.new, {**self.new, "active": "c" * 64})
        item = self.invoke(code=1)["nodes"]["b"]
        self.assertFalse(item["matches_expected"])
        self.assertEqual(item["changed_files"] + item["missing_files"] + item["extra_files"], [])
        self.assertIn("Archive differs", self.invoke(code=1, output=False))

    def test_no_active_version_and_other_tool_sets(self):
        a = {"schema": 1, "active": "none", "tools": [], "file_sha256": {}}
        b = {"schema": 1, "active": "d" * 64, "tools": ["s3duet"], "file_sha256": {"bin/s3duet": "1" * 64}}
        self.save(a, b)
        result = self.invoke(code=1)
        self.assertEqual(result["nodes"]["a"]["missing_files"], sorted(self.new["file_sha256"]))
        self.assertEqual(result["nodes"]["b"]["extra_files"], ["bin/s3duet"])
        self.save(a, a)
        self.assertTrue(self.invoke(code=1)["reports_agree"])

    def test_no_implicit_downgrade_or_unverified_tar(self):
        self.invoke(code=2, archive=self.previous, pin=self.old["active"])
        self.invoke("--rc2", code=2)
        self.invoke(code=2, pin="d" * 64)
        self.invoke(code=2, pin=self.new["active"].upper())
        self.invoke(code=2, pin="none")
        self.invoke("--tool", "pgduet", code=2)
        self.invoke("--apply", code=2)
        for raw in [b"", self.tar.read_bytes() + b"unexpected", self.tar.read_bytes()[:-1]]:
            self.tar.write_bytes(raw)
            self.invoke(code=2, pin=bundle.sha(raw))

    def test_wrong_archive_with_a_matching_pin_still_fails_inventory_verification(self):
        # A pin checks the bytes as a whole. Verify the individual files and metadata too.
        raw = self.tar.read_bytes()
        for before, after in [(b"select 1", b"select 9"), (b"b" * 40, b"d" * 40)]:
            self.assertEqual(raw.count(before), 1)
            modified = raw.replace(before, after)
            self.tar.write_bytes(modified)
            self.invoke(code=2, pin=bundle.sha(modified))

    def test_report_size_counts_bytes_and_accepts_the_exact_limit(self):
        raw = json.dumps(self.new).encode()
        self.b.write_bytes(raw.ljust(16 * 1024))
        self.assertTrue(self.invoke()["matches_expected"])
        self.b.write_bytes(raw.ljust(16 * 1024 + 1))
        self.assertIn("B", self.invoke(code=2))

    def test_argument_aliases_do_not_replace_an_approval_or_a_node(self):
        for name, value in (("--a", self.a), ("--b", self.b), ("--expect-sha256", self.new["active"])):
            self.invoke(name, value, code=2)

    def test_invalid_documents_and_non_status_fields_are_rejected_before_output(self):
        for row in [
            None,
            [],
            ["schema"],
            {},
            *[{**self.new, "schema": v} for v in [True, "1", 1.0, 2, [], None]],
            *[{**self.new, "active": v} for v in ["none", 0, [], {}, None, "f" * 63, "d" * 64 + "\n"]],
            *[
                {**self.new, "tools": v}
                for v in [None, [], {}, [None], [[]], [{}], ["pgduet", "pgduet"], ["s3duet"], ["PRIVATE"]]
            ],
            *[
                {**self.new, "file_sha256": v}
                for v in [
                    None,
                    {},
                    [],
                    "text",
                    {"bin/pgduet": "a" * 64},
                    {**self.new["file_sha256"], "../PRIVATE": "a" * 64},
                    *[
                        {**self.new["file_sha256"], "bin/pgduet": h}
                        for h in [None, 10, False, [], "PRIVATE", "x" * 64]
                    ],
                ]
            ],
            {**self.new, "staged": self.new["active"]},
            {**self.new, "target": self.new["active"]},
            {"schema": 1, "active": "c" * 64, "tools": [], "file_sha256": {}},
        ]:
            with self.subTest(report=row):
                self.save(self.new, row)
                self.assertIn("B", self.invoke(code=2))
        raw = json.dumps(self.new).encode()
        for data in [
            b"",
            b"\xff",
            b'{"PRIVATE":NaN}',
            b"[" * 1200 + b"]" * 1200,
            raw + raw,
            raw + b" " * 16384,
            b'{"active":"none",' + raw[1:],
            raw.replace(b'"bin/pgduet":', b'"bin/pgduet":"PRIVATE","bin/pgduet":'),
        ]:
            self.a.write_bytes(data)
            self.b.write_bytes(raw)
            self.assertIn("A", self.invoke(code=2))

    def test_aliases_and_blocking_or_linked_inputs(self):
        self.b.unlink()
        self.invoke(code=2)
        self.b.symlink_to(self.a)
        self.invoke(code=2)
        self.b.unlink()
        os.link(self.a, self.b)
        self.invoke(code=2)
        self.b.unlink()
        os.mkfifo(self.b)
        self.invoke(code=2)
        self.b.unlink()
        self.b.mkdir()
        self.invoke(code=2)

    def test_replacement_after_read_invalidates_the_whole_report(self):
        original = os.fdopen

        def swap(fd, *args, **kwargs):
            if os.path.samestat(self.b.stat(), os.fstat(fd)):
                tmp = self.home / "other"
                tmp.write_bytes(self.a.read_bytes())
                tmp.replace(self.a)
            return original(fd, *args, **kwargs)

        with patch.object(os, "fdopen", side_effect=swap):
            self.invoke(code=2)


class RecordedReports(unittest.TestCase):
    def test_example_status_files_cover_both_identical_points_in_the_rollout(self):
        from duet_lab import deploy_compare

        examples = Path(__file__).resolve().parents[1] / "examples"
        record = json.loads((examples / "upgrade-rc2.json").read_bytes())
        previous, current = clients.rc2_selection(), clients.selection()[0]
        for side, label, locks, other in [
            ("a", "RC2", previous, "candidate"),
            ("b", "candidate", current, "RC2"),
        ]:
            with (examples / "deploy-compare" / (side + ".json")).open("rb") as stream:
                status = deploy_compare.read_status(stream)
            expected = {path: value for lock in locks.values() for path, value in lock["files"].items()}
            self.assertEqual(status["file_sha256"], expected)
            self.assertEqual(status["tools"], sorted(locks))
            self.assertEqual(status["active"], record["archive_sha256"][label])
            self.assertNotEqual(status["active"], record["archive_sha256"][other])
        positions = [
            i + 1 for i, step in enumerate(record["selections"]) if step["selected"] == ["RC2", "candidate"]
        ]
        self.assertEqual(positions, [2, 4])
