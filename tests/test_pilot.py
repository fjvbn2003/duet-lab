"""Test that a rehearsal worksheet is current, self-contained and keeps trial data local."""

import base64
import hashlib
import json
import re
import unittest
from html.parser import HTMLParser

from duet_lab import catalog
from handbook import pilot, sources

ROOT = sources.ROOT


class Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.policy = ""
        self.resources = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if attr.get("http-equiv") == "Content-Security-Policy":
            self.policy = attr["content"]
        if "src" in attr or "action" in attr or any(x.startswith("on") for x in attr):
            self.resources.append(tag)


class Worksheet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = sources.read(ROOT / "wiki")
        cls.html = (ROOT / "docs/pilot.html").read_text(encoding="utf-8")

    def test_same_events_as_both_wiki_editions(self):
        table = pilot.scenarios(self.pages)
        self.assertEqual(set(table), set(catalog.FIELDS))
        for name, pair in table.items():
            self.assertEqual(set(pair), {"en", "ko"})
            for lang, (event, hold) in pair.items():
                suffix = "-KO" if lang == "ko" else ""
                source = self.pages["Pilot" + suffix]
                self.assertIn(f"| `{name}` | {event} | {hold} |", source)
                route = "pilot.html?lang=" + lang
                self.assertIn(sources.SITE + route, source)
                readme = "README.ko.md" if suffix else "README.md"
                self.assertIn(sources.SITE + route, (ROOT / readme).read_text(encoding="utf-8"))
        self.assertEqual(self.html, pilot.render(self.pages))

    def test_missing_duplicate_unexpected_and_executable_cells_fail_closed(self):
        for lang in ("Pilot", "Pilot-KO"):
            line = next(x for x in self.pages[lang].splitlines() if x.startswith("| `gitduet`"))
            for bad in [
                "",
                line + "\n" + line,
                line.replace("gitduet", "unknown"),
                "| `gitduet` |  | Blank event |",
                "| `gitduet` | </script><script> | Broken |",
                "| `gitduet` | Direction \u2066 | Broken |",
                "| `gitduet` | Extra | Column | Error |",
            ]:
                with self.subTest(lang=lang, content=bad), self.assertRaises(ValueError):
                    pilot.render({**self.pages, lang: self.pages[lang].replace(line, bad)})

    def test_no_remote_resources_and_both_inline_hashes_are_reproducible(self):
        doc = Meta()
        doc.feed(self.html)
        self.assertFalse(doc.resources)
        rules = doc.policy.split("; ")
        for cap in ("default-src", "connect-src", "form-action", "base-uri"):
            self.assertIn(f"{cap} 'none'", rules)
        for tag in ("style", "script"):
            (payload,) = re.findall("<" + tag + ">(.*?)</" + tag + ">", self.html, re.S)
            digest = base64.b64encode(hashlib.sha256(payload.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", rules)
        self.assertNotRegex(
            self.html,
            r"localStorage|sessionStorage|indexedDB|\bfetch\(|innerHTML|document\.write|"
            r"sendBeacon|XMLHttpRequest|\.cookie\b|unsafe-inline|unsafe-eval",
        )

    def test_included_data_is_only_the_published_table(self):
        text, = re.findall(r'<script type="application/json" id="scenarios">(.+?)</script>', self.html)
        self.assertEqual(json.loads(text), pilot.scenarios(self.pages))
        self.assertNotIn("</", text)
        self.assertNotIn("{{", self.html)


if __name__ == "__main__":
    unittest.main()
