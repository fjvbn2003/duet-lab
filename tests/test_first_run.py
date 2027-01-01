"""A new user can test recovery without a live server, a package manager or credentials."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from duet_lab import __main__ as cli
from duet_lab import bundle


class FirstRun(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Duet 첫 실습 ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.archive = self.home / "duet-tools.tar"
        self.canary = self.home / "unauthorized"
        self.fixture = (
            "from pathlib import Path\nPath(" + repr(str(self.canary)) + ").touch()\n"
        ).encode()
        self.pins = {
            "sqliteduet": dict(commit="1" * 40, files={"bin/sqliteduet": bundle.sha(self.fixture)})
        }
        _, files = bundle.layout(self.pins)
        self.good = bundle.encode({**files, "bin/sqliteduet": self.fixture})
        self.archive.write_bytes(self.good)
        self.addCleanup(lambda: self.assertFalse(self.canary.exists()))

    def run_cli(self, *args, code=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            mock.patch("sys.argv", ["duet-lab", *map(str, args)]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            try:
                result = cli.entrypoint()
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, code, stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())
        return stdout.getvalue(), stderr.getvalue()

    def test_missing_input_does_not_use_the_network(self):
        path = self.home / "missing.tar"
        with mock.patch.object(bundle, "fetch", side_effect=AssertionError("unexpected download")):
            out, err = self.run_cli("doctor", "--archive", path, "--json", code=1)
            self.assertFalse(json.loads(out)["ready"])
            self.assertIn("duet-tools.tar", out)
            self.assertEqual(err, "")
            _, err = self.run_cli("demo", "--archive", path, code=1)
            self.assertIn("--fetch", err)

    def test_missing_default_archive_keeps_the_selected_exercise_in_the_hint(self):
        from duet_lab import first_run

        with (
            mock.patch.object(first_run, "DEFAULT", self.home / "absent.tar"),
            mock.patch.object(bundle, "fetch", side_effect=AssertionError("unexpected download")),
            mock.patch("subprocess.run", side_effect=AssertionError("unexpected client")),
        ):
            for same in (False, True):
                for lang in ("en", "ko"):
                    for machine in (False, True):
                        flags = ["--same-data"] if same else []
                        output = ["--json"] if machine else []
                        with self.subTest(same=same, lang=lang, machine=machine):
                            out, err = self.run_cli(
                                "demo", *flags, "--lang", lang, *output, code=1
                            )
                            self.assertEqual(out, "")
                            self.assertIn("duet-tools.tar", err)
                            self.assertIn("인터넷" if lang == "ko" else "network", err)
                            self.assertIn("Duet/duet-lab", err)
                            expected = [
                                "python3", "-B", "duet-lab", "demo", *flags, "--fetch",
                                *(["--lang", "ko"] if lang == "ko" else []), *output,
                            ]
                            self.assertEqual(err.splitlines()[-1].split(), expected)
                            self.assertNotIn(str(self.home), err)

    def test_missing_explicit_archive_keeps_the_offline_choice(self):
        with mock.patch.object(bundle, "fetch", side_effect=AssertionError("unexpected download")):
            for lang in ("en", "ko"):
                path = self.home / "misplaced copy.tar"
                out, err = self.run_cli(
                    "demo", "--same-data", "--lang", lang, "--archive", path, "--json", code=1
                )
                self.assertEqual(out, "")
                self.assertIn("--archive", err)
                self.assertIn("경로" if lang == "ko" else "path", err)
                self.assertNotIn(str(path), err)
                self.assertNotIn("python3 ", err)

    def test_damaged_archive_never_suggests_switching_sources(self):
        from duet_lab import first_run

        with (
            mock.patch.object(first_run, "DEFAULT", self.archive),
            mock.patch.object(bundle, "fetch", side_effect=AssertionError("unexpected download")),
            mock.patch("subprocess.run", side_effect=AssertionError("unexpected client")),
        ):
            for data in (b"", b"bad archive", self.good):
                self.archive.write_bytes(data)
                for flags in ([], ["--archive", self.archive]):
                    out, err = self.run_cli("demo", "--same-data", *flags, "--json", code=1)
                    self.assertEqual(out, "")
                    self.assertNotIn("--fetch", err)
                    self.assertNotIn("python3 ", err)

    def test_missing_checkout_file_is_not_a_missing_archive(self):
        from duet_lab import first_run

        with (
            mock.patch.object(first_run, "DEFAULT", self.archive),
            mock.patch.object(bundle, "layout", side_effect=FileNotFoundError("LICENSE")),
        ):
            out, err = self.run_cli("demo", "--same-data", "--json", code=1)
        self.assertEqual(out, "")
        self.assertNotIn("--fetch", err)

    def test_a_different_bundle_never_runs_even_when_it_is_internally_consistent(self):
        with mock.patch("subprocess.run", side_effect=AssertionError("unverified client")):
            self.run_cli("demo", "--archive", self.archive, code=1)
            self.run_cli("doctor", "--archive", self.archive, "--json", code=1)
            with mock.patch.object(bundle, "fetch", return_value=self.fixture):
                self.run_cli("demo", "--fetch", code=1)

    def test_doctor_checks_the_exact_client_without_running_it(self):
        with (
            mock.patch.object(bundle, "inventory", return_value=self.pins),
            mock.patch("subprocess.run", side_effect=AssertionError("unexpected")),
        ):
            out, err = self.run_cli("doctor", "--archive", self.archive, "--json")
            value = json.loads(out)
            self.assertTrue(value["ready"])
            self.assertEqual(value["tool"], "sqliteduet")
            self.assertEqual(value["sha256"], bundle.sha(self.good))
            self.assertEqual(err, "")
            self.archive.write_bytes(self.good[:-1])
            self.run_cli("doctor", "--archive", self.archive, "--json", code=1)

    def full_archive(self):
        tools = {
            name: dict(commit="2" * 40, files={f: bundle.sha(b"x") for f in lock["files"]})
            for name, lock in bundle.inventory(None).items()
        }
        _, meta = bundle.layout(tools)
        data = {f: b"x" for lock in tools.values() for f in lock["files"]}
        self.archive.write_bytes(bundle.encode({**meta, **data}))
        patch = mock.patch.object(bundle, "inventory", return_value=tools)
        patch.start()
        self.addCleanup(patch.stop)
        return sorted(tools)

    def test_repeated_inputs_cannot_redirect_a_local_check(self):
        self.full_archive()
        for option, args in [
            ("--archive", ["missing", "--archive", self.archive]),
            ("--tool", ["pgduet", "--tool", "sqliteduet", "--archive", self.archive]),
            ("--evidence", ["a", "--evidence", "b", "--archive", self.archive]),
        ]:
            with self.subTest(option=option):
                out, error = self.run_cli("doctor", option, *args, "--json", code=2)
                self.assertEqual(out, "")
                self.assertIn(option, error)

    def test_all_reads_one_archive_and_agrees_with_individual_checks(self):
        from duet_lab import first_run

        names = self.full_archive()
        with (
            mock.patch.dict(os.environ, {"PATH": ""}, clear=True),
            mock.patch.object(first_run, "receive", wraps=first_run.receive) as read,
            mock.patch("subprocess.run", side_effect=AssertionError("unexpected client")),
            mock.patch.object(bundle, "fetch", side_effect=AssertionError("unexpected download")),
        ):
            args = ("doctor", "--archive", self.archive, "--json")
            out, err = self.run_cli(*args, "--all", code=1)
            read.assert_called_once_with(self.archive)
            self.assertEqual(err, "")
            batch = json.loads(out)
            self.assertEqual(batch["scope"], "local_only")
            self.assertEqual(batch["schema"], 1)
            self.assertEqual(batch["sha256"], bundle.sha(self.archive.read_bytes()))
            self.assertFalse(batch["ready"])
            self.assertEqual(list(batch["tools"]), names)
            for name, row in batch["tools"].items():
                self.assertNotIn("evidence", row)
                single, _ = self.run_cli(*args, "--tool", name, code=int(not row["ready"]))
                expected = dict(schema=1, scope="local_only", sha256=batch["sha256"], tool=name)
                self.assertEqual(json.loads(single), {**expected, **row})

    def test_all_reports_each_unverified_trial_even_with_missing_dependencies(self):
        from duet_lab import clients

        names = self.full_archive()
        failed = {"clickduet", "weedduet"}

        def trial(root, name, manifest, **kwargs):
            self.assertEqual(root, self.home)
            self.assertIn(name, manifest["tools"])
            if name in failed:
                raise OSError("private path should not appear")
            return {"commit": "2" * 40, "guests": 2, "observed_at": "2026-01-01T00:00:00+00:00"}

        args = ("doctor", "--all", "--archive", self.archive, "--evidence", self.home)
        with (
            mock.patch.object(clients, "archived_trial", side_effect=trial) as check,
            mock.patch.dict(os.environ, {"PATH": ""}, clear=True),
        ):
            out, err = self.run_cli(*args, "--json", code=1)
            self.assertFalse(err)
            self.assertNotIn("private path", out)
            self.assertEqual(check.call_count, len(names))
            rows = json.loads(out)["tools"]
            for name in names:
                self.assertEqual(rows[name]["evidence"] is None, name in failed)
                self.assertEqual("evidence" in rows[name]["missing"], name in failed)
            self.assertIn("Podman / Docker", rows["clickduet"]["missing"])
            self.assertTrue(rows["sqliteduet"]["ready"])
            self.assertIn("psql", rows["pgduet"]["missing"])
            for lang, text in (("ko", "시험 기록"), ("en", "Archived trials")):
                shown, _ = self.run_cli(*args, "--lang", lang, code=1)
                self.assertIn(text, shown)
                self.assertIn("10/12", shown)
                self.assertIn("psql", shown)
                self.assertNotIn("private path", shown)
                for name in names:
                    self.assertIn(name, shown)

    def test_unverified_trial_blocks_the_batch_even_when_no_program_is_missing(self):
        from duet_lab import clients

        names = self.full_archive()
        args = ("doctor", "--all", "--archive", self.archive, "--evidence", self.home, "--json")
        with (
            mock.patch("duet_lab.first_run.dependencies", side_effect=lambda name: []),
            mock.patch.object(clients, "archived_trial", return_value={"guests": 2}),
        ):
            out, _ = self.run_cli(*args)
            self.assertTrue(json.loads(out)["ready"])
            # A broken selection applies to the whole evidence directory.
            with mock.patch.object(clients, "selection", side_effect=ValueError("bad trial index")):
                out, _ = self.run_cli(*args, code=1)
            batch = json.loads(out)
            self.assertFalse(batch["ready"])
            self.assertEqual(list(batch["tools"]), names)
            for row in batch["tools"].values():
                self.assertEqual(row["missing"], ["evidence"])
                self.assertIsNone(row["evidence"])

    def test_all_skips_every_trial_if_the_archive_is_incomplete(self):
        from duet_lab import clients

        names = self.full_archive()
        self.archive.write_bytes(self.archive.read_bytes()[:-1])
        with mock.patch.object(clients, "archived_trial", side_effect=AssertionError("untrusted")):
            args = ("doctor", "--all", "--archive", self.archive, "--evidence", self.home)
            raw, _ = self.run_cli(*args, "--json", code=1)
            batch = json.loads(raw)
            self.assertIsNone(batch["sha256"])
            self.assertFalse(batch["ready"])
            self.assertEqual(list(batch["tools"]), names)
            for row in batch["tools"].values():
                self.assertFalse(row["ready"])
                self.assertIn("duet-tools.tar", row["missing"])
                self.assertNotIn("evidence", row["missing"])
                self.assertIsNone(row["evidence"])
            for lang, text in (("ko", "시험 기록 검사 생략"), ("en", "Archived trials skipped")):
                shown, _ = self.run_cli(*args, "--lang", lang, code=1)
                self.assertIn(text, shown)
                self.assertNotIn("0/12", shown.split(text)[-1].splitlines()[0])

    def test_all_passes_only_when_every_tool_passes(self):
        names = self.full_archive()
        args = ("doctor", "--all", "--archive", self.archive)
        with mock.patch("duet_lab.first_run.dependencies", side_effect=lambda name: []):
            raw, _ = self.run_cli(*args, "--json")
            batch = json.loads(raw)
            self.assertTrue(batch["ready"])
            self.assertEqual(list(batch["tools"]), names)
            self.assertTrue(all(row["ready"] for row in batch["tools"].values()))
            for lang in ("ko", "en"):
                shown, _ = self.run_cli(*args, "--lang", lang)
                self.assertIn("12/12", shown)
                self.assertNotIn("Archived trials", shown)
                self.assertNotIn("시험 기록", shown)

    def test_all_and_a_single_profile_are_mutually_exclusive(self):
        for name in ("sqliteduet", "pgduet"):
            self.run_cli("doctor", "--tool", name, "--all", code=2)
            self.run_cli("doctor", "--all", "--tool", name, code=2)
        self.run_cli("doctor", "--al", code=2)

    def test_local_requirements_are_specific_to_each_tool(self):
        names = self.full_archive()
        with mock.patch.dict(os.environ, {"PATH": ""}, clear=True):
            for name in names:
                blocked = name in (
                    "pgduet",
                    "valkeyduet",
                    "etcdduet",
                    "clickduet",
                    "mariaduet",
                    "weedduet",
                    "gitduet",
                )
                out, _ = self.run_cli(
                    "doctor", "--archive", self.archive, "--tool", name, "--json", code=int(blocked)
                )
                report = json.loads(out)
                self.assertEqual(report["tool"], name)
                self.assertEqual(report["ready"], not blocked)
                self.assertEqual(report["scope"], "local_only")
                self.assertEqual(bool(report["missing"]), blocked)

    def archived_trial(self):
        from duet_lab import clients

        item = "sqliteduet"
        receipt = {
            "guests": 2,
            "source_sha256": self.pins[item]["files"]["bin/sqliteduet"],
            "observed_at": "2026-01-01T00:00:00+00:00",
            "single_writer": "a",
            "schema": 2,
            "check": {
                "healthy": True,
                "metrics": {"age_seconds": 1, "snapshot_bytes": 2048},
                "nodes": {"receipt": True, "snapshot": True},
                "reasons": [],
                "schema": 1,
                "tool": item,
            },
            "live_rows_at_stop": 2,
            "restored_prefix": 1,
            **dict.fromkeys(
                (
                    "existing_target_refused",
                    "sidecar_path_refused",
                    "wrong_version_refused",
                    "replayed_challenge_refused",
                    "missing_challenge_refused",
                    "truncated_image_refused",
                    "sha256_and_hmac_verified",
                    "trigger_count_matches",
                    "metadata_checked",
                ),
                True,
            ),
        }
        program = self.home / item / "bin/sqliteduet"
        report = self.home / item / "tests/ubuntu/two-guest.json"
        program.parent.mkdir(parents=True)
        report.parent.mkdir(parents=True)
        program.write_bytes(self.fixture)
        report.write_text(json.dumps(receipt))
        locks, records = clients.selection()
        locks[item] = dict(
            **self.pins[item], reports={"tests/ubuntu/two-guest.json": bundle.sha(report.read_bytes())}
        )
        records[item] = dict(
            commit=self.pins[item]["commit"],
            guests=2,
            observed_at=receipt["observed_at"],
            source_sha256=receipt["source_sha256"],
            facts=dict(live_rows=2, restored_rows=1, snapshot_bytes=2048),
        )
        clients.validate(locks, records)
        for helper in (
            mock.patch.object(bundle, "inventory", return_value=self.pins),
            mock.patch.object(clients, "selection", return_value=(locks, records)),
            mock.patch("subprocess.run", side_effect=AssertionError("no process")),
            mock.patch("duet_lab.catalog.fetch", side_effect=AssertionError("no HTTP")),
        ):
            helper.start()
            self.addCleanup(helper.stop)
        return program, report, locks[item]

    def test_evidence_shows_only_the_matched_record(self):
        program, report, lock = self.archived_trial()
        args = ("doctor", "--archive", self.archive, "--evidence", self.home)
        out, err = self.run_cli(*args, "--json")
        self.assertFalse(err)
        result = json.loads(out)
        self.assertTrue(result["ready"])
        self.assertEqual(result["scope"], "local_only")
        self.assertEqual(result["sha256"], bundle.sha(self.good))
        self.assertEqual(
            result["evidence"], {**lock, "guests": 2, "observed_at": "2026-01-01T00:00:00+00:00"}
        )
        for lang, text in (("ko", "두 노드"), ("en", "two-guest")):
            shown, _ = self.run_cli(*args, "--lang", lang)
            self.assertIn(text, shown)
            self.assertIn(lock["commit"], shown)
            self.assertIn(bundle.sha(program.read_bytes()), shown)
            self.assertIn(bundle.sha(report.read_bytes()), shown)
        normal, _ = self.run_cli("doctor", "--json", "--archive", self.archive)
        self.assertNotIn("evidence", json.loads(normal))

    def test_changed_file_or_other_checkout_blocks_evidence(self):
        program, report, lock = self.archived_trial()
        args = ("doctor", "--archive", self.archive, "--evidence", self.home, "--json")
        for path in (program, report, self.archive):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            out, _ = self.run_cli(*args, code=1)
            value = json.loads(out)
            self.assertIsNone(value["evidence"])
            self.assertFalse(value["ready"])
            path.write_bytes(original)
        lock["commit"] = "7" * 40
        out, _ = self.run_cli(*args, code=1)
        self.assertIsNone(json.loads(out)["evidence"])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX input checks")
    def test_evidence_does_not_follow_links_or_open_special_files(self):
        program, report, _ = self.archived_trial()
        args = ("doctor", "--archive", self.archive, "--evidence", self.home, "--json")
        for child in (program, report, program.parent, report.parent, program.parents[1]):
            target = child.rename(self.home / "held")
            child.symlink_to(target)
            out, _ = self.run_cli(*args, code=1)
            self.assertIsNone(json.loads(out)["evidence"])
            child.unlink()
            target.rename(child)
        report.unlink()
        os.mkfifo(report)
        out, _ = self.run_cli(*args, code=1)
        self.assertIsNone(json.loads(out)["evidence"])

    def test_demo_cli_does_not_accept_a_database_or_ambiguous_source(self):
        self.run_cli("demo", "--archive", self.archive, "--fetch", code=2)
        self.run_cli("demo", str(self.home / "user.db"), code=2)
        self.run_cli("demo", "--fe", code=2)

    def test_two_requests_never_use_a_different_archive_or_a_live_database(self):
        with mock.patch("subprocess.run", side_effect=AssertionError("must not start")):
            self.run_cli("demo", "--same-data", "--archive", self.archive, code=1)
            self.run_cli("demo", "--same-data", "--archive", self.archive, "--fetch", code=2)
            self.run_cli("demo", "--same-data", self.home / "orders.db", code=2)
            self.run_cli("demo", "--same", code=2)
            self.run_cli("doctor", "--same-data", code=2)

    def test_fresh_ids_are_required_before_a_repeated_transfer(self):
        from duet_lab import first_run

        with (
            mock.patch.object(bundle, "inventory", return_value=self.pins),
            mock.patch.object(first_run.secrets, "token_hex", return_value="a" * 64),
            mock.patch("subprocess.run", side_effect=AssertionError("reused request ID")),
        ):
            out, err = self.run_cli("demo", "--same-data", "--archive", self.archive, "--json", code=1)
            self.assertEqual(out, "")
            self.assertIn("request IDs", err)
            self.assertNotIn("a" * 64, err)

    def test_two_requests_fail_closed_on_an_empty_or_broken_sender(self):
        from duet_lab import first_run

        for status, output in ((0, b""), (1, b"private-output"), (0, b"invalid-packet")):
            with (
                self.subTest(status=status, size=len(output)),
                mock.patch.object(bundle, "inventory", return_value=self.pins),
                mock.patch.object(first_run.subprocess, "run") as client,
            ):
                client.return_value = first_run.subprocess.CompletedProcess(
                    [], status, output, b"private-diagnostic"
                )
                out, err = self.run_cli("demo", "--same-data", "--archive", self.archive, "--json", code=1)
                self.assertEqual(out, "")
                self.assertNotIn("private-", err)
                self.assertGreater(client.call_count, 0)
                for call in client.call_args_list:
                    self.assertEqual(call.args[0][:4], [sys.executable, "-I", "-B", "-S"])
                    self.assertNotIn("PATH", call.kwargs["env"])
                    self.assertFalse(Path(call.kwargs["cwd"]).exists())

    def test_a_failed_transfer_is_not_automatically_a_refusal(self):
        from duet_lab import first_run
        from duet_lab.arena import LabError

        # An interrupted child, a storage error, an unexpected success or
        # leftover files must stop the exercise even if an error was printed.
        reason = "receipt identity, size or format is invalid"
        identity = f"sqliteduet: {reason}\n".encode("ascii")
        for code, output, message in (
            (0, b"", identity),
            (-1, b"", identity),
            (1, b"unexpected", identity),
            (1, b"", b"sqliteduet: unable to complete operation"),
            (1, b"", identity + b"other failure"),
        ):
            with self.subTest(code=code, message=message), self.assertRaises(LabError):
                failed = first_run.subprocess.CompletedProcess([], code, output, message)
                first_run.require_refusal(failed, self.home / "copy.db", reason)
        refused = first_run.subprocess.CompletedProcess([], 1, b"", identity)
        for suffix in ("", ".duet.json", "-wal"):
            path = self.home / ("copy.db" + suffix)
            path.write_bytes(b"keep")
            with self.assertRaises(LabError):
                first_run.require_refusal(refused, self.home / "copy.db", reason)
            self.assertEqual(path.read_bytes(), b"keep")
            path.unlink()
        first_run.require_refusal(refused, self.home / "copy.db", reason)

    def test_only_isolated_python_runs_for_the_local_drill(self):
        from duet_lab import first_run

        with (
            mock.patch.object(
                first_run.subprocess, "run", side_effect=first_run.subprocess.TimeoutExpired("test", 1)
            ) as start,
            mock.patch.object(bundle, "inventory", return_value=self.pins),
        ):
            _, err = self.run_cli("demo", "--archive", self.archive, code=1)
            self.assertIn("time", err.lower())
            self.assertEqual(start.call_args.args[0][:4], [sys.executable, "-I", "-B", "-S"])
            self.assertNotIn("PATH", start.call_args.kwargs["env"])
            self.assertFalse(Path(start.call_args.kwargs["cwd"]).exists())


class RequestIllustrations(unittest.TestCase):
    def test_each_wiki_plate_shows_two_different_receipts_but_the_same_orders(self):
        from xml.etree import ElementTree
        from handbook import same_data, sources

        for language, suffix in (("en", ""), ("ko", "-KO")):
            with self.subTest(language=language):
                repo = Path(__file__).resolve().parents[1]
                chapter = (repo / "wiki" / f"First-restore{suffix}.md").read_text(encoding="utf-8")
                self.assertIn(sources.requests_link(language), chapter)
                image = repo / "docs" / f"two-requests.{language}.svg"
                self.assertEqual(image.read_text(encoding="utf-8"), same_data.poster(language))
                root = ElementTree.fromstring(image.read_bytes())
                self.assertEqual(root.attrib["role"], "img")
                self.assertEqual([e.text for e in root.findall(".//*[@data-id]")], ["01", "02", "02"])
                self.assertEqual([e.text for e in root.findall(".//*[@data-order]")], ["42", "43", "44"] * 3)
                self.assertNotIn("https:", same_data.drill(language))
                self.assertIn("--same-data --fetch", chapter)
