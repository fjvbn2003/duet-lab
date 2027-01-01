"""Check the two Prometheus observers and the operator's time line."""

import copy
import hashlib
import json
import unittest
from xml.etree import ElementTree

from handbook.sources import ROOT


class WindowMetrics(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/window-metrics.json").read_bytes())

    def test_rules_in_the_two_runs(self):
        current = (ROOT / "monitoring/rules.yml").read_bytes()
        prior = json.loads((ROOT / "examples/role-flags.json").read_bytes())
        digests = self.data["rules_sha256"]
        self.assertEqual(digests["before"], prior["rules_sha256"]["rules.yml"])
        self.assertEqual(digests["after"], hashlib.sha256(current).hexdigest())
        self.assertEqual(
            digests["before"], "c512e4b7bc45d5c30739389e277113bb83b2515e9624442ad1060e39d263a947"
        )
        self.assertNotEqual(digests["before"], digests["after"])
        # Pin the entire part used by the older role and notification trials.
        common, marker, _ = current.partition(b"      # The signed receipts")
        self.assertTrue(marker)
        self.assertEqual(
            hashlib.sha256(common).hexdigest(),
            "b3c90b01a2127ff480cb5b8b12ebcff34982f4c48261bb7796b02f5c84a2822c",
        )

    def test_a_fraction_is_never_an_order(self):
        from handbook.window_metrics import timeline

        self.assertEqual(timeline(self.data), ["18:35:24", "18:36:24", "18:37:24", "18:38:24"])
        for tag, key, replacement in [
            ("real_ok", "count", False),
            ("real_failed", "success", 1),
            ("real_missing", "count", 0),
            ("partial", "count", 1),
            ("foreign", "extra", {}),
            ("forever", "expiry", 42),
            ("negative", "inventory", 1),
            ("nan", "sample", 0),
        ]:
            data = copy.deepcopy(self.data)
            data["inputs"][tag][key] = replacement
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                timeline(data)

    def test_both_observers_see_recovery_after_the_same_hold(self):
        from handbook.window_metrics import timeline

        for observer in ("before", "after"):
            for index in range(4):
                data = copy.deepcopy(self.data)
                record = data["observations"][observer][index]
                if index < 3:
                    del record["alerts"]["partial"]
                else:
                    record["alerts"]["partial"] = ["DuetWindowAuditIncomplete", "pending"]
                with self.subTest(observer=observer, index=index), self.assertRaises(ValueError):
                    timeline(data)
        self.data["observations"]["after"].reverse()
        with self.assertRaises(ValueError):
            timeline(self.data)

    def test_labels_and_utc_times_in_both_languages(self):
        from handbook.window_metrics import diagram, timeline

        for lang, suffix in (("en", ""), ("ko", ".ko")):
            name = f"window-metrics.{lang}.svg"
            svg = diagram(lang)
            root = ElementTree.fromstring(svg)
            self.assertEqual(svg.encode(), (ROOT / "docs" / name).read_bytes())
            self.assertEqual(root.attrib["role"], "img")
            self.assertEqual(root.attrib["{http://www.w3.org/XML/1998/namespace}lang"], lang)
            self.assertEqual([n.text for n in root.iter() if n.get("data-time")], timeline(self.data))
            notes = (ROOT / f"monitoring/window{suffix}.md").read_text(encoding="utf-8")
            for part in (name, "0.5", "DuetWindowAuditIncomplete", "duet_expected", "window-metrics.json"):
                self.assertIn(part, notes)
