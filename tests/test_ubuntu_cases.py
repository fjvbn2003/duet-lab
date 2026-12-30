"""The incident example and the later two-guest check have separate records."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree

from duet_lab import clients

ROOT = Path(__file__).resolve().parents[1]
LOCALES = {"ko": ROOT / "docs/cases/ko", "en": ROOT / "docs/cases"}


class UbuntuNotes(unittest.TestCase):
    def test_every_page_shows_a_second_observation_and_links_the_exact_reports(self):
        pins, trials = clients.selection()
        for language, folder in LOCALES.items():
            links = set()
            for name, pin in pins.items():
                page = (folder / (name + ".html")).read_text(encoding="utf-8")
                self.assertEqual(page.count('id="ubuntu"'), 1, name)
                section = page.split('id="ubuntu"', 1)[1].split("</section>", 1)[0]
                self.assertIn('href="#ubuntu"', page.split('id="ubuntu"', 1)[0])
                if name == "natsduet":
                    self.assertIn(f"/blob/{pin['commit']}/tests/integration.py#L100-L108", section)
                self.assertIn("Ubuntu", section)
                self.assertIn(trials[name]["observed_at"][:10], section)
                self.assertNotIn("blob/main/", section)
                self.assertNotIn("<script", section)
                picture = "<svg" + section.split("<svg", 1)[1].split("</svg>", 1)[0] + "</svg>"
                svg = ElementTree.fromstring(picture)
                self.assertEqual(svg.get("role"), "img")
                self.assertGreater(len(svg.get("aria-label", "")), 20)
                self.assertTrue(svg.findall("text"))
                self.assertNotIn("href=", picture)
                for record in pin["reports"]:
                    url = f"https://github.com/fjvbn2003/{name}/blob/{pin['commit']}/{record}"
                    self.assertEqual(section.count('href="' + url + '"'), 1)
                    links.add(url)
            self.assertEqual(len(links), 23, language)

    def test_unchanged_servers_can_disagree_with_the_offline_reference(self):
        from handbook.fieldnotes import partition_records

        gap, trial = partition_records()
        self.assertEqual(trial["verify"]["tree_sha256"], gap["client_tree_sha256"])
        self.assertEqual(trial["client"]["weedduet_commit"], gap["reproduction"]["source"])
        self.assertEqual(trial["read_while_cut"], {"a": 50, "b": 50})
        self.assertEqual(trial["read_after_rejoin"], {"a": 100, "b": 100})
        for folder in LOCALES.values():
            page = (folder / "weedduet.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('id="one-byte"'), 1)
            self.assertIn('href="#one-byte"', page)
            section = page.split('id="one-byte"', 1)[1].split("</section>", 1)[0]
            self.assertIn("tree_mismatch", section)
            self.assertIn("duet_collector_success", section)
            self.assertIn("a-1.txt", section)
            self.assertRegex(section, r"(목록|Tree) SHA-256")
            self.assertRegex(section, r"/weedduet/blob/[0-9a-f]{40}/test/results/ubuntu/partition-pair\.json")
            for key in ("approved", "negative"):
                ref = trial["references"][key]
                self.assertEqual((ref["files"], ref["bytes"]), (100, 282))
                self.assertIn(ref["tree_sha256"][:8], section)
                for result in trial["closed_tree_metrics"][key].values():
                    self.assertEqual(result["collector_success"], 1)
                    self.assertIs(result["tree_mismatch"], key == "negative")
            self.assertNotIn("<script", section)

    def test_midstream_gap_is_distinct_from_the_earlier_28_file_drill(self):
        for lang, folder in LOCALES.items():
            case = (folder / "weedduet.html").read_text()
            before, marker, lesson = case.partition('id="rejoin"')
            self.assertTrue(marker)
            self.assertIn('href="#rejoin"', before)
            self.assertIn("28", before)
            self.assertIn("<details>", lesson)
            self.assertIn("<summary>", lesson)
            self.assertIn("404", lesson)
            self.assertRegex(lesson, r"/weedduet/blob/[0-9a-f]{40}/test/results/partition-rejoin\.json")
            raw = "<svg" + lesson.split("<svg", 1)[1].split("</svg>", 1)[0] + "</svg>"
            svg = ElementTree.fromstring(raw)
            self.assertEqual(svg.get("role"), "img")
            cells = svg.findall("g")
            self.assertEqual([c.findtext("text") for c in cells], [str(i) for i in range(1, 51)])
            missing = [int(c.findtext("text")) for c in cells if c.find("path") is not None]
            self.assertEqual(missing, [28, *range(33, 51)])
            chapter = "Operations" + ("-KO" if lang == "ko" else "")
            body = (ROOT / "wiki" / (chapter + ".md")).read_text()
            for key in ("weedduet.html#rejoin", "mariaduet.html#ubuntu", "natsduet.html#ubuntu"):
                self.assertIn("cases/" + ("ko/" if lang == "ko" else "") + key, body)

    def test_changed_illustrated_record_requires_review(self):
        from handbook import fieldnotes

        pins, _ = clients.selection()
        notes = json.loads((ROOT / "handbook/fieldnotes.json").read_bytes())
        fieldnotes.validate(notes, pins)
        for case in ("no tool", "wrong hash", "no language", "partial graphic", "different marks", "blank"):
            with self.subTest(case=case):
                edited = deepcopy(notes)
                note = edited["weedduet"]
                if case == "no tool":
                    del edited["clickduet"]
                elif case == "wrong hash":
                    note["report_sha256"] = "0" * 64
                elif case == "no language":
                    del note["ko"]
                elif case == "partial graphic":
                    note["en"]["rows"][1].pop()
                elif case == "different marks":
                    note["ko"]["rows"][1][1] = "47.5"
                elif case == "blank":
                    note["en"]["action"] = "  "
                with self.assertRaises(ValueError):
                    fieldnotes.validate(edited, pins)

    def test_plain_text_is_escaped_in_both_the_drawing_and_caption(self):
        from handbook import fieldnotes

        notes = json.loads((ROOT / "handbook/fieldnotes.json").read_bytes())
        pins, trials = clients.selection()
        sample = notes["sqliteduet"]["ko"]
        sample["finding"] = '<script>alert("sample")</script>'
        sample["rows"][0][0] = 'A < B & C'
        html = fieldnotes.render("sqliteduet", "ko", notes["sqliteduet"], pins["sqliteduet"], trials["sqliteduet"])
        self.assertNotIn("<script", html)
        self.assertIn("A &lt; B &amp; C", html)
        self.assertIn("&lt;script&gt;", html)

    def test_bars_match_the_row_ids_and_payloads_in_the_selected_trials(self):
        from handbook import fieldnotes

        notes, _, observed = fieldnotes.load()
        facts = observed["sqliteduet"]["facts"]
        for language in LOCALES:
            with self.subTest(language=language):
                sqlite = notes["sqliteduet"][language]
                values = [int(r[1].replace(",", "")) for r in sqlite["rows"]]
                self.assertEqual(values, [facts["live_rows"], facts["restored_rows"]])
                self.assertIn(str(values[0] - values[1]), sqlite["action"])
                oci = notes["ociduet"][language]
                data, archive = [int(r[1].replace(",", "")) for r in oci["rows"]]
                self.assertIn(f"{archive - data:,}", oci["title"])
                self.assertEqual(notes["natsduet"][language]["rows"], [["A", "different"], ["B", "preserve"]])

    def test_the_backup_story_and_the_live_wal_transfer_have_separate_values(self):
        for path in LOCALES.values():
            html = (path / "sqliteduet.html").read_text(encoding="utf-8")
            lead, marker, other = html.partition('id="ubuntu"')
            self.assertTrue(marker)
            self.assertIn("43", lead)
            for value in ("1,505", "1,834", "329"):
                self.assertIn(value, other)
            pg = (path / "pgduet.html").read_text(encoding="utf-8").partition('id="ubuntu"')[2]
            self.assertIn("175", pg)
            self.assertIn("16.16", pg)
            self.assertIn("19.0", pg)
