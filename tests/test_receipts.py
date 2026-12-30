"""The browser should tell exactly the same story as the CLI, including a double omission."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from handbook import receipts, sources

ROOT = Path(__file__).resolve().parents[1]


class Receipts(unittest.TestCase):
    def test_both_copies_can_miss_the_same_acknowledgement(self):
        sample = subprocess.check_output(
            [sys.executable, "-B", "examples/acknowledgements.py"], cwd=ROOT, text=True, timeout=60
        )
        report = json.JSONDecoder().raw_decode(sample)[0]
        counts, lines = receipts.observe()
        self.assertEqual(counts, {k: report[k] for k in counts})
        self.assertEqual(counts["exceptions"], 3)
        self.assertEqual(counts["nodes_disagree"], 2)
        self.assertEqual(lines[1].split(), ["r-003", "ack", "missing", "missing", "equal"])
        self.assertIn("\n".join(lines) + "\n", sample)
        for row in lines[1:]:
            self.assertEqual(receipts.render().count(row), 2)

    def test_fail_the_build_if_the_example_outgrows_its_explanation(self):
        changed = receipts.incident()
        changed["a"][1].insert(2, ("r-003", b"charge-3"))
        with patch.object(receipts, "incident", return_value=changed):
            with self.assertRaisesRegex(ValueError, "receipt"):
                receipts.render()

    def test_page_is_current_and_both_languages_have_a_static_reading(self):
        page = (ROOT / "docs/receipts.html").read_text(encoding="utf-8")
        self.assertEqual(page, receipts.render())
        self.assertEqual(page.count("<article "), 2)
        self.assertEqual(page.count("<table"), 2)
        self.assertIn("r-003은 어디에", page)
        self.assertIn("Where is r-003", page)
        self.assertIn('rel="canonical" href="' + sources.SITE + 'receipts.html"', page)
        for lang in ("en", "ko"):
            self.assertIn('href="guide.html?lang=' + lang + '#Verify-data', page)
        for s in ("fetch(", "innerHTML", "localStorage", "setInterval", "<iframe"):
            self.assertNotIn(s, page)

    def test_printed_diagram_is_standalone_and_shows_just_one_missing_id(self):
        from xml.etree import ElementTree

        for lang in ("en", "ko"):
            target = f"receipts.{lang}.svg"
            svg = receipts.diagram(lang)
            tree = ElementTree.fromstring(svg)
            self.assertEqual(tree.attrib["role"], "img")
            self.assertNotIn("href=", svg)
            self.assertNotIn("<script", svg)
            self.assertEqual(svg, (ROOT / "docs" / target).read_text(encoding="utf-8"))
            text = [e.text for e in tree.iter("{http://www.w3.org/2000/svg}text")]
            self.assertIn("r-003", text)
            self.assertIn("charge-3", text)
            self.assertEqual(text.count("missing"), 2)
            self.assertEqual(text.count("equal"), 1)
            ext = ".ko" if lang == "ko" else ""
            doc = (ROOT / f"docs/reconciliation{ext}.md").read_text(encoding="utf-8")
            self.assertIn("](" + target + ")", doc)
