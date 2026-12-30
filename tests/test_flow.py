"""Keep the public recovery walkthroughs useful without a server or JavaScript."""

import copy
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as xml

from duet_lab.portable import ICON
from handbook import sources

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"
NAMES = set(json.loads((ROOT / "clients.lock.json").read_bytes()))
LANG = ("en", "ko")


class Inspect(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.attrs = []
        self.feed(source)

    def handle_starttag(self, name, attrs):
        self.attrs.append((name, dict(attrs)))


class RecoveryGuide(unittest.TestCase):
    def test_read_and_print_all_frames(self):
        page = (DOCS / "flow.html").read_text(encoding="utf-8")
        check = Inspect(page)
        ids = [a["id"] for _, a in check.attrs if "id" in a]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(len([x for x in ids if re.fullmatch(r"(ko|en)-[a-z0-9]+duet", x)]), 24)
        for lang in LANG:
            for name in NAMES:
                self.assertIn(f"{lang}-{name}", ids)
                self.assertIn(f"flow.html?tool={name}&amp;lang={lang}", page)
                case = DOCS / "cases" / ("ko" if lang == "ko" else "") / (name + ".html")
                self.assertIn(f"flow.html?tool={name}&amp;lang={lang}", case.read_text())
                self.assertIn(
                    f"flow.html?tool={name}&lang={lang}",
                    (ROOT / f"handbook/projects/{name}.md").read_text(),
                )
        self.assertEqual(page.count('class="frame"'), 2 * len(NAMES) * 4)
        for tag, attrs in check.attrs:
            self.assertNotIn(tag, {"iframe", "img", "embed", "base", "form", "object"})
            self.assertFalse({"style", "src", "srcset"} & attrs.keys())
            self.assertFalse(any(key.startswith("on") for key in attrs))
            if "href" in attrs:
                url = attrs["href"]
                if tag == "link" and attrs.get("rel") == "icon":
                    self.assertEqual(url, ICON)
                elif url.startswith("#"):
                    self.assertIn(url[1:], ids)
                elif url.startswith("https:"):
                    sources.link(url)
                else:
                    local = (DOCS / url.split("?")[0].split("#")[0]).resolve()
                    self.assertTrue(local.is_file() and DOCS in local.parents, url)
        for tag in ["script", "style"]:
            blocks = re.findall(f"<{tag}>(.*?)</{tag}>", page, re.DOTALL)
            self.assertEqual(len(blocks), 1)
            self.assertIn(sources.inline_hash(blocks[0]), page)
        self.assertIn("connect-src 'none'", page)
        self.assertNotRegex(
            page, r"(?i)\bfetch\s*\(|innerHTML\s*=|XMLHttpRequest|@import\b|\.sendBeacon\("
        )
        self.assertIn("prefers-reduced-motion", page)
        self.assertIn("@media print", page)
        self.assertIn("flow.html", (DOCS / "sitemap.xml").read_text())

    def test_reject_a_guess_at_the_outcome_or_transfer_direction(self):
        from handbook import flow

        for name, index, key, value in (
            ("etcdduet", 3, "b", "487"),
            ("etcdduet", 3, "flow", "match"),
            ("weedduet", 3, "flow", "send"),
            ("pgduet", 3, "a", "v1"),
            ("clickduet", 3, "b", "1"),
            ("natsduet", 3, "b", "1 2 3 5 6"),
            ("mariaduet", 1, "flow", "send"),
            ("valkeyduet", 0, "a", "80"),
            ("gitduet", 3, "b", "—"),
            ("s3duet", 1, "b", "1"),
            ("sqliteduet", 3, "b", "42"),
            ("ociduet", 3, "b", "D2"),
            ("couchduet", 3, "b", "0"),
        ):
            rows = flow.records()
            rows[name]["frames"][index][key] = value
            with self.subTest(tool=name, field=key), self.assertRaisesRegex(ValueError, name):
                flow.validate(rows)

    def test_enter_from_the_wiki_and_open_the_exact_step(self):
        pages = sources.read(ROOT / "wiki")
        for lang, suffix in (("en", ""), ("ko", "-KO")):
            page = pages["Visual-drills" + suffix]
            for tool in NAMES:
                link = sources.SITE + f"flow.html?tool={tool}&lang={lang}&step=3"
                self.assertIn(link, page)
                self.assertIn(link, (ROOT / f"README{'.ko' if suffix else ''}.md").read_text())
            self.assertIn("v0.1.0-rc.2", page)
            self.assertIn("/Visual-drills" + suffix + ")", pages["Home"])

    def test_regenerate_and_validate_records(self):
        from handbook import flow

        spec = flow.records()
        self.assertEqual(set(spec), NAMES)
        files = flow.render()
        self.assertEqual(len(files), 25)
        for name, data in files.items():
            self.assertEqual((DOCS / name).read_bytes(), data.encode())
        for field, value in (("icon", "unknown"), ("focus", -1), ("correct", True), ("correct", 2)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = copy.deepcopy(spec)
                bad["pgduet"][field] = value
                flow.validate(bad)
        for key in ("pgduet", "etcdduet", "sqliteduet"):
            bad = copy.deepcopy(spec)
            bad[key]["frames"][2]["b"] = "unexpected"
            with self.subTest(tool=key), self.assertRaises(ValueError):
                flow.validate(bad)
        bad = copy.deepcopy(spec)
        bad["mariaduet"]["frames"][1]["ko"] = []
        with self.assertRaises(ValueError):
            flow.validate(bad)
        bad = copy.deepcopy(spec)
        bad["ociduet"]["frames"][0]["en"][0] = "<script>bad</script>"
        with self.assertRaises(ValueError):
            flow.validate(bad)

    def test_guide_embeds_each_accessible_decision_without_a_network(self):
        guide = (DOCS / "guide.html").read_text()
        for tool in NAMES:
            for lang in LANG:
                slug = tool + ("-KO" if lang == "ko" else "")
                data = (
                    DOCS / "diagrams" / (tool + (".ko" if lang == "ko" else "") + ".svg")
                ).read_text()
                self.assertIn(
                    data.strip()
                    .replace("title description", f"{slug}-title {slug}-description")
                    .replace('id="title"', f'id="{slug}-title"')
                    .replace('id="description"', f'id="{slug}-description"'),
                    guide,
                )

    def test_static_art_is_accessible_and_standalone(self):
        for tool in NAMES:
            for lang in LANG:
                fig = DOCS / "diagrams" / (tool + (".ko" if lang == "ko" else "") + ".svg")
                root = xml.fromstring(fig.read_bytes())
                self.assertEqual(root.attrib["role"], "img")
                self.assertEqual(root.attrib["lang"], lang)
                self.assertEqual(root.attrib["aria-labelledby"], "title description")
                ids = {x.get("id"): x.text for x in root.iter() if x.get("id")}
                self.assertGreater(len(ids["title"]), 5)
                self.assertGreater(len(ids["description"]), 18)
                self.assertLess(fig.stat().st_size, 20000)
                for x in root.iter():
                    self.assertNotIn(
                        x.tag.split("}")[-1], ("script", "image", "foreignObject", "animate")
                    )
                    self.assertFalse(any(k.startswith("on") or k.endswith("href") for k in x.attrib))


if __name__ == "__main__":
    unittest.main()
