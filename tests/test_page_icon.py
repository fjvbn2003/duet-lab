"""A browser tab should never need to request an icon from the site root."""
import base64
import hashlib
import re
import unittest
from html.parser import HTMLParser

from duet_lab import portable
from handbook import sources


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.icons = []
        self.rules = []
        self.attributes = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.attributes.extend((tag, k) for k in a if k.startswith("on") or k in {"style", "srcdoc"})
        if tag == "link" and a["rel"] == "icon":
            self.icons.append(a["href"])
        if tag == "meta" and a.get("http-equiv") == "Content-Security-Policy":
            self.rules.extend(rule.strip() for rule in a["content"].split(";"))


class OfflinePages(unittest.TestCase):
    def test_finish_the_code_before_inserting_data(self):
        template = "@@HEAD@@<style>main { display: block; }</style><script>init()</script>"
        built = portable.prepare(template)
        self.assertIn(portable.inline_hash("init()"), built)
        for invalid in (
            template.replace("@@HEAD@@", ""), template + "@@HEAD@@",
            template.replace("init()", "@@OBSERVATIONS@@"), template + "<script>more()</script>",
            template.replace("display", "@@STYLE@@"), template + "<style>main { display: none }</style>",
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                portable.prepare(invalid)
        with self.assertRaises(ValueError):
            portable.prepare(template, interactive=False)

    def test_every_page_carries_the_same_embedded_mark(self):
        root = sources.ROOT / "docs"
        pages = list(root.rglob("*.html"))
        self.assertIn(root / "route.html", pages)
        self.assertIn(root / "cases/ko/index.html", pages)
        for path in pages:
            with self.subTest(page=str(path.relative_to(root))):
                reader = Page()
                reader.feed(path.read_text(encoding="utf-8").split("</head>", 1)[0])
                self.assertEqual(len(reader.icons), 1)
                self.assertTrue(reader.icons[0].startswith("data:image/svg+xml,"))
                self.assertEqual(
                    hashlib.sha256(reader.icons[0].encode("ascii")).hexdigest(),
                    "fdf6fea18a56524b449a750e13ffdccbb7ba8cc8369b7c02ddddeb2560d94b9c",
                )
                self.assertIn("default-src 'none'", reader.rules)
                self.assertEqual([r for r in reader.rules if r.startswith("img-src ")], ["img-src data:"])

    def test_only_the_embedded_code_and_styles_are_authorized(self):
        root = sources.ROOT / "docs"
        for path in root.rglob("*.html"):
            with self.subTest(page=str(path.relative_to(root))):
                doc = path.read_text(encoding="utf-8")
                reader = Page()
                reader.feed(doc)
                self.assertEqual(reader.attributes, [])
                self.assertNotIn("unsafe-inline", doc)
                self.assertNotIn("unsafe-eval", doc)
                for rule in ("connect-src", "object-src", "frame-src", "form-action", "base-uri"):
                    self.assertIn(f"{rule} 'none'", reader.rules)
                for name in ["style", "script"]:
                    parts = re.findall(f"<{name}>(.*?)</{name}>", doc, re.DOTALL)
                    if name == "style":
                        self.assertEqual(len(parts), 1)
                    self.assertLessEqual(len(parts), 1)
                    if parts:
                        digest = base64.b64encode(hashlib.sha256(parts[0].encode("utf-8")).digest()).decode()
                        want = f"{name}-src 'sha256-{digest}'"
                    else:
                        want = f"{name}-src 'none'"
                    self.assertEqual([r for r in reader.rules if r.startswith(name + "-src ")], [want])

    def test_guide_rejects_missing_duplicate_and_substituted_icons(self):
        pages = sources.read(sources.ROOT / "wiki")
        guide = (sources.ROOT / "docs/guide.html").read_text(encoding="utf-8")
        icon, = re.findall(r'<link rel="icon" [^>]+>', guide)
        for replacement in ("", icon + icon, '<link rel="icon" href="https://example.org/favicon.ico">',
                            '<link rel="icon" href="data:text/html,other">'):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, "icon"):
                sources.check_render(pages, guide.replace(icon, replacement))


if __name__ == "__main__":
    unittest.main()
