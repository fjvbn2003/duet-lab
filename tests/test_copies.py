"""A checked standby and a missing application acknowledgement can coexist."""

import copy
import unittest
from unittest.mock import patch

from duet_lab import copies
from duet_lab.arena import LabError
from duet_lab.report import read_recording


class ApprovedCopies(unittest.TestCase):
    def setUp(self):
        self.data = read_recording(copies.EXAMPLE)

    def test_reconcile_the_approved_six_and_the_closed_application_window(self):
        with patch("duet_lab.sources.fetch", side_effect=AssertionError("offline replay")):
            summary = copies.replay(self.data)
        self.assertEqual(summary, dict(verified=6, acknowledged=12, present=6, repaired=12, preserved=2))

    def test_reject_mixed_scopes_inconsistent_counts_and_reordered_events(self):
        mutations = [
            ("service_nodes", 3),
            ("observations.automatic_promotion", 0),
            ("observations.traffic_opened", True),
            ("observations.revoked_signer_refusals", 5),
            ("receipts.b_alone.a", self.data["receipts"]["before"]["a"]),
            ("receipts.b_alone.matches_client", True),
            ("receipts.before.b.missing", 0),
            ("receipts.after.a.records", 11),
            ("receipts.after_b_restart.matched", 1),
            ("receipts.after_b_restart.nodes_disagree", 1),
            ("service_images.couchduet", "latest"),
            ("tools.s3duet.commit", "main"),
            ("tools.ociduet.source_sha256", "x" * 64),
            ("tools.gitduet.first.refs", False),
            ("tools.sqliteduet.original_still_verifies", False),
            ("tools.couchduet.reviewed_after_recovery.documents", 2),
            ("timeline.stopped", self.data["timeline"]["back"]),
            ("timeline.approved", self.data["timeline"]["offline_start"]),
            ("timeline.events_time", "2026-12-15T10:00:09"),
            ("runtime", None),
        ]
        for path, bad in mutations:
            with self.subTest(field=path), self.assertRaises(LabError):
                record = copy.deepcopy(self.data)
                value = record
                keys = path.split(".")
                for k in keys[:-1]:
                    value = value[k]
                value[keys[-1]] = bad
                copies.replay(record)

    def test_require_a_verified_bundle_before_starting_the_local_exercise(self):
        from pathlib import Path

        with patch.object(copies, "exercise") as start:
            with self.assertRaises(LabError):
                copies.local_drill(Path("absent-bundle"), "1" * 64)
            start.assert_not_called()
