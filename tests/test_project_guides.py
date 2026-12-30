"""Check the tool Wikis and their connections in both editions without Git or a network."""

import json
import tempfile
import unittest
from pathlib import Path

from handbook import sources

ROOT = Path(__file__).resolve().parents[1]


class ProjectGuides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = sources.read(ROOT / "wiki")
        cls.tools = set(json.loads((ROOT / "examples/fieldwork.json").read_bytes()))
        cls.html = (ROOT / "docs/guide.html").read_text(encoding="utf-8")

    def test_korean_heading_keeps_the_original_destination(self):
        base = "https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.ko.md"
        escaped = base + "#%EC%95%B1-%EC%8A%B9%EC%9D%B8"
        self.assertEqual(sources.local_target(base + "#앱-승인", "-KO"), escaped)
        self.assertEqual(sources.local_target(escaped, "-KO"), escaped)
        self.assertEqual(sources.local_target(base + "#앱-%2F", "-KO"), base + "#%EC%95%B1-%2F")
        self.assertNotEqual(sources.local_target(base + "#앱", "-KO"), base + "#%EC%95%B0")
        self.assertEqual(sources.local_target(base + "#a/b?c", ""), base + "#a/b?c")
        for phrase in ("Which order is missing?", "빠진 주문은 몇 번일까요?",
                       "B is open. Why does it still return 503?", "B가 열렸는데 왜 503일까요?"):
            self.assertIn(phrase, self.html)

    def test_index_reaches_each_tool_in_both_languages(self):
        for tool in self.tools:
            link = "https://github.com/fjvbn2003/" + tool + "/wiki"
            for suffix in ("", "-KO"):
                with self.subTest(tool=tool, language=suffix):
                    self.assertIn("](" + link + ")", self.pages["Choose-a-tool" + suffix])
                    self.assertIn('href="#' + tool + suffix + '"', self.html)
                    self.assertIn('id="' + tool + suffix + '"', self.html)
                    self.assertIn('href="#Pilot' + suffix + '"', self.html)
            self.assertEqual(self.html.count('data-source="' + link + '"'), 2)
        sources.check_render(self.pages, self.html)

    def test_reviewed_text_matches_each_project_wiki(self):
        originals = sources.projects()
        self.assertEqual(set(originals), self.tools)
        with tempfile.TemporaryDirectory() as folder:
            copies = Path(folder)
            for tool, content in originals.items():
                path = copies / tool
                path.mkdir()
                (path / ".git").mkdir()
                # GitHub's web editor can omit the final line ending.
                (path / "Home.md").write_bytes(content.removesuffix("\n").encode())
            sources.compare_projects(originals, copies)
            page = copies / "gitduet" / "Home.md"
            page.write_bytes(b"changed remotely\n")
            with self.assertRaisesRegex(ValueError, "gitduet"):
                sources.compare_projects(originals, copies)
            self.assertEqual(page.read_bytes(), b"changed remotely\n")
            page.unlink()
            page.symlink_to(ROOT / "handbook/projects/gitduet.md")
            with self.assertRaises(ValueError):
                sources.compare_projects(originals, copies)

    def test_broken_translation_link_and_unexpected_markup_are_refused(self):
        originals = sources.projects()
        original = originals["gitduet"]
        for text in [
            original.replace("\n---\n", "\n"),
            original.replace("gitduet/blob/main/README", "pgduet/blob/main/README"),
            original.replace("tool=gitduet&lang=ko", "tool=pgduet&lang=ko"),
            original.replace("https://", "javascript:", 1),
            original.replace(
                "https://github.com/", "https://example.org/?ref=https://github.com/", 1
            ),
            original.replace("https://fjvbn2003.github.io/", "https://example.org/", 1),
            original.replace("?lang=ko#Pilot-KO", "?lang=en#Pilot"),
            original.replace("wiki/Engine-versions-KO", "wiki/Engine-versions"),
            original.replace("## ", "## <img src=x>", 1),
            original.replace("diagrams/gitduet.svg", "diagrams/pgduet.svg"),
            original.replace("diagrams/gitduet.ko.svg", "diagrams/gitduet.svg"),
            original.replace("animations/gitduet.ko.gif", "animations/pgduet.ko.gif"),
            original.replace("![", "![x](https://example.org/file.svg) ![", 1),
            original.replace("/diagrams/gitduet.svg", "/diagrams/gitduet.svg?track=reader"),

            original + "\n```sh\nunreviewed\n```\n",
            original + "\u202e\n",
            original + "\n[Missing](https://github.com/fjvbn2003/duet-lab/wiki/Missing)\n",
        ]:
            self.assertNotEqual(original, text)
            with self.assertRaises(ValueError):
                sources.project_chapters(dict(originals, gitduet=text), self.pages)
        with self.assertRaises(ValueError):
            sources.project_chapters({"gitduet": original}, self.pages)
        unlinked = self.pages["Choose-a-tool"].replace(
            "](https://github.com/fjvbn2003/gitduet/wiki)",
            "](https://example.org/?url=https://github.com/fjvbn2003/gitduet/wiki)",
        )
        with self.assertRaises(ValueError):
            sources.project_chapters(originals, dict(self.pages, **{"Choose-a-tool": unlinked}))

    def test_old_tool_copy_is_detected_without_the_html_renderer(self):
        originals = sources.projects()
        changed = dict(originals, gitduet=originals["gitduet"].replace("## ", "## New ", 1))
        with self.assertRaises(ValueError):
            sources.check_render(self.pages, self.html, homes=changed)
        broken = self.html.replace(
            'data-source="https://github.com/fjvbn2003/gitduet/wiki"',
            'data-source="https://github.com/fjvbn2003/pgduet/wiki"',
            1,
        )
        missing = self.html.replace('href="#Pilot-KO">도입 시험', 'href="#Home-KO">도입 시험', 1)
        self.assertNotEqual(self.html, missing)
        with self.assertRaises(ValueError):
            sources.check_render(self.pages, missing)
        self.assertNotEqual(self.html, broken)
        with self.assertRaises(ValueError):
            sources.check_render(self.pages, broken)
