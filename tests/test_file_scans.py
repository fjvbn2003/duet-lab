"""Only present the matched Rocky Linux trials as a pair. Never pool two scans."""
import copy
import json
import re
import unittest
from html.parser import HTMLParser

from duet_lab.portable import policy
from duet_lab.sources import read_pins
from handbook.sources import ROOT, SITE


class Cells(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.readings = []
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "td" and "data-mode" in fields:
            self.readings.append(fields)


class FileScans(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "examples/seaweed-operations.json").read_bytes())
        self.pin = read_pins(ROOT / "engines.lock.json")["seaweedfs"]

    def test_page_includes_both_scans_of_every_experiment(self):
        from handbook import scans

        html = scans.render()
        self.assertEqual(html.encode(), (ROOT / "docs/scans.html").read_bytes())
        self.assertIn(f'<link rel="canonical" href="{SITE}scans.html">', html)
        css, = re.findall(r"<style>(.*?)</style>", html, flags=re.S)
        js, = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
        self.assertIn(policy(js, css), html)
        self.assertNotIn("<script src", html)
        self.assertNotIn("unsafe-inline", html)
        self.assertIn("connect-src 'none'", html)
        cells = Cells(html).readings
        self.assertEqual(len(cells), 40)
        for lang in ("ko", "en"):
            for i, group in enumerate(self.record["experiments"]):
                for run in group["runs"]:
                    with self.subTest(lang=lang, group=i, mode=run["mode"]):
                        cell, = [v for v in cells if v["data-set"] == str(i)
                                 and v["data-mode"] == run["mode"] and v["data-lang"] == lang]
                        self.assertEqual(json.loads(cell["data-before"]), run["b_before"])
                        self.assertEqual(json.loads(cell["data-scans"]), run["b_after"])
                        self.assertEqual(json.loads(cell["data-log"]), run["visible_ids"])
                        self.assertEqual(cell["data-started"], run["started"])

    def test_do_not_hide_a_changed_second_read_or_move_it_between_trials(self):
        from handbook.scans import records as scans

        for field, value in [
            ("b_after", [[1, 2], [1, 2, 3]]), ("b_after", [[1, 2], [1, 3]]),
            ("b_before", [True, 2]), ("visible_ids", [1, 2]), ("mode", "stop"),
            ("stop_exit", 0), ("b_write_denied", 1), ("offline_missing", 9),
            ("started", '2026-12-15T00:00:00"><script>'), ("collector_success", [1, False, False, True]),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = copy.deepcopy(self.record)
                bad["experiments"][2]["runs"][1][field] = value
                scans.check(bad, self.pin)

    def test_different_host_or_isolation_needs_a_new_explanation(self):
        from handbook.scans import records as scans

        scans.check(self.record, self.pin)
        for field, value in [("isolation", "pause_b"), ("hosts", "1 x Ubuntu 24.04"),
                             ("runtime", "Podman 4.9.3"), ("runs", [])]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = copy.deepcopy(self.record)
                bad["experiments"][3][field] = value
                scans.check(bad, self.pin)
        for field in ("image", "source", "schema", "experiments"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                scans.check({**self.record, field: None}, self.pin)

    def test_duplicate_fields_must_not_mask_an_earlier_result(self):
        from handbook.scans import records as scans

        text = json.dumps(self.record)
        for name in ("image", "started", "b_after", "collector_exits"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                scans.read(text.replace(f'"{name}":', f'"{name}": null, "{name}":', 1), self.pin)
        self.assertEqual(scans.read(text, self.pin), self.record["experiments"])

    def test_keep_trial_dates_attached_to_their_recordings(self):
        from handbook.scans import records as scans

        runs = self.record["experiments"][2]["runs"]
        runs[0]["started"], runs[1]["started"] = runs[1]["started"], runs[0]["started"]
        with self.assertRaises(ValueError):
            scans.check(self.record, self.pin)

    def test_find_the_drill_without_knowing_its_title(self):
        self.assertIn(SITE + "scans.html", (ROOT / "docs/sitemap.xml").read_text())
        for lang, suffix, folder in [("ko", ".ko", "ko/"), ("en", "", "")]:
            for name in (f"README{suffix}.md", f"docs/seaweed{suffix}.md", f"docs/cases/{folder}weedduet.html"):
                self.assertIn(f"scans.html?lang={lang}", (ROOT / name).read_text(encoding="utf-8"))
            wiki = "Visual-drills-KO.md" if lang == "ko" else "Visual-drills.md"
            link = f"scans.html?lang={lang}&mode=stop&step=2"
            self.assertIn(link, (ROOT / "wiki" / wiki).read_text(encoding="utf-8"))
            self.assertIn(link.replace("&", "&amp;"), (ROOT / "docs/guide.html").read_text(encoding="utf-8"))
            contributor = (ROOT / "handbook" / f"README{suffix}.md").read_text(encoding="utf-8")
            self.assertIn(f"scans.html?lang={lang}", contributor)
            self.assertIn("tests/browser/scans.test.cjs", contributor)
            self.assertNotIn("START.ko.html", contributor)
            self.assertIn("START.html" if lang == "ko" else "START.en.html", contributor)
