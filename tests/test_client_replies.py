"""A client's final line and the next stored key come from different reads."""

import copy
import hashlib
import json
import unittest

from duet_lab import catalog, clients
from duet_lab.arena import LabError
from duet_lab.report import ROOT


class ClientReplies(unittest.TestCase):
    def setUp(self):
        self.raw = (ROOT / "handbook/reply.json").read_bytes()
        self.data = json.loads(self.raw)
        self.trial = dict(pinned=self.data["image"], server_version="11.8.10",
                          source_sha256={"bin/mariaduet": self.data["files_sha256"]["bin/mariaduet"]})

    def test_current_kit_includes_the_separate_single_host_trial(self):
        name = "test/results/ubuntu/client-reply.json"
        self.assertIn(name, catalog.report_paths("mariaduet", current=True))
        self.assertNotIn(name, catalog.report_paths("mariaduet", current=False))
        lock = clients.selection()[0]["mariaduet"]
        self.assertEqual(lock["reports"][name], hashlib.sha256(self.raw).hexdigest())
        self.assertEqual(lock["files"]["bin/mariaduet"], self.data["files_sha256"]["bin/mariaduet"])
        catalog.check_replies(self.trial, self.data)

    def test_reject_unrelated_binaries_and_unverified_observations(self):
        for change in [
            lambda d: d.update(image=d["image"] + "0"),
            lambda d: d["files_sha256"].update({"bin/mariaduet": "a" * 64}),
            lambda d: d.update(engine="11.8.11"),
            lambda d: d.update(finished_utc="2026-12-32T09:30:00+00:00"),
            lambda d: d.update(finished_utc="2026-12-31T09:30:00"),
            lambda d: d.update(finished_utc="2026-12-31T09:30:00+09:00"),
            lambda d: d.update(finished_utc=None),
            lambda d: d["runs"][0].update(b_confirmed_keys=164),
            lambda d: d["runs"][1].update(both_read_ms=0),
            lambda d: d["runs"].pop(),
            lambda d: d["runs"][0].update(verified=1),
            lambda d: d["runs"][0].update(confirmed_on_a=0),
            lambda d: d["runs"][0].update(next_on_a=False),
            lambda d: d["runs"][0].update(next_key=165),
            lambda d: d["runs"][1].update(b_confirmed_keys=1000),
            lambda d: d["runs"][1].update(b_read_ms=-1),
            lambda d: d["runs"][1].update(next_on_b=0),
            lambda d: d["runs"][1].update(total_per_node=168),
            lambda d: d["runs"][2].update(last_reply=10 ** 20),
            lambda d: d["runs"][2].update(reply_bytes=1),
            lambda d: d["runs"][2].update(both_read_ms=1.25),
        ]:
            bad = copy.deepcopy(self.data)
            change(bad)
            with self.subTest(change=change), self.assertRaises(LabError):
                catalog.check_replies(self.trial, bad)
