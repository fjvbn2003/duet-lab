"""Tie the receiver timeline to its two synthetic runs, including the quiet interval."""

import copy
import hashlib
import json
import unittest
from datetime import datetime
from xml.etree import ElementTree

from handbook import notices
from handbook.sources import ROOT


class RoleNotices(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/role-notices.json").read_bytes())

    def test_same_receivers_and_rules(self):
        for name, digest in self.data["rules"].items():
            content = (ROOT / "monitoring" / name).read_bytes()
            self.assertEqual(hashlib.sha256(content).hexdigest(), digest)
        self.assertIn("notice.example.yml", (ROOT / "monitoring/rules.test.yml").read_text(encoding="utf-8"))
        self.assertEqual(notices.interval(self.data, "diagnostics"), "120.0")
        self.assertEqual(notices.interval(self.data, "with_review"), "118.8")

    def test_mixed_or_incomplete_receipts_do_not_make_a_picture(self):
        for at, replacement in [
            (["job"], "another-job"),
            (["send_resolved"], 1),
            (["rules", "roles.example.yml"], "0" * 64),
            (["with_review", "rule_files"], ["roles.example.yml"]),
            (["with_review", "stages", 1, "input"], [True, 1]),
            (["with_review", "stages", 2, "roles"], [1, 0]),
            (["with_review", "stages", 2, "firing"], ["DuetPairRoleUnverified"]),
            (["with_review", "stages", 2, "up"], [1, 0]),
            (["with_review", "stages", 2, "deliveries", 0, "state"], "firing"),
            (["with_review", "stages", 2, "deliveries", 1, "notified_at"], "2026-12-31T16:35:00+00:00"),
            (["with_review", "stages", 3, "deliveries"], []),
            (["with_review", "stages", 4, "deliveries", 0, "start"], "2026-12-31T15:00:00+00:00"),
            (["diagnostics", "stages", 2, "deliveries", 1, "start"], "2026-12-31T18:00:00+01:00"),
            (["diagnostics", "stages", 2, "deliveries", 0, "end"], "tomorrow"),
        ]:
            with self.subTest(path=at):
                data = copy.deepcopy(self.data)
                record = data
                for step in at[:-1]:
                    record = record[step]
                record[at[-1]] = replacement
                with self.assertRaises(ValueError):
                    notices.readings(data)

    def test_two_vms_kept_the_same_review_open_until_after_restart(self):
        result = json.loads((ROOT / "examples/notice-valkey.json").read_bytes())
        self.assertEqual(result["service_nodes"], 2)
        self.assertEqual(result["server_version"], "9.2.2")
        self.assertIs(result["same_review_fingerprint_and_start"], True)
        for key in ("prometheus", "alertmanager", "owner", "receiver", "group_by", "send_resolved"):
            self.assertEqual(result[key], self.data[key])
        # The window experiment used these exact rules as its baseline.
        windows = json.loads((ROOT / "examples/window-metrics.json").read_bytes())
        self.assertEqual(result["rules"]["rules.yml"], windows["rules_sha256"]["before"])
        for name in self.data["rules"]:
            rule = (ROOT / "monitoring" / name).read_bytes()
            self.assertEqual(hashlib.sha256(rule).hexdigest(), result["rules"][name])
        self.assertEqual(set(result["rules"]), {"rules.yml", *self.data["rules"]})
        normal, duplicate, stopped, back = result["observations"]
        for observation in (normal, duplicate, stopped, back):
            self.assertEqual(observation["up"], [1, 1])
        for observation in (normal, back):
            self.assertEqual(observation["checked_target_flags"], [1, 0])
            self.assertEqual(observation["alerts_firing"], [])
        self.assertEqual(duplicate["sources"], ["A", "A"])
        self.assertEqual(duplicate["healthy_collector_flags"], [1, 0])
        self.assertEqual(duplicate["checked_target_flags"], [1, 1])
        self.assertEqual(stopped["checked_target_flags"], [None, None])
        self.assertEqual(stopped["sources"], ["A", "B"])
        self.assertEqual(set(stopped["alerts_firing"]), {
            notices.REVIEW, notices.UNKNOWN, "DuetReplicationDegraded",
        })
        messages = result["deliveries"]
        self.assertEqual(len(messages), 10)
        review = [row for row in messages if row["alert"] == notices.REVIEW]
        self.assertEqual([(m["step"], m["state"]) for m in review], [
            ("both-a", "firing"), ("restored", "resolved"),
        ])
        down = [row for row in messages if row["step"] == "outage"]
        self.assertEqual({(r["alert"], r["state"], r.get("target")) for r in down}, {
            (notices.MISMATCH, "resolved", None), (notices.UNKNOWN, "firing", None),
            ("DuetReplicationDegraded", "firing", "a"), ("DuetReplicationDegraded", "firing", "b"),
        })
        close, warn = [datetime.fromisoformat(next(
            row["notified_at"] for row in down if row["alert"] == name
        )) for name in (notices.MISMATCH, notices.UNKNOWN)]
        self.assertEqual((warn - close).total_seconds(), result["seconds_mismatch_resolved_to_unverified_firing"])
        self.assertLess(datetime.fromisoformat(review[0]["notified_at"]), close)
        self.assertLess(close, warn)
        self.assertLess(warn, datetime.fromisoformat(review[1]["notified_at"]))
        checks = result["replica_checks"]
        self.assertEqual([c["step"] for c in checks], ["before_stop", "after_stop", "before_restart", "after_restart"])
        for check in checks:
            self.assertEqual((check["node"], check["role"], check["order_43"]), ("B", "replica", "received"))
        for phase in ("before", "after"):
            self.assertIs(result[phase]["verified_identical"], True)
            self.assertEqual(result[phase]["order_43"], ["received", "received"])

    def test_the_same_interval_survives_print_and_language_changes(self):
        guide = (ROOT / "docs/guide.html").read_text(encoding="utf-8")
        for lang, suffix, wiki in [("ko", ".ko", "-KO"), ("en", "", "")]:
            name = f"notice.{lang}.svg"
            picture = (ROOT / "docs" / name).read_text(encoding="utf-8")
            self.assertEqual(picture, notices.poster(lang))
            svg = ElementTree.fromstring(picture)
            self.assertEqual(svg.get("{http://www.w3.org/XML/1998/namespace}lang"), lang)
            self.assertEqual(svg.get("role"), "img")
            self.assertIn("118.8", picture)
            article = (ROOT / f"wiki/Operations{wiki}.md").read_text(encoding="utf-8")
            self.assertIn(name, article)
            self.assertIn(f'id="Role-notices{wiki}"', guide)
            self.assertIn("118.8", article)
            self.assertIn("DuetPairRoleReview", article)
            manual = (ROOT / f"monitoring/notice{suffix}.md").read_text(encoding="utf-8")
            self.assertIn("notice.example.yml", manual)
            self.assertIn("118.8", manual)
            self.assertIn("119.835", manual)
            self.assertIn("../examples/notice-valkey.json", manual)
            self.assertIn("../examples/role-notices.json", manual)
            self.assertIn(f"notice{suffix}.md", (ROOT / f"monitoring/roles{suffix}.md").read_text(encoding="utf-8"))
