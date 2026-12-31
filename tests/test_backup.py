"""Keep the three choices tied to the actual receipts, video and restored rows."""

import base64
import json
import re
import unittest
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path

from handbook import backup

ROOT = Path(__file__).resolve().parents[1]


class Reader(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = {}
        self.references = set()
        self.fragments = set()
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        self.tags.setdefault(tag, []).append(data)
        if 'id' in data:
            if data['id'] in self.fragments:
                raise ValueError(data['id'])
            self.fragments.add(data['id'])
        if data.get('href', '').startswith('#'):
            self.references.add(data['href'][1:])
        for attr in ('for', 'aria-controls', 'aria-labelledby', 'aria-describedby'):
            self.references.update(data.get(attr, '').split())


class ThreeCopies(unittest.TestCase):
    def test_missing_order_and_refused_copy_are_different(self):
        rows = backup.records()
        self.assertEqual([row.orders for row in rows], [[42], [42, 43], [42, 43]])
        self.assertEqual([row.receipt for row in rows], [True, False, True])
        self.assertEqual([row.restored for row in rows], [[42], None, [42, 43]])
        self.assertEqual([row.answer for row in rows], ["one", "refused", "both"])

    def test_review_text_if_new_measurements_change_the_answers(self):
        pair = json.loads((ROOT / 'examples/upgrade-rc2.json').read_bytes())
        stops = json.loads((ROOT / 'examples/sqlite-stop.json').read_bytes())
        for key, value in (
            ("receipt", True), ("restore", 0), ("orders", [42]), ("restored", []),
            ("check", "healthy"), ("same_file", False), ("restore", True), ("verify", 1.0),
        ):
            altered = deepcopy(stops)
            altered['stops'][1][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                backup.compare(pair, altered)
        for i in (0, 1, 2):
            altered = deepcopy(stops)
            altered['stops'].pop(i)
            with self.assertRaises(ValueError):
                backup.compare(pair, altered)
        pair["restores"][0]["restored"].append(43)
        with self.assertRaises(ValueError):
            backup.compare(pair, stops)

    def test_only_the_private_copy_disappeared(self):
        pair = json.loads((ROOT / 'examples/upgrade-rc2.json').read_bytes())
        observations = json.loads((ROOT / 'examples/sqlite-stop.json').read_bytes())
        for key, value in (("orders", None), ("work_image", [42, 43]), ("restore", 0),
                           ("receipt", True), ("same_file", True), ("verify", True)):
            altered = deepcopy(observations)
            altered["cleaned"][1][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                backup.compare(pair, altered)
        for lang in ("ko", "en"):
            content = backup.render().split(f'<article lang="{lang}"', 1)[1].split("</article>", 1)[0]
            for client in observations["clients"]:
                self.assertIn(client["commit"], content)
                self.assertIn(client["sha256"], content)
            self.assertIn("SIGKILL", content)

    def test_catch_new_order_sets_before_drawing_them(self):
        for rows in ([], [43], [42, 43, 44], [42.0, 43]):
            with self.subTest(restored=rows), self.assertRaises(ValueError):
                _ = backup.Copy([42, 43], True, rows).answer

    def test_script_free_paper_and_film_follow_the_same_record(self):
        page = backup.render()
        parsed = Reader(page)
        self.assertEqual([tag["lang"] for tag in parsed.tags["article"]], ["ko", "en"])
        self.assertEqual([tag["datetime"] for tag in parsed.tags["time"]],
                         ["PT0S", "PT6S", "PT12S", "PT19S", "PT27S"] * 2)
        self.assertEqual([tag.get("data-time") for tag in parsed.tags["button"] if "data-time" in tag],
                         ["15", "22", "15", "22"])
        self.assertEqual([tag["class"] for tag in parsed.tags["details"]].count("finding"), 6)
        self.assertEqual([tag.get("class") for tag in parsed.tags["section"]].count("explanation"), 6)
        for lang in ("ko", "en"):
            vtt = (ROOT / f"docs/clips/backup.{lang}.vtt").read_text(encoding="utf-8")
            for cue in vtt.strip().split("\n\n")[1:]:
                self.assertIn(cue.split("\n", 1)[1], page)
        for tag in parsed.tags["a"]:
            self.assertTrue(tag["href"].startswith(("#", "https://", "backup.html?lang=")))
            if tag["href"].startswith("https://github.com/"):
                self.assertEqual(tag["rel"], "noreferrer")
        self.assertNotIn("unsafe-inline", page)

    def test_saved_file_contains_both_original_clips_and_all_five_cues(self):
        page = backup.render()
        self.assertEqual(page.encode(), (ROOT / 'docs/backup.html').read_bytes())
        self.assertLess(len(page.encode()), 2_000_000)
        parsed = Reader(page)
        self.assertFalse(parsed.references - parsed.fragments)
        self.assertEqual(len(parsed.tags["video"]), 2)
        self.assertEqual(len(parsed.tags["track"]), 2)
        self.assertEqual(len(parsed.tags["script"]), 1)
        self.assertEqual(len(parsed.tags["main"]), 1)
        self.assertNotIn('autoplay', page)
        self.assertNotIn('localStorage', page)
        self.assertIn("media-src data:", page)
        self.assertIn("connect-src 'none'", page)
        for tag in parsed.tags["video"]:
            self.assertIn('playsinline', tag)
            self.assertIn('controls', tag)
            self.assertEqual(tag['preload'], 'none')
        for tracks, kind, mime in (('video', 'mp4', 'video/mp4'), ('track', 'vtt', 'text/vtt')):
            for lang in ('ko', 'en'):
                addr = (ROOT / f'docs/clips/backup.{lang}.{kind}').read_bytes()
                matches = [t for t in parsed.tags[tracks] if t.get('src') == (
                    f'data:{mime};base64,' + base64.b64encode(addr).decode('ascii')
                )]
                self.assertEqual(len(matches), 1)
                if tracks == 'track':
                    self.assertEqual(matches[0]['srclang'], lang)
                    self.assertEqual(matches[0]['kind'], 'captions')
                    self.assertEqual(addr.count(b' --> '), 5)
        self.assertEqual(sorted(re.findall(r'data-answer="([a-z]+)"', page)), sorted(["one", "refused", "both"] * 2))

    def test_preview_is_a_single_bilingual_sheet(self):
        page = backup.render()
        base = "https://fjvbn2003.github.io/duet-lab/backup."
        self.assertIn(f'<link rel="canonical" href="{base}html">', page)
        self.assertIn(f'<meta property="og:image" content="{base}png">', page)
        preview = (ROOT / "docs/backup.png").read_bytes()
        self.assertEqual(preview[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(int.from_bytes(preview[16:20], "big"), 1200)
        self.assertEqual(int.from_bytes(preview[20:24], "big"), 630)
        self.assertLess(len(preview), 240_000)

    def test_only_reviewed_bits_are_eligible_for_embedding(self):
        content = b"reviewed"
        stamp = sha256(content).hexdigest()
        with self.assertRaises(ValueError):
            backup.verified(content + b"!", stamp)
        with self.assertRaises(ValueError):
            backup.verified(content, '0' * 64)

    def test_can_find_the_exercise_from_the_repo_and_the_sqlite_case(self):
        for lang, suffix, path in [('ko', '.ko', 'ko/'), ('en', '', '')]:
            self.assertIn(f"backup.html?lang={lang}", (ROOT / f"README{suffix}.md").read_text(encoding="utf-8"))
            page = ROOT / f"docs/cases/{path}sqliteduet.html"
            self.assertIn(f"backup.html?lang={lang}", page.read_text(encoding="utf-8"))
