"""The illustrated alerts are observed rule states on synthetic endpoints."""
import copy
import json
import unittest
from xml.etree import ElementTree

from handbook.sources import ROOT


class MetricGap(unittest.TestCase):
    def setUp(self):
        self.observation = json.loads((ROOT / "examples/metric-gap.json").read_bytes())

    def test_missing_flags_then_a_persistent_fault_on_b(self):
        from handbook import metric_gap

        self.assertEqual(metric_gap.elapsed(self.observation), (157, 179))
        for field, value in [
            ("duet_healthy", 0), ("duet_collector_success", True), ("up", 0),
            ("duet_sample_timestamp_seconds", [0, 1]), ("duet_expected", 0),
            ("duet_watch_target", 0), ("node_textfile_scrape_error", 1),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                data = copy.deepcopy(self.observation)
                data["snapshots"][2]["targets"]["a"][field] = value
                metric_gap.elapsed(data)

    def test_preserve_the_alarm_identity_and_time_order(self):
        from handbook import metric_gap

        for i in range(1, 5):
            with self.subTest(step=i), self.assertRaises(ValueError):
                data = copy.deepcopy(self.observation)
                data["snapshots"][i]["alerts"][1].clear()
                metric_gap.elapsed(data)
        with self.assertRaises(ValueError):
            self.observation["snapshots"].reverse()
            metric_gap.elapsed(self.observation)

    def test_numbers_in_each_language_come_from_the_same_pair_of_observers(self):
        from handbook import metric_gap

        for lang, suffix in (("en", ""), ("ko", ".ko")):
            name = f"metric-gap.{lang}.svg"
            svg = metric_gap.diagram(lang)
            self.assertEqual(svg.encode("utf-8"), (ROOT / "docs" / name).read_bytes())
            root = ElementTree.fromstring(svg)
            self.assertEqual(root.attrib["role"], "img")
            self.assertEqual(root.attrib["{http://www.w3.org/XML/1998/namespace}lang"], lang)
            items = [n.attrib["data-elapsed"] for n in root.iter() if "data-elapsed" in n.attrib]
            self.assertEqual(items, ["157", "179"])
            page = (ROOT / f"docs/metric-gap{suffix}.md").read_text(encoding="utf-8")
            for fragment in (name, "DuetSampleIncomplete", "DuetReplicationDegraded", "metric-gap.json"):
                self.assertIn(fragment, page)

    def test_rules_have_a_direct_path_from_the_local_guide_and_both_readmes(self):
        for suffix, lang in ((".ko", "ko"), ("", "en")):
            diagram = f"metric-gap.{lang}.svg"
            page = f"docs/metric-gap{suffix}.md"
            for start in [f"README{suffix}.md", f"CONTRIBUTING{suffix}.md", "docs/guide.html"]:
                self.assertIn(page, (ROOT / start).read_text(encoding="utf-8"))
            self.assertIn(diagram, (ROOT / "docs/guide.html").read_text(encoding="utf-8"))
            self.assertIn("DuetSampleIncomplete", (ROOT / f"monitoring/window{suffix}.md").read_text(encoding="utf-8"))
