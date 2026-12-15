"""A live peer cannot stand in for ten missing client acknowledgements."""

import copy
import unittest
from unittest import mock

from duet_lab import incident, ledger
from duet_lab.arena import LabError
from duet_lab.report import read_recording


class InterruptedWriters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read_recording(incident.SAMPLE)

    def corrupt(self, *path, new):
        record = copy.deepcopy(self.data)
        target = record
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = new
        with self.subTest(path=path), self.assertRaises(LabError):
            incident.replay(record)

    def test_each_comparison_uses_new_seals_and_a_pinned_client_ledger(self):
        with (
            mock.patch.object(ledger, "inspect_survivor", wraps=ledger.inspect_survivor) as survivor,
            mock.patch.object(ledger, "reconcile", wraps=ledger.reconcile) as pair,
        ):
            result = incident.replay(self.data)
        self.assertEqual(set(result), {"postgres", "mariadb", "seaweedfs"})
        self.assertEqual(survivor.call_count, 3)
        self.assertEqual(pair.call_count, 6)
        for call in survivor.call_args_list + pair.call_args_list:
            self.assertRegex(call.kwargs["client_sha256"], r"^[0-9a-f]{64}$")
        for engine in result:
            self.assertEqual(
                result[engine], dict(acknowledged=12, survivor=2, missing=10, rejoined=12, final=13)
            )

    def test_halted_state_is_observed_independently(self):
        self.corrupt("environment", "guests", new=3)
        self.corrupt("isolation", "vmi_absent", new=1)
        self.corrupt("isolation", "launcher_absent", new=False)
        self.corrupt("isolation", "containers_running_on_boot", new=1)
        self.corrupt("timeline", "observed", new=self.data["timeline"]["back"])
        self.corrupt("timeline", "repaired", new="2026-12-15T00:00:00")

    def test_all_three_need_the_original_source_exports_and_refusals(self):
        for engine in self.data["runs"]:
            p = ("runs", engine)
            self.corrupt(*p, "source_sha256", new="f" * 64)
            self.corrupt(*p, "commit", new="f" * 40)
            self.corrupt(*p, "exports_sha256", "halted-b", new="a" * 64)
            self.corrupt(*p, "observations", 2, "report", "b", "missing", new=0)
            self.corrupt(*p, "observations", 2, "exit_code", new=True)
            self.corrupt(*p, "observations", 2, "writer", new="b")
            self.corrupt(*p, "observations", -2, "rejected_on", new=["a"])
            self.corrupt(*p, "observations", -1, "report", "b", "changed", new=1)
        p = ("runs", "postgres")
        self.corrupt(*p, "sql_sha256", new="e" * 64)
        self.corrupt(*p, "observations", 3, "privilege_revoked_before_reconnect", new=False)
        self.corrupt("runs", "mariadb", "observations", 3, "read_only_at_restart", new=False)
        self.corrupt("runs", "seaweedfs", "observations", 3, "old_key_status", new=200)

    def test_heartbeats_cannot_substitute_for_a_body_scan(self):
        self.corrupt("probes", 1, "counts", "only_a", new=0)
        self.corrupt("probes", 2, "verify_exit", new=0)
        self.corrupt("probes", 2, "at", new=self.data["probes"][1]["at"])
        self.corrupt("collector", "before", "metrics", "healthy", new=1)
        self.corrupt("collector", "after", "metrics", "weedduet_tree_verified", new=True)
        self.corrupt("collector", "stale", "reference", new="closed13")
        self.corrupt("collector", "final", "metrics", "weedduet_tree_files_b", new=12)

    def test_exact_approved_copy_is_the_only_repair_in_the_record(self):
        for key, bad in [
            ("both_sync_stopped", False),
            ("copied_bytes", 27),
            ("copied_files", 11),
            ("second_apply_copies", 1),
            ("tree_sha256", "0" * 64),
        ]:
            self.corrupt("runs", "seaweedfs", "observations", 4, key, new=bad)
        self.corrupt(
            "references",
            "closed13",
            "tree_sha256",
            new=self.data["references"]["closed12"]["tree_sha256"],
        )
        self.corrupt("references", "closed12", "bytes", new=29)


if __name__ == "__main__":
    unittest.main()
