"""Measure synchronous commit waits past a verified statement timeout."""

import copy
import unittest
from unittest.mock import Mock, patch

from duet_lab import postgres_control as pg
from duet_lab.arena import LabError
from duet_lab.report import ROOT, read_recording
from duet_lab.sources import read_pins


class SynchronousDeadline(unittest.TestCase):
    def test_require_both_the_effective_setting_and_a_real_query_cancellation(self):
        ok = Mock(
            returncode=1, stdout="5000", stderr="ERROR:  canceling statement due to statement timeout"
        )
        with patch.object(pg, "run", return_value=ok) as run:
            pg.sleep_control(self.fake_pair())
            args = run.call_args.args[0]
            self.assertIn("PGOPTIONS=-c statement_timeout=5000", args)
            self.assertIn("SELECT pg_sleep(9)", args)
            self.assertIn("statement_timeout", args[-3])
        for field, change in [
            ("returncode", 0),
            ("returncode", 2),
            ("stdout", "0"),
            ("stderr", ""),
            ("stderr", "ERROR:  connection failed"),
        ]:
            with (
                patch.object(pg, "run", return_value=ok),
                patch.object(ok, field, change),
                self.assertRaises(LabError),
            ):
                pg.sleep_control(self.fake_pair())

    def fake_pair(self):
        trial = Mock()
        trial.a.ids = {"nodeA": "a-test"}
        trial.a.name.return_value = "nodeA"
        return trial

    def test_the_timeout_setting_must_be_in_effect_for_the_waiting_session_itself(self):
        ok = Mock(returncode=0, stdout="5000\nINSERT 0 1", stderr="")
        with patch.object(pg, "run", return_value=ok) as run:
            pg.timeout_insert(self.fake_pair())
            args = run.call_args.args[0]
            self.assertIn("PGOPTIONS=-c statement_timeout=5000", args)
            self.assertEqual(args[-1], pg.INSERT)
            self.assertIn("statement_timeout", args[-3])
        for field, change in [
            ("returncode", 1),
            ("stdout", "10\nINSERT 0 1"),
            ("stdout", "INSERT 0 1"),
            ("stderr", "WARNING"),
        ]:
            with (
                patch.object(pg, "run", return_value=ok),
                patch.object(ok, field, change),
                self.assertRaises(LabError),
            ):
                pg.timeout_insert(self.fake_pair())

    def test_invalid_evidence_on_either_side_cannot_change_the_commit_table(self):
        pin = read_pins(ROOT / "engines.lock.json")["postgres"]
        for suffix in ("", ".linux", ".guests"):
            data = read_recording(ROOT / "examples" / ("postgres" + suffix + ".json"))
            self.assertEqual(data["schema"], 3)
            self.assertEqual(len(data["policies"]), 6)
            guest = suffix == ".guests"
            pg.check_recording(data, pin, guests=guest)
            probe = data["policies"][-1]
            self.assertEqual(probe["mode"], "statement_timeout")
            self.assertEqual(probe["statement_timeout_ms"], 5000)
            self.assertGreaterEqual(probe["wait_observed_ms"], 6000)
            self.assertEqual(probe["during"], ["v1", "v1"])
            self.assertEqual(probe["first_read_b"], "v2")
            self.assertTrue(probe["sleep_cancelled"])
            self.assertEqual(probe["ack"], "after_heal")
            for k, v in [
                ("sleep_cancelled", 1),
                ("sleep_ms", 2000),
                ("wait_observed_ms", 5000),
                ("wait_observed_ms", 6001.25),
                ("statement_timeout_ms", 0),
                ("ack", "during_cut"),
                ("first_read_b", "v1"),
                ("before", ["v2", "v1"]),
            ]:
                row = copy.deepcopy(data)
                row["policies"][-1][k] = v
                with self.subTest(site=suffix, field=k), self.assertRaises(LabError):
                    pg.check_recording(row, pin, guests=guest)
            with self.assertRaises(LabError):
                pg.check_recording(data, pin, guests=not guest)

    def test_packet_drops_must_be_bound_to_each_mode_and_each_host(self):
        pin = read_pins(ROOT / "engines.lock.json")["postgres"]
        data = read_recording(ROOT / "examples/postgres.guests.json")
        for f, v in [
            ("workers", 1),
            ("nodes", 3),
            ("rootless", 1),
            ("selinux", "Permissive"),
            ("manifest", "x"),
        ]:
            r = copy.deepcopy(data)
            r["guests"][f] = v
            with self.assertRaises(LabError):
                pg.check_recording(r, pin, guests=True)
        for key, v in [
            ("mode", "async"),
            ("packets_dropped", 0),
            ("packet_drop_ms", 5999),
            ("started_at", "2026-12-01"),
        ]:
            record = copy.deepcopy(data)
            record["interruptions"][-1][key] = v
            with self.assertRaises(LabError):
                pg.check_recording(record, pin, guests=True)
