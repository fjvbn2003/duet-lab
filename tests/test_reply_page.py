"""All three lookups should work offline and each one must come from t06."""

import hashlib
import json
import unittest

from duet_lab import clients
from duet_lab.arena import LabError
from handbook import reply
from handbook.sources import ROOT, SITE


class LostReply(unittest.TestCase):
    def test_all_three_runs_are_readable_without_scripts(self):
        page = reply.render()
        self.assertEqual((ROOT / "docs/reply.html").read_text(encoding="utf-8"), page)
        self.assertIn(f'<link rel="canonical" href="{SITE}reply.html">', page)
        self.assertIn("connect-src 'none'", page)
        self.assertNotIn("<script src=", page)
        self.assertNotIn("http://localhost", page)
        for lang in ("ko", "en"):
            for run, key, value in ((1, 166, 0), (2, 169, 1), (3, 173, 0)):
                self.assertEqual(page.count(f'id="trial-{lang}-{run}"'), 1)
                self.assertIn(f'id="result-{lang}-{run}" data-key="{key}" data-count="{value}"', page)
            self.assertIn(f'xa.html?lang={lang}', page)
            self.assertIn(f'receipts.html?lang={lang}', page)

    def test_reviewed_evidence_only(self):
        locked = clients.selection()[0]["mariaduet"]
        raw = (ROOT / "handbook/reply.json").read_bytes()
        self.assertEqual(locked["reports"][reply.REPORT], hashlib.sha256(raw).hexdigest())
        person = reply.record(raw, locked)
        self.assertEqual(person["runs"][1]["last_reply"], 168)
        with self.assertRaises(ValueError):
            reply.record(raw + b" ", locked)
        with self.assertRaises(LabError):
            reply.record(raw, dict(locked, files={"bin/mariaduet": "f" * 64}))
        # A valid, newly pinned run can still contradict the specific published text.
        person["runs"].reverse()
        raw = json.dumps(person).encode()
        changed = dict(locked, reports={reply.REPORT: hashlib.sha256(raw).hexdigest()})
        with self.assertRaises(ValueError):
            reply.record(raw, changed)

    def test_code_and_evidence_links_are_pinned(self):
        page = reply.render()
        base = "https://github.com/fjvbn2003/mariaduet/blob/" + clients.selection()[0]["mariaduet"]["commit"] + "/"
        for path in ("test/scenarios.sh", reply.REPORT, "docs/reply.ko.md", "docs/reply.md"):
            self.assertIn('href="' + base + path + '"', page)
        self.assertNotIn("/blob/main/", page)

    def test_readers_can_get_back_to_the_numbers(self):
        page = reply.render()
        for lang, suffix, code in (("ko", ".ko", "-KO"), ("en", "", "")):
            preview = f"docs/reply.{lang}.png"
            data = (ROOT / preview).read_bytes()
            self.assertLess(len(data), 250000)
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual([int.from_bytes(data[i:i + 4], "big") for i in [16, 20]], [1200, 630])
            slug = SITE + "reply.html?lang=" + lang
            readme = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
            self.assertIn(f"]({preview})]({slug})", readme)
            for file in ("Operations", "Verify-data"):
                self.assertIn(slug, (ROOT / "wiki" / f"{file}{code}.md").read_text(encoding="utf-8"))
            self.assertIn(slug, (ROOT / "handbook" / f"README{suffix}.md").read_text(encoding="utf-8"))
            for name in ("xa", "receipts"):
                self.assertIn(f"reply.html?lang={lang}", (ROOT / f"docs/{name}.html").read_text(encoding="utf-8"))
        self.assertIn(SITE + "reply.en.png", page)
        self.assertIn(SITE + "reply.html", (ROOT / "docs/sitemap.xml").read_text(encoding="utf-8"))
