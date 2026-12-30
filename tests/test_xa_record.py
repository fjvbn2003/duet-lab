"""The two server readings belong to one test order in each trial."""

import copy
import hashlib
import unittest

from duet_lab import catalog, clients
from duet_lab.arena import LabError
from duet_lab.report import ROOT, read_recording


class PreparedOrder(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "handbook" / "xa.json"
        self.row = read_recording(self.path)
        fields = ("source_sha256", "source", "server_version", "engine", "os", "runtime", "architecture")
        self.trial = {k: self.row[k] for k in fields}
        self.trial["pinned"] = self.row["image"]

    def test_current_pin_includes_the_order_record(self):
        path = "test/results/ubuntu/prepared-xa.json"
        self.assertIn(path, catalog.report_paths("mariaduet", current=True))
        self.assertNotIn(path, catalog.report_paths("mariaduet", current=False))
        lock = clients.selection()[0]["mariaduet"]
        self.assertEqual(lock["reports"][path], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(self.row["source_sha256"], lock["files"])
        catalog.check_xa_order(self.trial, self.row)

    def test_reject_a_second_order_or_a_misleading_zero(self):
        catalog.check_xa_order(self.trial, self.row)
        for edit in (
            lambda d: d.update(guests=2.0),
            lambda d: d.update(raw_id="private"),
            lambda d: d.update(image="different"),
            lambda d: d.update(source="b" * 40),
            lambda d: d.update(source_sha256={"bin/mariaduet": "0" * 64}),
            lambda d: d["fixture"].update(prepared_order=3),
            lambda d: d["trials"].reverse(),
            lambda d: d["trials"].pop(),
            lambda d: d["trials"][1].update(logical_orders_waiting=2),
            lambda d: d["trials"][1].update(same_xa_record=False),
            lambda d: d["trials"][1].update(decided_on="B"),
            lambda d: d["trials"][1].update(decided_at=d["trials"][0]["decided_at"]),
            lambda d: d["trials"][0]["pending"]["prepared"].update(B=0),
            lambda d: d["trials"][0]["pending"]["checks"]["A"].update(collector_success=0),
            lambda d: d["trials"][0]["pending"]["checks"]["B"].update(identifier_withheld=False),
            lambda d: d["trials"][0]["pending"]["checks"]["B"]["metrics"].pop("peer_prepared_xa"),
            lambda d: d["trials"][0]["pending"]["checks"]["A"]["metrics"].update(transaction_id="private"),
            lambda d: d["trials"][0]["settled"]["orders"]["B"].append(2),
            lambda d: d["trials"][1]["settled"]["orders"]["A"].pop(),
            lambda d: d["trials"][1]["settled"]["app_sessions"].update(A=False),
            lambda d: d["trials"][1]["settled"]["order_3_error"].update(A=0),
        ):
            bad = copy.deepcopy(self.row)
            edit(bad)
            with self.subTest(line=edit.__code__.co_firstlineno), self.assertRaises(LabError):
                catalog.check_xa_order(self.trial, bad)
