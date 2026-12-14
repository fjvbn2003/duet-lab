"""Each exercise needs a refusal, an explicit decision and a checked result."""

import copy
import unittest
from unittest import mock

from duet_lab import tabletop
from duet_lab.arena import LabError
from duet_lab.protocol import TOOLS
from duet_lab.report import read_recording


class HandoverEvidence(unittest.TestCase):
    def setUp(self):
        self.records = read_recording(tabletop.RECORDS)

    def mutate(self, engine, *keys, value):
        records = copy.deepcopy(self.records)
        target = records[engine]
        for key in keys[:-1]:
            target = target[key]
        target[keys[-1]] = value
        with self.assertRaises(LabError):
            tabletop.summarize(records)

    def test_current_sources_and_checked_results(self):
        cases = tabletop.summarize(self.records)
        self.assertEqual(set(cases), set(TOOLS))
        for engine, case in cases.items():
            self.assertEqual(case["tool"], TOOLS[engine])
            self.assertRegex(case["commit"], r"^[a-f0-9]{40}$")
            self.assertEqual(case["matched"], 2 if engine in ("postgres", "mariadb") else 3)
            if engine in ("valkey", "etcd", "clickhouse"):
                self.assertEqual(len(case["writes"]), 2)
                self.assertGreater(min(case["writes"]), 0)

    def test_isolation_and_confirmation_cannot_be_inferred_from_health(self):
        for engine in ("valkey", "etcd", "clickhouse"):
            for index in (0, 1):
                path = ["drills", index, "observations"]
                self.mutate(engine, *path, 1, "plan_refused", value=False)
                self.mutate(engine, *path, 2, "check_exit", value=True)
                self.mutate(engine, *path, 3, "promotion_refused", value=False)
                self.mutate(engine, *path, 5, "operator_confirmed", value=1)
                self.mutate(engine, *path, 5, "original_writer_off", value=False)
                self.mutate(engine, *path, 5, "confirmation_to_new_write_s", value=-1)
                self.mutate(engine, *path, 6, "stale_containers_running", value=1)
                self.mutate(engine, *path, -1, "matched_values_per_node", value=2)
                self.mutate(engine, "drills", index, "power_off_verified", value="2099-01-01T00:00:00Z")
            self.mutate(engine, "drills", 1, "source_sha256", value="a" * 64)
        self.mutate("valkey", "drills", 0, "observations", 7, "published_ports", value=1)

    def test_database_accounts_have_a_verified_closed_interval(self):
        for engine in ("postgres", "mariadb"):
            path = ["observations_by_run", 0, "observations"]
            rows = self.records[engine]["observations_by_run"][0]["observations"]
            for step, name, bad in (
                ("first_write", "insert_denied", []),
                ("partition", "old_writer_revoked", False),
                ("partition", "frozen_nodes", ["b"]),
                ("reconnected", "writer", "a"),
                ("operator_handoff", "rows", [2, 1]),
                ("operator_handoff", "insert_denied", ["b"]),
            ):
                n = next(i for i, row in enumerate(rows) if row["event"] == step)
                self.mutate(engine, *path, n, name, value=bad)
            self.mutate(engine, *path, 1, "event", value="freeze")
        self.mutate("postgres", "observations_by_run", 0, "sql_sha256", value="0" * 64)
        self.mutate("mariadb", "observations_by_run", 1, "observations", -2, "writer", value="b")

    def test_s3_requires_revocation_comparison_and_real_permission_denials(self):
        for event, field, bad in (
            ("configured", "distinct_credentials", False),
            ("partition", "reader_put", 200),
            ("partition", "reader_delete", 200),
            ("policy_edit", "server_absent", False),
            ("verified", "filer_byte_comparison", False),
            ("frozen", "put", [403, 201]),
            ("handoff", "revoked_old_keys", 1),
            ("handoff", "matching_objects", [2, 3]),
        ):
            for i, record in enumerate(self.records["seaweedfs"]["steps"]):
                if record["event"] == event:
                    self.mutate("seaweedfs", "steps", i, field, value=bad)

    def test_only_validated_fields_reach_the_page(self):
        original = tabletop.render(self.records)
        self.records["valkey"]["extra"] = "</script><p>unsafe</p>"
        self.assertEqual(tabletop.render(self.records), original)
        self.assertEqual(original, tabletop.PAGE.read_text(encoding="utf-8"))
        self.assertNotIn("fetch(", original)
        self.assertNotIn("innerHTML", original)
        self.assertNotIn("localStorage", original)

    def test_commit_bound_remote_check(self):
        with mock.patch.object(tabletop, "fetch", return_value=b"{}"):
            with self.assertRaises(LabError):
                tabletop.verify(self.records)


if __name__ == "__main__":
    unittest.main()
