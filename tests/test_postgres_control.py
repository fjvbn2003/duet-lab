"""Require evidence of a real PostgreSQL acknowledgement or a server-side wait."""

import threading
import unittest
from unittest.mock import patch

from duet_lab import postgres_control as pg
from duet_lab.arena import LabError


class Link:
    """Two independent sessions and one application writer."""

    def __init__(self, mode):
        self.mode = mode
        self.waiting = threading.Event()
        self.online = threading.Event()
        self.online.set()
        self.applied = False
        self.value = "v1"
        self.tries = 0
        self.waits = 0
        self.invalid_read = False
        self.failure = False

    def cut(self):
        self.online.clear()

    def heal(self):
        self.online.set()

    def write(self, value):
        if value != "v2":
            raise AssertionError(value)
        self.tries += 1
        if self.mode == "remote_apply":
            self.waiting.set()
            if not self.online.wait(3):
                raise AssertionError("the test never restored the link")
        if self.failure:
            raise LabError("write failed")
        self.value = value

    def read(self):
        if not self.online.is_set() and self.invalid_read:
            return "v2", "v2"
        return self.value, self.value if self.online.is_set() else "v1"

    def query(self, node, sql):
        if node != "a" or "pg_stat_activity" not in sql or "SyncRep" not in sql or "IPC" not in sql:
            raise AssertionError("Expected a writer-specific replication wait query")
        self.waits += 1
        return "1" if self.waiting.wait(0.2) else "0"


class CommitControl(unittest.TestCase):
    def test_both_async_modes_ack_before_reconnect(self):
        for mode in ("async", "pgduet"):
            trial = Link(mode)
            result = pg.cut_and_observe(trial, mode)
            self.assertEqual(result["ack"], "during_cut")
            self.assertEqual(result["during"], ["v2", "v1"])
            self.assertEqual(result["after"], ["v2", "v2"])
            self.assertEqual(result["sync_rep_waits"], 0)
            self.assertTrue(trial.online.is_set())
            self.assertEqual(trial.tries, 1)

    def test_wait_for_replication_observed_twice_before_healing(self):
        trial = Link("remote_apply")
        with patch.object(pg.time, "sleep"):
            result = pg.cut_and_observe(trial, "remote_apply")
        self.assertEqual(result["ack"], "after_heal")
        self.assertEqual(result["during"][1], "v1")
        self.assertEqual(result["after"], ["v2", "v2"])
        self.assertEqual(result["sync_rep_waits"], 2)
        self.assertGreaterEqual(trial.waits, 2)
        self.assertEqual(trial.tries, 1)

    def test_early_ack_is_not_a_replication_wait(self):
        trial = Link("async")
        trial.waiting.set()
        with self.assertRaisesRegex(LabError, "before"):
            pg.cut_and_observe(trial, "remote_apply")
        self.assertTrue(trial.online.is_set())

    def test_a_timeout_alone_cannot_count_as_a_synchronous_wait(self):
        trial = Link("remote_apply")
        with (
            patch.object(trial, "query", return_value="0"),
            patch.object(pg, "until", side_effect=LabError("no SyncRep")),
            self.assertRaisesRegex(LabError, "SyncRep"),
        ):
            pg.cut_and_observe(trial, "remote_apply")
        self.assertTrue(trial.online.is_set())
        self.assertEqual(trial.tries, 1)

    def test_link_restored_on_invalid_read_or_unsuccessful_commit(self):
        for mode in ("async", "remote_apply", "pgduet"):
            for attr in ("failure", "invalid_read"):
                with self.subTest(mode=mode, attr=attr):
                    trial = Link(mode)
                    setattr(trial, attr, True)
                    with patch.object(pg.time, "sleep"), self.assertRaises(LabError):
                        pg.cut_and_observe(trial, mode)
                    self.assertTrue(trial.online.is_set())
                    self.assertEqual(trial.tries, 1)

    def test_required_first_read_after_sync_ack(self):
        trial = Link("remote_apply")
        original_read = trial.read
        remaining = [("v1", "v1"), ("v2", "v1")]

        def stale():
            return remaining.pop(0) if remaining else original_read()

        with patch.object(trial, "read", side_effect=stale), patch.object(pg.time, "sleep"):
            with self.assertRaisesRegex(LabError, "acknowledgement"):
                pg.cut_and_observe(trial, "remote_apply")
        self.assertTrue(trial.online.is_set())
        self.assertEqual(trial.tries, 1)

    def test_local_setting_applies_only_to_the_one_insert(self):
        trial = Link("local_override")

        def query(node, sql):
            self.assertEqual(node, "a")
            self.assertIn("BEGIN", sql)
            self.assertIn("SET LOCAL synchronous_commit", sql)
            self.assertIn("INSERT INTO events VALUES (2, 'v2')", sql)
            self.assertIn("COMMIT", sql)
            trial.write("v2")
            return "local"

        with patch.object(trial, "query", side_effect=query) as configured:
            result = pg.cut_and_observe(trial, "local_override")
        configured.assert_called_once()
        self.assertEqual(result["ack"], "during_cut")
        self.assertEqual(result["first_read_b"], "v1")
        self.assertEqual(trial.tries, 1)

    def test_unknown_policy_cannot_open_the_link(self):
        trial = Link("async")
        with self.assertRaises(LabError):
            pg.cut_and_observe(trial, "unknown")
        self.assertTrue(trial.online.is_set())
        self.assertEqual(trial.tries, 0)


class NativeSetup(unittest.TestCase):
    def test_recovery_state_is_part_of_the_contract(self):
        from unittest.mock import Mock

        trial = Mock()
        trial.query.side_effect = ["f|off", "t|on"]
        self.assertTrue(pg.check_roles(trial, "async"))
        trial.query.side_effect = ["f|off", "f|off"]
        with self.assertRaises(LabError):
            pg.check_roles(trial, "remote_apply")
        trial.query.side_effect = ["f|off", "f|off"]
        self.assertFalse(pg.check_roles(trial, "pgduet"))
        trial.query.side_effect = ["f|off", "t|on"]
        with self.assertRaises(LabError):
            pg.check_roles(trial, "pgduet")

    def test_unverified_stream_or_multiple_receivers_rejected(self):
        from unittest.mock import Mock

        trial = Mock()
        trial.query.return_value = "duet_b|streaming|sync"
        self.assertTrue(pg.streaming(trial, "remote_apply"))
        self.assertFalse(pg.streaming(trial, "async"))
        for unexpected in (
            "duet_b|catchup|sync",
            "duet_b|streaming|sync\nduet_c|streaming|async",
            "other|streaming|sync",
            "",
        ):
            trial.query.return_value = unexpected
            self.assertFalse(pg.streaming(trial, "remote_apply"))

    def test_all_rows_required_after_recovery(self):
        from unittest.mock import Mock

        trial = Mock()
        trial.query.side_effect = ["1|v1\n2|v2", "2|v2"]
        with self.assertRaisesRegex(LabError, "events"):
            pg.check_rows(trial)
        trial.query.side_effect = ["1|v1\n2|v2", "1|v1\n2|v2"]
        pg.check_rows(trial)

    def test_written_file_is_valid_json_and_ends_with_one_newline(self):
        import tempfile
        from pathlib import Path

        from duet_lab import __main__ as cli
        from duet_lab.report import read_recording

        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "result.json"
            result = {"schema": 1, "policies": []}
            with (
                patch.object(cli, "compare_replication", return_value=result) as compare,
                patch("sys.argv", ["duet-lab", "compare-postgres", "--json", str(dest)]),
            ):
                self.assertFalse(cli.main())
                compare.assert_called_once_with("postgres")
            self.assertEqual(read_recording(dest), result)
            self.assertTrue(dest.read_bytes().endswith(b"\n"))
            self.assertFalse(dest.read_bytes().endswith(b"\n\n"))

    def test_compare_postgres_will_not_clobber_a_report_or_start_a_run(self):
        import subprocess
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "report.json"
            dest.write_text("prior results")
            entry = Path(__file__).resolve().parents[1] / "duet-lab"
            p = subprocess.run(
                [str(entry), "compare-postgres", "--json", str(dest)],
                text=True,
                capture_output=True,
                timeout=8,
            )
            self.assertEqual(p.returncode, 2, p.stderr)
            self.assertIn("exists", p.stderr)
            self.assertEqual(dest.read_text(), "prior results")


class RecordedPolicies(unittest.TestCase):
    def setUp(self):
        from duet_lab.report import ROOT, read_recording
        from duet_lab.sources import read_pins

        self.pin = read_pins(ROOT / "engines.lock.json")["postgres"]
        self.files = [read_recording(ROOT / "examples" / f"postgres{ext}.json") for ext in ("", ".linux")]

    def test_two_recordings_support_the_same_commit_table(self):
        for data in self.files:
            pg.check_recording(data, self.pin)
        self.assertEqual(pg.outcomes(self.files[0]), pg.outcomes(self.files[1]))

    def test_missing_mode_wrong_pin_and_fabricated_ack_are_rejected(self):
        import copy

        for key, value in (
            ("mode", "async"),
            ("first_read_b", "v1"),
            ("sync_rep_waits", 1),
            ("ack", "during_cut"),
            ("during", ["v1", "v2"]),
            ("after", ["v1", "v2"]),
            ("b_in_recovery", 1),
            ("synchronous_standby_names", ""),
            ("synchronous_commit", "local"),
            ("server", "10.1"),
            ("private", "unexpected"),
        ):
            record = copy.deepcopy(self.files[0])
            record["policies"][1][key] = value
            with self.subTest(key=key), self.assertRaises(LabError):
                pg.check_recording(record, self.pin)
        for key in ("source", "image", "schema", "observed_at", "docker", "policies"):
            record = copy.deepcopy(self.files[1])
            record[key] = True if key == "schema" else None
            with self.subTest(key=key), self.assertRaises(LabError):
                pg.check_recording(record, self.pin)
        for seq in ([0, 2, 3], [0, 1, 2, 2], [0, 1, 2, 3, 3]):
            record = copy.deepcopy(self.files[1])
            record["policies"] = [record["policies"][i] for i in seq]
            with self.subTest(seq=seq), self.assertRaises(LabError):
                pg.check_recording(record, self.pin)
