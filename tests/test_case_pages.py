"""Check the shareable case pages with only Python's standard library."""

import hashlib
import json
import re
import struct
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from handbook import cases, sources

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SITE = sources.SITE
TOOLS = tuple(json.loads((ROOT / "examples/fieldwork.json").read_bytes()))
LOCALES = {"en": "cases/", "ko": "cases/ko/"}
DEMOS = (
    "",
    "recovery.html",
    "orders.html",
    "tools.html",
    "guide.html",
    "flow.html",
    "route.html",
    "xa.html",
    "receipts.html",
    "backup.html",
    "reply.html",
    "shift.html",
    "scans.html",
    "manual.html",
    "pilot.html",
    "download.html",
    "identify.html",
    "order-43.html",
    "compare.html",
)


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.tags = {}
        self.meta = {}
        self.local = set()
        self.html = path.read_text(encoding="utf-8")
        self.feed(self.html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if len(a) != len(attrs) or any(
            k.startswith("on") or k in ("style", "src", "srcset") for k in a
        ):
            raise ValueError(tag)
        self.tags.setdefault(tag, []).append(a)
        if tag == "meta" and "content" in a:
            key = a.get("name") or a.get("property") or a.get("http-equiv")
            if key in self.meta:
                raise ValueError(key)
            self.meta[key] = a["content"]
        if tag != "a":
            return
        url = a["href"]
        if url.startswith("https://"):
            sources.link(url)
            return
        parts = urlsplit(url)
        if parts.scheme or parts.netloc or parts.path.startswith("/") or "\\" in url:
            raise ValueError("Expected relative links for offline navigation")
        file = (self.path.parent / parts.path).resolve() if parts.path else self.path
        if DOCS not in file.parents or file.suffix != ".html" or not file.is_file():
            raise ValueError("Missing internal link " + url)
        self.local.add(file.relative_to(DOCS).as_posix())


class CasePages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.homes = sources.projects()
        cls.cases = sources.project_chapters(cls.homes, sources.read(ROOT / "wiki"))

    def test_inconsistent_comparisons_are_rejected(self):
        raw = (ROOT / "handbook/observations.json").read_text(encoding="utf-8")
        original = cases.parse_cards(raw)
        for corrupt in [
            lambda d: d.pop("s3duet"),
            lambda d: d["pgduet"].pop("ko"),
            lambda d: d["valkeyduet"]["en"][1].pop(),
            lambda d: d["natsduet"]["en"].append(["Unknown mirror", "present"]),
            lambda d: d["weedduet"]["en"][1].__setitem__(1, "71"),
            lambda d: d["clickduet"]["ko"][2].__setitem__(1, "1, 2"),
            lambda d: d["gitduet"]["ko"][1].__setitem__(1, "\\u2066"),
        ]:
            data = json.loads(raw)
            corrupt(data)
            self.assertNotEqual(original, data)
            with self.assertRaises(ValueError):
                cases.parse_cards(json.dumps(data))

    def test_reader_questions_between_the_story_and_the_evidence(self):
        edition = cases.Edition("en", lambda text: text)
        self.assertEqual(edition.questions([], "pgduet"), "")
        sample = edition.questions(
            ["### First?", "One", "Two", "### And then?", "Three"], "pgduet"
        )
        self.assertIn("<details><summary>First?</summary><p>One</p><p>Two</p></details>", sample)
        self.assertIn("<summary>And then?</summary><p>Three</p>", sample)
        for entries in (["### Empty"], ["### A", "### B", "b"], ["no question"],
                        ["### A", "answer", "## Title"], ["### ", "answer"]):
            with self.assertRaises(ValueError):
                edition.questions(entries, "pgduet")

    def test_repository_wiki_followups_are_also_in_the_offline_cases(self):
        for lang, folder in LOCALES.items():
            for name, count in (("pgduet", 1), ("mariaduet", 2)):
                page = (DOCS / folder / (name + ".html")).read_text(encoding="utf-8")
                suffix = "-KO" if lang == "ko" else ""
                headings = re.findall(r"^### (.+)$", self.cases[name + suffix][1], re.MULTILINE)
                self.assertEqual(len(headings), count)
                for heading in headings:
                    self.assertIn(f"<summary>{heading}</summary>", page)
                if name == "mariaduet":
                    anchors = Page(DOCS / folder / (name + ".html")).tags["a"]
                    screen = [a["href"] for a in anchors if "data-paper" not in a]
                    paper = [a["href"] for a in anchors if "data-paper" in a]
                    for demo in ("xa", "reply"):
                        path = demo + ".html?lang=" + lang
                        self.assertIn("../" * folder.count("/") + path, screen)
                        self.assertFalse(any(href.startswith(SITE + demo + ".html") for href in screen))
                        self.assertIn(SITE + path, paper)

    def test_every_printed_case_link_matches_its_offline_destination(self):
        for folder in LOCALES.values():
            for tool in (*TOOLS, "index"):
                name = folder + tool + ".html"
                anchors = Page(DOCS / name).tags["a"]
                shown = [
                    urljoin(SITE + name, a["href"]) for a in anchors
                    if not a["href"].startswith(("https:", "#"))
                    and a.get("class") not in ("language", "library", "primary")
                ]
                printed = [a["href"] for a in anchors if "data-paper" in a]
                self.assertTrue(shown, name)
                self.assertEqual(printed, shown, name)
        for bad in ('<a href="../../../outside.html">x</a>', '<a href="x.html"><b id="a">x</b></a>'):
            with self.assertRaises(ValueError):
                cases.print_links(bad, SITE + "cases/index.html")

    def test_publication_rejects_linked_directories_and_stale_output(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(cases, "ROOT", Path(folder).resolve()),
        ):
            root = cases.ROOT
            outside = root / "elsewhere"
            outside.mkdir()
            (root / "docs").mkdir()
            node = root / "docs/cases"
            node.symlink_to(outside, target_is_directory=True)
            files = {"cases/index.html": "page", "sitemap.xml": "inventory"}
            with self.assertRaises(ValueError):
                cases.publish(files, write=True)
            self.assertEqual(list(outside.iterdir()), [])
            node.unlink()
            cases.publish(files, write=True)
            cases.publish(files, write=False)
            (node / "index.html").write_bytes(b"different")
            with self.assertRaises(ValueError):
                cases.publish(files, write=False)
            self.assertEqual((node / "index.html").read_bytes(), b"different")
            with self.assertRaises(ValueError):
                cases.publish({"../outside.html": "unsafe"}, write=True)
            with self.assertRaises(ValueError):
                cases.publish({str(root / "outside.html"): "absolute"}, write=True)
            self.assertFalse((root / "outside.html").exists())

    def test_public_inventory_canonical_language_and_local_navigation(self):
        pages = set()
        titles = set()
        for lang, folder in LOCALES.items():
            for tool in (*TOOLS, "index"):
                name = folder + tool + ".html"
                with self.subTest(name=name):
                    page = Page(DOCS / name)
                    slug = folder if tool == "index" else name
                    pages.add(SITE + slug)
                    self.assertEqual(page.tags["html"], [{"lang": lang}])
                    self.assertEqual(len(page.tags["h1"]), 1)
                    self.assertEqual(len(page.tags["main"]), 1)
                    self.assertFalse(
                        {"iframe", "form", "script", "object", "embed", "base", "img"}
                        & page.tags.keys()
                    )
                    self.assertEqual(len(page.tags["style"]), 1)
                    style = re.findall(r"<style>(.*?)</style>", page.html, re.DOTALL)[0]
                    self.assertNotRegex(style, r"@import|url\s*\(")
                    self.assertIn("default-src 'none'", page.meta["Content-Security-Policy"])
                    self.assertIn(sources.inline_hash(style), page.meta["Content-Security-Policy"])
                    self.assertEqual(page.meta["og:url"], SITE + slug)
                    self.assertEqual(page.meta["twitter:card"], "summary_large_image")
                    self.assertTrue(20 <= len(page.meta["description"]) <= 240)
                    self.assertEqual(page.meta["og:description"], page.meta["description"])
                    self.assertNotIn(page.meta["og:title"], titles)
                    titles.add(page.meta["og:title"])
                    links = page.tags["link"]
                    self.assertEqual(
                        [x["href"] for x in links if x["rel"] == "canonical"], [SITE + slug]
                    )
                    editions = {x["hreflang"]: x["href"] for x in links if x["rel"] == "alternate"}
                    alternates = {
                        l: SITE + f + ("" if tool == "index" else tool + ".html")
                        for l, f in LOCALES.items()
                    }
                    self.assertEqual(editions, {**alternates, "x-default": alternates["en"]})
                    other = LOCALES["ko" if lang == "en" else "en"]
                    self.assertIn(other + tool + ".html", page.local)
                    if tool == "index":
                        self.assertTrue({folder + t + ".html" for t in TOOLS} <= page.local)
                    else:
                        self.assertIn(folder + "index.html", page.local)
                        self.assertTrue({"guide.html", "compare.html", "tools.html"} <= page.local)
                        self.assertIn('href="' + sources.OWNER + "/" + tool + '/wiki"', page.html)
                        self.assertIn(
                            self.cases[tool + ("-KO" if lang == "ko" else "")][0],
                            page.meta["og:title"],
                        )
                        self.assertIn(sources.identity({tool: self.homes[tool]}), page.html)
        self.assertEqual(len(pages), 2 * (len(TOOLS) + 1))

    def test_sitemap_covers_all_html_routes_once(self):
        tree = ElementTree.parse(DOCS / "sitemap.xml")
        ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
        self.assertEqual(tree.getroot().tag, ns + "urlset")
        urls = [row.text for row in tree.iter(ns + "loc")]
        self.assertCountEqual(
            urls,
            [
                SITE + path.relative_to(DOCS).as_posix().removesuffix("index.html")
                for path in DOCS.rglob("*.html")
            ],
        )
        self.assertEqual(len(urls), len(DEMOS) + 2 * (len(TOOLS) + 1))
        self.assertIn(SITE + "pilot.html", urls)
        self.assertIn(SITE + "download.html", urls)

    def test_text_below_the_preview_does_not_need_chrome(self):
        page = Page(DOCS / "cases/gitduet.html")
        fingerprint = sources.preview_digest(page.html)
        change = page.html.replace("When to stop", "What to check before updating")
        self.assertNotEqual(page.html, change)
        self.assertEqual(sources.preview_digest(change), fingerprint)
        for old, new in [
            ("<h1>", "<h1>Updated "),
            ("<style>", "<style>h1{color:red}"),
            ("<dd>Kept", "<dd>Lost"),
        ]:
            self.assertIn(old, page.html)
            self.assertNotEqual(sources.preview_digest(page.html.replace(old, new)), fingerprint)
        for bad in ["<style>", "</figure>"]:
            with self.assertRaises(ValueError):
                sources.preview_digest(page.html.replace(bad, ""))

    def test_public_case_matches_the_observation_in_both_languages(self):
        data = json.loads((ROOT / "handbook/observations.json").read_bytes())
        for lang, prefix in LOCALES.items():
            for tool, row in data.items():
                p = Page(DOCS / (prefix + tool + ".html"))
                for label, value in row[lang][1:]:
                    self.assertIn("<dt>" + label + "</dt><dd>" + value + "</dd>", p.html)
                if tool == "sqliteduet":
                    self.assertIn("First-restore" + ("-KO" if lang == "ko" else ""), p.html)
                else:
                    self.assertRegex(
                        p.html,
                        r'class="proof" href="https://github.com/fjvbn2003/[a-z0-9-]+/blob/[0-9a-f]{40}/',
                    )
                for name in ("tools", "compare"):
                    url = name + ".html?tool=" + tool + "&amp;lang=" + lang
                    self.assertIn(url, p.html)
        self.assertEqual(set(TOOLS), set(data))

    def test_local_preview_headers_and_fingerprints(self):
        images = json.loads((ROOT / "handbook/previews.json").read_bytes())
        expected = set()
        for lang, folder in LOCALES.items():
            for tool in (*TOOLS, "index"):
                name = folder + tool + ".html"
                page = Page(DOCS / name)
                image = "cases/previews/" + tool + "-" + lang + ".png"
                self.assertEqual(page.meta["og:image"], SITE + image)
                self.assertEqual(page.meta["og:image:width"], "1280")
                self.assertEqual(page.meta["og:image:height"], "640")
                self.assertTrue(page.meta["og:image:alt"])
                raw = (DOCS / image).read_bytes()
                self.assertLess(len(raw), 512000)
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", raw[16:24]), (1280, 640))
                self.assertEqual(images[image]["png"], hashlib.sha256(raw).hexdigest())
                cover = sources.preview_digest(page.html)
                self.assertEqual(page.meta["preview-sha256"], cover)
                self.assertEqual(
                    images[image]["cover"], cover, "Run node tests/browser/previews.cjs"
                )
                expected.add(image)
        self.assertEqual(set(images), expected)
        self.assertCountEqual(
            [i.relative_to(DOCS).as_posix() for i in (DOCS / "cases/previews").iterdir()], expected
        )
