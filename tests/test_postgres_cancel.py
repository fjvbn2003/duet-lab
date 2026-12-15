"""Protect the distinction between a successful process exit and replay by B."""

import copy
import unittest
from unittest.mock import Mock, patch

from duet_lab import postgres_control as pg
from duet_lab.arena import LabError
from duet_lab.report import ROOT, read_recording
from duet_lab.sources import read_pins


class CancelWait(unittest.TestCase):
    def test_read_only_validation_of_both_old_and_extended_records(self):
        pin = read_pins(ROOT / "engines.lock.json")["postgres"]
        for f in ("postgres.json", "postgres.linux.json"):
            data = read_recording(ROOT / "examples" / f)
            self.assertEqual(data["schema"], 3)
            self.assertEqual(
                [p["mode"] for p in data["policies"]],
                ["async", "remote_apply", "local_override", "pgduet", "cancel_wait", "statement_timeout"],
            )
            pg.check_recording(data, pin)
            last = data["policies"][4]
            self.assertEqual(last["ack"], "warning_during_cut")
            self.assertEqual(last["during"], ["v2", "v1"])
            self.assertEqual(last["after"], ["v2", "v2"])
            self.assertEqual(last["sync_rep_waits"], 2)
            self.assertEqual(last["client"]["status"], "INSERT 0 1")
            self.assertEqual(last["client"]["exit"], 0)
            self.assertTrue(last["client"]["local_commit_warning"])
            self.assertEqual(last["retry"]["same_id"], "existing_match")
            self.assertEqual(last["retry"]["changed_body"], "existing_mismatch")
            self.assertEqual(last["retry"]["new_id"], "inserted")
            self.assertEqual(last["retry"]["copies_of_v2"], [2, 2])
            for name, field, value in [
                ("client", "exit", False),
                ("client", "status", "INSERT 0 0"),
                ("client", "local_commit_warning", False),
                ("client", "other", "unexpected"),
                ("retry", "same_id", "inserted"),
                ("retry", "changed_body", "existing_match"),
                ("retry", "new_id", "existing_match"),
                ("retry", "copies_of_v2", [1, 2]),
                (None, "before_cancel", ["v2", "v1"]),
                (None, "ack", "during_cut"),
                (None, "sync_rep_waits", 1),
                (None, "first_read_b", "v2"),
            ]:
                bad = copy.deepcopy(data)
                target = bad["policies"][4]
                (target if name is None else target[name])[field] = value
                with self.subTest(field=field), self.assertRaises(LabError):
                    pg.check_recording(bad, pin)
            short = dict(data, policies=data["policies"][:4])
            with self.assertRaises(LabError):
                pg.check_recording(short, pin)
            pg.check_recording(dict(short, schema=1), pin)
            pg.check_recording(dict(data, policies=data["policies"][:5], schema=2), pin)
            with self.assertRaises(LabError):
                pg.check_recording(dict(data, schema=2), pin)
            with self.assertRaises(LabError):
                pg.check_recording(dict(data, schema=1), pin)

    def test_collect_only_the_exact_backend_and_statement(self):
        trial = Mock()
        trial.query.side_effect = ["31", "31", "t"]
        self.assertEqual(pg.waiting_pid(trial), "31")
        pg.cancel_target(trial, "31")
        for cmd in trial.query.call_args_list:
            self.assertEqual(cmd.args[0], "a")
            self.assertIn("wait_event = 'SyncRep'", cmd.args[1])
            self.assertIn("state = 'active'", cmd.args[1])
            self.assertIn("application_name = 'duet_lab_sync_cancel'", cmd.args[1])
            self.assertIn("pid <> pg_backend_pid()", cmd.args[1])
            self.assertIn("INSERT INTO events VALUES (2, 'v2')", cmd.args[1])
        self.assertNotIn("pg_cancel_backend", trial.query.call_args_list[1].args[1])
        sql = trial.query.call_args.args[1]
        self.assertIn("pg_cancel_backend(pid)", sql)
        self.assertIn("pid = 31", sql)

    def test_no_cancel_if_target_is_ambiguous_or_changes(self):
        for value in ("0", "001", "2\n3", "5.0", "-1", "6 ", "7;", "８", "1" * 20):
            trial = Mock()
            trial.query.return_value = value
            with self.subTest(value=value), self.assertRaises(LabError):
                pg.waiting_pid(trial)
            with self.assertRaises(LabError):
                pg.cancel_target(trial, value)
            self.assertEqual(trial.query.call_count, 1)
        trial = Mock()
        trial.query.return_value = ""
        self.assertEqual(pg.waiting_pid(trial), "")
        for other in ("", "42"):
            trial = Mock()
            trial.query.return_value = other
            with self.assertRaises(LabError):
                pg.cancel_target(trial, "41")
            self.assertEqual(trial.query.call_count, 1)
        for outcome in ("f", "", "t\nt"):
            trial = Mock()
            trial.query.side_effect = ["41", outcome]
            with self.assertRaises(LabError):
                pg.cancel_target(trial, "41")
            self.assertEqual(trial.query.call_count, 2)

    def test_success_without_warning_and_failure_are_not_this_observation(self):
        p = Mock(
            returncode=0,
            stdout="INSERT 0 1",
            stderr=(
                "WARNING:  canceling wait for synchronous replication due to user request\n"
                "DETAIL:  The transaction has already committed locally, but might not have been replicated to the standby."
            ),
        )
        self.assertEqual(pg.cancel_reply(p), dict(exit=0, status="INSERT 0 1", local_commit_warning=True))
        for k, v in (
            ("returncode", 1),
            ("stdout", ""),
            ("stderr", ""),
            ("stderr", "other warning"),
            ("stderr", p.stderr.splitlines()[0]),
            ("stderr", p.stderr.splitlines()[1]),
            ("stderr", p.stderr + "\nERROR: unrelated"),
        ):
            with patch.object(p, k, v), self.assertRaises(LabError):
                pg.cancel_reply(p)

    def test_if_a_probe_fails_reconnect_and_do_not_retry_or_cancel(self):
        import threading

        released = threading.Event()
        trial = Mock()
        trial.heal.side_effect = released.set

        def stop_check(*args):
            raise LabError("no evidence")

        with (
            patch.object(pg, "send_cancellable", side_effect=lambda _: released.wait(3)) as write,
            patch.object(pg, "waiting_pid", side_effect=stop_check),
            patch.object(pg, "cancel_target") as cancel,
            self.assertRaisesRegex(LabError, "no evidence"),
        ):
            pg.cancel_and_observe(trial)
        write.assert_called_once_with(trial)
        trial.heal.assert_called_once()
        cancel.assert_not_called()

    def test_payload_mismatch_check_requires_the_original_value(self):
        trial = Mock()
        trial.query.return_value = "2"
        with self.assertRaises(LabError):
            pg.retry_control(trial)
        trial = Mock()
        trial.query.side_effect = ["", "changed"]
        with self.assertRaises(LabError):
            pg.retry_control(trial)
