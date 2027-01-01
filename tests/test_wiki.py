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

    def test_deployment_examples_show_the_approved_path_on_both_sites(self):
        def commands(doc):
            return [b for b in re.findall(r"```sh\n(.+?)\n```", doc, re.S) if " deploy switch " in b]

        for suffix, wiki_suffix in ((".ko", "-KO"), ("", "")):
            text = (ROOT / "docs" / f"deployment{suffix}.md").read_text(encoding="utf-8")
            wiki = self.source["Client-rollout" + wiki_suffix]
            scripts = commands(text)
            self.assertEqual(commands(wiki), scripts[:2])
            self.assertIn("pgduet 0.1.0", text)
            self.assertIn("pgduet 0.1.0", wiki)
            targets = []
            for block in scripts:
                if "--apply" not in block:
                    continue
                target = re.search(r'--to "(\$\w+)"', block)[1]
                targets.append(target)
                self.assertIn("set -eu", block)
                self.assertIn(f'tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "{target}")', block)
                self.assertIn("printf '%s\\n' \"$tools\"", block)
                self.assertIn('"$tools/bin/pgduet" --version', block)
            self.assertEqual(targets, ["$pin", "$pin", "$old"])

    def test_interrupted_update_check_is_read_only_and_uses_the_approved_tar(self):
        check = """(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin"
)"""
        for suffix, wiki_suffix in ((".ko", "-KO"), ("", "")):
            guide = (ROOT / "docs" / f"deployment{suffix}.md").read_text(encoding="utf-8")
            wiki = self.source["Client-rollout" + wiki_suffix]
            for text in (guide, wiki):
                after = text.split("`Switch output failed`", 1)
                self.assertEqual(len(after), 2)
                block = re.search(r"```sh\n(.+?)\n```", after[1], re.S)
                self.assertIsNotNone(block)
                self.assertEqual(block[1], check)
                self.assertIn("examples/switch-output.json", text)
            self.assertIn('id="Switch-output' + wiki_suffix + '"', self.html)

    def test_switch_output_follows_the_failure_when_the_hosts_swap_places(self):
        trial = json.loads((ROOT / "examples/switch-output.json").read_bytes())
        old, new = trial["previous"], trial["target"]
        self.assertNotEqual(old, new)
        for digest in [old, new]:
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertIn(digest[:8], self.html)
        first, second = trial["rounds"]
        self.assertEqual(first["A"], second["B"])
        self.assertEqual(first["B"], second["A"])
        for row in first.values():
            self.assertEqual(row["switch_exit"], 1)
            self.assertFalse(row["stdout_received"])
            self.assertEqual(row["end_of_trial"], old)
        for side, case, observed, path in [("A", "lock", old, 1), ("B", "closed_pipe", new, 0)]:
            row = first[side]
            self.assertEqual(row["treatment"], case)
            self.assertEqual(row["active"], observed)
            self.assertEqual(row["target_path_exit"], path)
            self.assertEqual(row["previous_path_exit"], 1 - path)

    def test_rollout_image_matches_the_five_host_selections_offline(self):
        from xml.etree import ElementTree

        targets = [("RC2", "RC2"), ("RC2", "new"), ("new", "new"), ("RC2", "new"), ("RC2", "RC2")]
        for lang, suffix in (("ko", "-KO"), ("en", "")):
            name = "Client-rollout" + suffix
            file = f"rollout.{lang}.svg"
            link = sources.SITE + file
            landing = sources.SITE + "guide.html?lang=" + lang + "#" + name
            self.assertEqual(self.source[name].count(f"]({link})]({landing})"), 1)
            self.assertNotIn(link, self.html)
            page = self.html.split(f'id="{name}"', 1)[1].split("</article>", 1)[0]
            cells = re.findall(r'data-build="(RC2|new)"', page)
            self.assertEqual(list(zip(cells[::2], cells[1::2])), targets)
            root = ElementTree.parse(ROOT / "docs" / file).getroot()
            groups = [(g.get("data-a"), g.get("data-b")) for g in root.iter() if "data-a" in g.attrib]
            self.assertEqual(groups, targets)
            for tag in root.iter():
                self.assertIn(tag.tag.split("}")[-1], ("svg", "g", "rect", "text", "path", "title", "desc", "circle"))
                self.assertFalse(any(a.startswith("on") or "href" in a for a in tag.attrib))
            for wrong in (link + "?track=1", link.replace("rollout", "unknown"), "https://example.org/icon"):
                with self.assertRaises(ValueError):
                    sources.validate(self.change(name, link, wrong))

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

    def test_inline_examples_match_their_chapter_even_around_the_rollout_diagram(self):
        for suffix in ("", " --lang ko"):
            command = f"<code>python3 -B duet-lab doctor --all --evidence ..{suffix}</code>"
            self.assertEqual(self.html.count(command), 1)
            for replacement in ("", command * 2, command.replace("--all", "--tool sqliteduet")):
                with self.subTest(command=command, replacement=replacement), self.assertRaises(ValueError):
                    sources.check_render(self.source, self.html.replace(command, replacement))

    def test_stale_guide_and_changed_commands_fail(self):
        changed = self.change("Home", "## 주문", "## 새 주문")
        self.assertNotEqual(sources.identity(changed), sources.identity(self.source))
        with self.assertRaises(ValueError):
            sources.check_render(changed, self.html)
        for before, after in [
            ("python3 -B duet-lab doctor", "python3 -B duet-lab apply"),
            ("python3 -B duet-lab/duet-lab doctor --evidence .", "python3 -B duet-lab/duet-lab demo"),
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
