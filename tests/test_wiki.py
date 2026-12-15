"""Run the Markdown and offline guide checks without a renderer, network or Git."""

import json
import re
import tempfile
import unittest
from pathlib import Path

from handbook import sources

ROOT = Path(__file__).resolve().parents[1]


class Wiki(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = sources.read(ROOT / "wiki")
        cls.html = (ROOT / "docs/guide.html").read_text(encoding="utf-8")

    def test_complete_guide(self):
        pages = sources.validate(self.source)
        self.assertGreaterEqual(len(pages["en"]), 10)
        self.assertEqual(len(pages["ko"]), len(pages["en"]))
        self.assertIn(("Restore two orders", "First-restore"), pages["en"])
        self.assertIn(("주문 두 건 복원하기", "First-restore-KO"), pages["ko"])
        sources.check_render(self.source, self.html)

    def test_pilot_covers_each_recorded_tool_and_a_private_worksheet(self):
        tools = json.loads((ROOT / "examples/fieldwork.json").read_text(encoding="utf-8"))
        for suffix in ("", "-KO"):
            chapter = self.source["Pilot" + suffix]
            with self.subTest(language=suffix or "en"):
                rows = re.findall(r"^\| `([a-z0-9]+duet)` \|", chapter, re.M)
                self.assertCountEqual(rows, tools.keys())
                self.assertIn("/wiki/First-restore" + suffix + ")", chapter)
                self.assertIn("/wiki/Recovery-decisions" + suffix + ")", chapter)
                self.assertIn("/wiki/Client-rollout" + suffix + ")", chapter)
                forms = sources.BLOCK.findall(chapter)
                self.assertEqual([fmt for fmt, _ in forms], ["text"])
                for token in ("RPO", "RTO", "A", "B"):
                    self.assertIn(token, forms[0][1])
                self.assertIn("/issues)", chapter)
                self.assertIn("tryout.yml", self.source["Contributing" + suffix])
                self.assertIn("/tree/main/wiki)", self.source["Contributing" + suffix])
        self.assertTrue((ROOT / ".github/ISSUE_TEMPLATE/tryout.yml").is_file())

    def change(self, name, before, after):
        updated = dict(self.source)
        self.assertIn(before, updated[name])
        updated[name] = updated[name].replace(before, after, 1)
        return updated

    def test_reject_missing_duplicate_and_misdirected_pages(self):
        for key in ("Home", "_Footer", "_Sidebar", "First-restore-KO", "First-restore"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                sources.validate({k: v for k, v in self.source.items() if k != key})
        with self.assertRaises(ValueError):
            sources.validate(dict(self.source, Orphan="## Missing from the index\n"))
        for key, before, after in [
            ("_Sidebar", "/First-restore-KO)", "/Operations-KO)"),
            ("_Sidebar", "/First-restore)", '/First-restore")'),
            ("First-restore-KO", "## 주문 두 건", "## 제목 변경"),
            ("First-restore-KO", "wiki/First-restore)", "wiki/Operations)"),
            ("Home", "wiki/Operations)", "wiki/Ops)"),
            ("Home", "wiki/Operations)", "wiki/Verify-data)"),
            ("Contributing", "```sh", "```python"),
            ("Contributing", "python3 -B", "python3 -I"),
            ("Contributing", "```sh", "plain"),
            ("First-restore", "https://github.com/", "javascript:"),
            ("Home", "https://github.com/", "https://github.com@invalid.example/"),
            ("Home", "https://github.com/", "https://github.com:123/"),
            ("Home", "## 주문", "## <img onerror=bad()>주문"),
            ("Home", "## 주문", "## 주문\\u202e"),
        ]:
            with self.subTest(page=key, replacement=after), self.assertRaises(ValueError):
                sources.validate(self.change(key, before, after.replace("\\u202e", "\u202e")))

    def test_stale_guide_and_changed_commands_fail(self):
        changed = self.change("Home", "## 주문", "## 새 주문")
        self.assertNotEqual(sources.identity(changed), sources.identity(self.source))
        with self.assertRaises(ValueError):
            sources.check_render(changed, self.html)
        for before, after in [
            ("python3 -B duet-lab doctor", "python3 -B duet-lab apply"),
            ("<script>", '<script src="https://example.org/h.js">'),
            ("<script>", "<script> /*changed*/"),
            ("<style>", "<style> /*changed*/"),
            ("<body>", '<body onload="x()">'),
            ("<body>", '<body><img src="https://example.org/t.gif">'),
            ("<body>", '<body><a href="#Missing">Bad link</a>'),
            ("<body>", '<body><span id="Home-KO"></span>'),
        ]:
            self.assertIn(before, self.html)
            with self.subTest(replacement=after), self.assertRaises(ValueError):
                sources.check_render(self.source, self.html.replace(before, after, 1))

    def test_read_only_compare_requires_matching_sources(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td)
            for name, body in self.source.items():
                (target / (name + ".md")).write_bytes(body.encode("utf-8"))
            (target / ".git").mkdir()
            sources.compare(self.source, target)
            p = target / "Operations.md"
            p.write_bytes(b"changed\n")
            with self.assertRaisesRegex(ValueError, "Operations"):
                sources.compare(self.source, target)
            self.assertEqual(p.read_bytes(), b"changed\n")
            p.unlink()
            p.symlink_to(ROOT / "wiki/Operations.md")
            with self.assertRaises(ValueError):
                sources.compare(self.source, target)
            p.unlink()
            (target / "extra.md").write_bytes(b"new")
            with self.assertRaisesRegex(ValueError, "extra"):
                sources.compare(self.source, target)
