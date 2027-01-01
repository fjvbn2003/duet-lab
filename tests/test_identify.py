"""Identify a read-only copy without importing or invoking any client."""

import hashlib
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from duet_lab import __main__ as cli
from duet_lab import bundle, catalog, clients, identify


class Identify(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="두 사본 # ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "local copy"
        self.root.mkdir()

    def invoke(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with (
            patch("sys.argv", ["duet-lab", "identify", *map(str, args)]),
            patch("subprocess.Popen", side_effect=AssertionError("executed a program")),
            patch("socket.socket", side_effect=AssertionError("opened a socket")),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            try:
                result = cli.entrypoint()
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, code, err.getvalue())
        self.assertNotIn(str(self.root), out.getvalue() + err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        if code == 2:
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue())
        else:
            self.assertEqual(err.getvalue(), "")
        return out.getvalue()

    def write(self, path, data):
        file = self.root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(data)
        return file

    @staticmethod
    def payload(label, tool):
        if label == "rc1" and tool not in {"clickduet", "etcdduet", "valkeyduet"}:
            label = "rc2"
        if tool == "s3duet" and label == "2027-01-01":
            label = "lab"
        answer = {"bin/" + tool: f"fixture {tool} {label}\n".encode()}
        if tool == "pgduet":
            answer["sql/pgduet.sql"] = b"select 1;"
            if label != "rc2":
                answer["lib/serve.py"] = b"raise AssertionError()"
        return answer

    def populate(self, label, tool="all", checkouts=False):
        for name in catalog.FIELDS if tool == "all" else [tool]:
            for path, data in self.payload(label, name).items():
                self.write(name + "/" + path if checkouts else path, data)

    def fixtures(self):
        sets = {}
        for i, label in enumerate(("rc1", "rc2", "lab", "2027-01-01")):
            sets[label] = {}
            for name in catalog.FIELDS:
                files = {
                    path: hashlib.sha256(data).hexdigest()
                    for path, data in self.payload(label, name).items()
                }
                sets[label][name] = dict(commit=str(i) * 40, files=files)
        replace = patch.object(identify, "references", return_value=sets)
        replace.start()
        self.addCleanup(replace.stop)

    def test_snapshot_does_not_change_the_approved_client_selection(self):
        before = clients.selection()[0]
        refs = identify.references()
        self.assertEqual(tuple(refs), identify.LABELS)
        self.assertEqual(refs["lab"], before)
        self.assertEqual(refs["rc2"], clients.rc2_selection())
        self.assertEqual(refs["rc1"], bundle.recorded_inventory(None))
        self.assertEqual(
            {n for n in before if refs["rc1"][n]["files"] != refs["rc2"][n]["files"]},
            {"clickduet", "etcdduet", "valkeyduet"},
        )
        self.assertEqual(len(refs["2027-01-01"]), 12)
        self.assertEqual(clients.selection()[0], before)

    def test_reference_damage_stops_before_opening_user_input(self):
        source = identify.ROOT / "examples/client-checks"
        dest = self.root / "examples/client-checks"
        shutil.copytree(source, dest)
        folder = dest / "2027-01-01"
        with patch.object(identify, "ROOT", self.root), patch.object(
            identify, "scan", side_effect=AssertionError("input opened before checking references")
        ):
            for file in [folder / "index.json", folder / "gitduet/tests/ubuntu/sha256.json"]:
                original = file.read_bytes()
                file.write_bytes(original + b" ")
                self.invoke("gitduet", self.root, "--json", code=2)
                file.unlink()
                file.symlink_to(source / file.relative_to(dest))
                self.invoke("gitduet", self.root, "--json", code=2)
                file.unlink()
                file.write_bytes(original)

    def test_older_tools_can_match_both_pre_releases(self):
        self.fixtures()
        self.populate("rc1")
        for tool in ("pgduet", "s3duet"):
            row = json.loads(self.invoke(tool, self.root, "--expect", "rc1", "--json"))
            self.assertEqual(row["matches"], ["rc1", "rc2"])
        self.assertIn("x-amz-missing-meta", self.invoke("s3duet", self.root))
        doc = json.loads(self.invoke("all", self.root, "--expect", "rc2", "--json", code=1))
        self.assertEqual(doc["matches"], ["rc1"])
        self.assertEqual(doc["warnings"], ["s3_metadata"])
        self.assertIn("bin/valkeyduet", self.invoke("all", self.root, "--expect", "rc2", code=1))

    def test_same_bytes_keep_both_sources(self):
        self.fixtures()
        self.populate("lab", "s3duet")
        row = json.loads(self.invoke("s3duet", self.root, "--json"))
        self.assertEqual(row["schema"], 1)
        self.assertEqual(row["scope"], "client_files")
        self.assertEqual(row["matches"], ["lab", "2027-01-01"])
        self.assertIsNone(row["expected"])
        self.assertIsNone(row["matches_expected"])
        self.assertEqual(
            row["tools"]["s3duet"]["matches"], {"lab": "2" * 40, "2027-01-01": "3" * 40}
        )

    def test_all_requires_a_shared_reference(self):
        self.fixtures()
        self.populate("lab")
        self.populate("2027-01-01", "gitduet")
        doc = json.loads(self.invoke("all", self.root, "--json", code=1))
        self.assertEqual(doc["matches"], [])
        self.assertEqual(len(doc["tools"]), 12)
        self.assertTrue(all(item["matches"] for item in doc["tools"].values()))
        self.assertIn("공통", self.invoke("all", self.root, "--lang", "ko", code=1))

    def test_checkouts_and_wrong_target(self):
        self.fixtures()
        self.populate("2027-01-01", checkouts=True)
        args = ("all", self.root, "--checkouts", "--json")
        doc = json.loads(self.invoke(*args, "--expect", "lab", code=1))
        self.assertEqual(doc["matches"], ["2027-01-01"])
        self.assertIs(doc["matches_expected"], False)
        self.assertEqual(doc["tools"]["pgduet"]["differences"]["lab"], ["bin/pgduet"])
        self.assertTrue(json.loads(self.invoke(*args, "--expect", "2027-01-01"))["matches_expected"])

    def test_pgduet_requires_its_companions_and_rejects_an_extra_probe_on_rc2(self):
        self.fixtures()
        self.populate("lab", "pgduet")
        args = ("pgduet", self.root, "--expect", "lab")
        self.assertIn("lab", self.invoke(*args))
        self.write("sql/pgduet.sql", b"select 2;")
        doc = json.loads(self.invoke(*args, "--json", code=1))
        self.assertEqual(doc["tools"]["pgduet"]["differences"]["lab"], ["sql/pgduet.sql"])
        self.assertIn("sql/pgduet.sql", self.invoke(*args, code=1))
        self.populate("rc2", "pgduet")
        self.assertIn("lib/serve.py", self.invoke("pgduet", self.root, "--expect", "rc2", code=1))
        (self.root / "lib/serve.py").unlink()
        self.invoke("pgduet", self.root, "--expect", "rc2")

    def test_rc2_s3_warning_survives_a_match(self):
        self.fixtures()
        self.populate("rc2")
        for tool in ("all", "s3duet"):
            for lang in ("ko", "en"):
                self.assertIn("x-amz-missing-meta", self.invoke(tool, self.root, "--lang", lang))
            self.assertIn("s3_metadata", json.loads(self.invoke(tool, self.root, "--json"))["warnings"])

    def test_missing_client_is_a_difference_and_unrelated_files_are_ignored(self):
        self.fixtures()
        args = ("gitduet", self.root, "--json")
        doc = json.loads(self.invoke(*args, code=1))
        self.assertEqual(doc["tools"]["gitduet"]["files"], {"bin/gitduet": None})
        self.populate("lab", "gitduet")
        os.mkfifo(self.root / "unrelated")
        self.invoke(*args)

    def test_unsafe_path_or_bad_reference_never_leaves_a_partial_report(self):
        self.fixtures()
        self.populate("lab")
        path = self.root / "bin/weedduet"
        args = ("all", self.root, "--json")
        path.unlink()
        os.mkfifo(path)
        self.invoke(*args, code=2)
        path.unlink()
        path.symlink_to("gitduet")
        self.invoke(*args, code=2)
        path.unlink()
        path.mkdir()
        self.invoke(*args, code=2)
        path.rmdir()
        path.write_bytes(b"x" * (1024 * 1024 + 1))
        self.invoke(*args, code=2)
        self.populate("lab", "weedduet")
        with patch.object(identify, "references", side_effect=ValueError("bad table")):
            self.invoke(*args, code=2)

    def test_symlink_directories_inside_a_checkout_and_at_the_root(self):
        self.fixtures()
        self.populate("lab", "pgduet", checkouts=True)
        link = self.root.parent / "linked"
        link.symlink_to(self.root)
        self.invoke("pgduet", link, "--checkouts", code=2)
        sql = self.root / "pgduet/sql"
        sql.rename(sql.with_name("real"))
        sql.symlink_to("real")
        self.invoke("pgduet", self.root, "--checkouts", code=2)

    def test_changed_between_passes_even_if_the_replacement_has_the_same_bytes(self):
        self.fixtures()
        self.populate("lab")
        original = identify.scan
        path = self.root / "bin/clickduet"

        def replace_after_first_scan(*args):
            result = original(*args)
            other = path.with_name("replacement")
            other.write_bytes(path.read_bytes())
            other.replace(path)
            return result

        with patch.object(identify, "scan", side_effect=replace_after_first_scan):
            self.invoke("all", self.root, "--json", code=2)

    def test_changed_after_stat(self):
        self.fixtures()
        self.populate("lab", "pgduet")
        path = self.root / "bin/pgduet"
        other = self.write("replacement", path.read_bytes())
        normal = os.open

        def replace_then_open(file, *args, **kwargs):
            if file == "pgduet" and other.exists():
                other.replace(path)
            return normal(file, *args, **kwargs)

        with patch.object(os, "open", side_effect=replace_then_open):
            self.invoke("pgduet", self.root, "--json", code=2)
        self.assertFalse(other.exists())

    def test_cannot_follow_a_dangling_link_even_for_an_optional_file(self):
        self.fixtures()
        self.populate("rc1", "pgduet")
        (self.root / "lib").mkdir()
        (self.root / "lib/serve.py").symlink_to("missing")
        self.invoke("pgduet", self.root, "--json", code=2)

    def test_targeted_diagnostics_separate_absence_from_files_left_behind(self):
        self.fixtures()
        self.populate("lab", "pgduet")
        probe = self.root / "lib/serve.py"
        probe.unlink()
        args = ("pgduet", self.root, "--expect")
        self.assertIn("lib/serve.py (missing)", self.invoke(*args, "lab", code=1))
        text = self.invoke(*args, "lab", "--lang", "ko", code=1)
        self.assertIn("lib/serve.py (누락)", text)
        self.assertNotIn("rc2", text)
        self.populate("lab", "pgduet")
        self.populate("rc2", "pgduet")
        self.assertIn("lib/serve.py (unexpected)", self.invoke(*args, "rc2", code=1))
        self.assertIn("lib/serve.py (추가)", self.invoke(*args, "rc2", "--lang", "ko", code=1))

    def test_incomplete_observations_cannot_match(self):
        refs = identify.references()
        with self.assertRaises(identify.LabError):
            identify.match({}, refs, None)
        for name in catalog.FIELDS:
            files = dict(refs["lab"][name]["files"])
            for omitted in files:
                with self.subTest(name=name, omitted=omitted), self.assertRaises(identify.LabError):
                    identify.match({name: {p: v for p, v in files.items() if p != omitted}}, refs, None)

    def test_duplicate_target_and_abbreviations_are_usage_errors(self):
        for flags in (["--expect", "rc2", "--expect", "lab"], ["--exp", "lab"], ["--expect", "main"]):
            self.invoke("pgduet", self.root, *flags, "--json", code=2)
