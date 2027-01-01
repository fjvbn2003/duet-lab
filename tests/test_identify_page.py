"""Keep the public file exercise tied to the CLI's full digests."""

import unittest
from pathlib import Path

from duet_lab import identify
from handbook import client_files


ROOT = Path(__file__).resolve().parents[1]


class ClientFiles(unittest.TestCase):
    def test_every_program_has_all_its_matching_labels(self):
        index = client_files.programs()
        rows = identify.references()
        for label, pins in rows.items():
            for tool, pin in pins.items():
                digest = pin["files"]["bin/" + tool]
                item = index[digest]
                self.assertEqual(item["tool"], tool)
                self.assertEqual(item["refs"][label], pin["commit"])
                self.assertIs(item["warn"], tool == "s3duet" and label in {"rc1", "rc2"})
        self.assertEqual(sum(len(row["refs"]) for row in index.values()), 4 * 12)

    def test_only_the_probe_is_left_in_the_second_step(self):
        before, middle, clean = client_files.steps()
        self.assertIn("lab", before["matches"])
        self.assertEqual(middle["matches"], [])
        self.assertEqual(middle["tools"]["pgduet"]["differences"]["rc2"], ["lib/serve.py"])
        self.assertEqual(clean["matches"], ["rc1", "rc2"])
        self.assertIsNone(clean["tools"]["pgduet"]["files"]["lib/serve.py"])

    def test_the_page_and_wiki_show_the_same_files(self):
        html = client_files.render()
        self.assertEqual(html, (ROOT / "docs/identify.html").read_text(encoding="utf-8"))
        self.assertIn("connect-src 'none'", html)
        for digest in client_files.programs():
            self.assertIn(digest, html)
        for lang in ("en", "ko"):
            poster = client_files.diagram(lang)
            self.assertEqual(poster, (ROOT / f"docs/identify.{lang}.svg").read_text(encoding="utf-8"))
            for row in client_files.steps():
                for path, value in row["tools"]["pgduet"]["files"].items():
                    self.assertIn(path, html)
                    self.assertIn(path, poster)
                    if value:
                        self.assertIn(value[:8], html)
                        self.assertIn(value[:8], poster)
