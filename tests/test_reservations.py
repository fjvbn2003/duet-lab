"""Reject misleading evidence before showing the reservation drill."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from duet_lab import reservations as demo
from duet_lab.arena import LabError
from duet_lab.report import ROOT


class ReservationTests(unittest.TestCase):
    def setUp(self):
        self.example = json.loads((ROOT / "examples/reservations.json").read_bytes())

    def test_saved_pairs_have_consistent_application_effects(self):
        for file in ("reservations.json", "reservations.linux.json", "reservations.guests.json"):
            data = json.loads((ROOT / "examples" / file).read_bytes())
            demo.validate(data)
            replay = subprocess.run(
                [sys.executable, "-m", "duet_lab.reservations", "--replay", ROOT / "examples" / file],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(replay.returncode, 0, replay.stderr)
            self.assertIn("One statement returned 0 rows", replay.stdout)
            self.assertIn("3 reservations, 3 pending messages, 4 remaining", replay.stdout)
            self.assertIn("No messages were sent", replay.stdout)
            self.assertEqual(data["transactions"]["new_id_new_order"]["remaining"], 1)
            self.assertEqual(data["failed_orders"], {"insufficient": "P0002", "outbox": "23514"})

    def test_do_not_accept_ambiguous_copies_misclassified_responses_or_extra_fields(self):
        for path, value in (
            ("schema", True),
            ("probe.blocked", 1),
            ("probe.rows", False),
            ("probe.rows", 1),
            ("committed.second", "applied"),
            ("committed.same_ticket", False),
            ("rolled_back.same_ticket", True),
            ("rolled_back.second", "replayed"),
            ("interrupted.wait_event", "WalSenderWaitForWAL"),
            ("interrupted.before.a.remaining", 4),
            ("interrupted.before.b.pending", 3),
            ("interrupted.after.a.remaining", 7),
            ("interrupted.after.b.reservations", 2),
            ("interrupted.budget_elapsed", False),
            ("requests.changed_quantity", "replayed"),
            ("requests.changed_id", "applied"),
            ("requests.same_id", "applied"),
            ("requests.new_id_new_order", "replayed"),
            ("requests.changed_order", "applied"),
            ("requests.same_ticket", False),
            ("failed_orders.outbox", "00000"),
            ("failed_orders.insufficient", "23514"),
            ("transactions.new_id_new_order.remaining", 4),
            ("transactions.changed_quantity.quantity", 3),
            ("transactions.same_id.request", "r4"),
            ("transactions.new_id_new_order.end", "commit"),
            ("final.b.pending", 4),
            ("final.a.remaining", -1),
            ("final.a.reservations", 3.0),
            ("final.b.raw", "a secret"),
            ("image", "postgres:latest"),
            ("sql_sha256", "d" * 64),
            ("server", "unknown"),
            ("docker", "bad\nvalue"),
            ("roles", "unknown"),
        ):
            with self.subTest(key=path, value=value):
                sample = copy.deepcopy(self.example)
                pointer = sample
                *parts, key = path.split(".")
                for part in parts:
                    pointer = pointer[part]
                pointer[key] = value
                with self.assertRaises(LabError):
                    demo.validate(sample)
        for bad in (
            None,
            {},
            {"schema": 1},
            dict(self.example, final=None),
            dict(self.example, server=1),
        ):
            with self.assertRaises(LabError):
                demo.validate(bad)

    def test_replays_never_contact_docker_and_accidental_overwrite_is_refused(self):
        with mock.patch.object(demo, "record", side_effect=AssertionError("unexpected live run")):
            with mock.patch.object(sys, "argv", ["demo"]):
                with mock.patch("builtins.print"):
                    demo.main()
            with tempfile.TemporaryDirectory() as td:
                file = Path(td) / "output"
                file.write_text("private")
                with mock.patch.object(sys, "argv", ["demo", "--record", str(file)]):
                    with self.assertRaises(SystemExit) as e, mock.patch("sys.stderr"):
                        demo.main()
                self.assertEqual(e.exception.code, 2)
                self.assertEqual(file.read_text(), "private")

    def test_hidden_ticket_format_must_match_the_query_result(self):
        ticket = "6aa5e7c5-3919-4e3c-b218-118a85a3b19a"
        self.assertEqual(demo.outcome("replayed|" + ticket), ("replayed", ticket))
        self.assertEqual(demo.outcome("request_mismatch|"), ("request_mismatch", ""))
        for raw in (
            "applied|",
            "replayed|x",
            "request_mismatch|" + ticket,
            "replayed|" + ticket + "\nraw",
            "order_taken|" + ticket,
            "unknown|",
            "private",
        ):
            with self.assertRaises(LabError) as error:
                demo.outcome(raw)
            self.assertNotIn(raw, str(error.exception))

    def test_recorded_packet_drop_requires_two_hosts_and_positive_counters(self):
        demo_data = json.loads((ROOT / "examples/reservations.guests.json").read_bytes())
        demo.validate(demo_data)
        for sample in (
            dict(demo_data, packet_drop_ms=249),
            dict(demo_data, packets_dropped=0),
            dict(demo_data, packets_dropped=True),
            dict(demo_data, docker="29.1.3"),
            dict(demo_data, guests=dict(demo_data["guests"], workers=1)),
            dict(demo_data, guests=dict(demo_data["guests"], nodes=3)),
        ):
            with self.assertRaises(LabError):
                demo.validate(sample)
