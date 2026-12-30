"""Keep the exported teaching clips and their actual decision scenes in sync."""

import hashlib
import json
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Scenes(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sha = {}

    def handle_starttag(self, tag, attrs):
        row = dict(attrs)
        if tag == "article":
            self.sha[row["id"]] = row.get("data-story")


class Animation(unittest.TestCase):
    def test_checked_clips_for_each_published_tool(self):
        parser = Scenes()
        page = (ROOT / "docs/flow.html").read_text()
        parser.feed(page)
        files = ROOT / "docs/animations"
        manifest = json.loads((ROOT / "handbook/animations.json").read_bytes())
        names = set(json.loads((ROOT / "clients.lock.json").read_bytes()))
        self.assertEqual(len(manifest), 2 * len(names))
        for tool in names:
            for lang, ext in (("ko", ".ko"), ("en", "")):
                filename = f"{tool}{ext}.gif"
                art = (files / filename).read_bytes()
                self.assertLess(len(art), 512 * 1024)
                self.assertEqual(art[:6], b"GIF89a")
                self.assertEqual(art[6:10], (960).to_bytes(2, "little") + (600).to_bytes(2, "little"))
                self.assertNotIn(b"NETSCAPE2.0", art, "Export a finite clip without looping.")
                self.assertEqual(art[-1:], b";")
                self.assertIn(f'href="animations/{filename}"', page)
                key = f"{lang}-{tool}"
                self.assertRegex(parser.sha[key], r"^[0-9a-f]{64}$")
                self.assertEqual(
                    manifest[filename]["story"],
                    parser.sha[key],
                    f"Review and render the four scenes for {filename}.",
                )
                self.assertEqual(manifest[filename]["sha256"], hashlib.sha256(art).hexdigest())
        self.assertEqual(set(manifest), {p.name for p in files.glob("*.gif")})
        preview = (files / "preview.png").read_bytes()
        self.assertTrue(preview.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(preview[16:24], (1280).to_bytes(4, "big") + (640).to_bytes(4, "big"))
        self.assertIn(
            'property="og:image" content="https://fjvbn2003.github.io/duet-lab/animations/preview.png"',
            page,
        )
