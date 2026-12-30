"""Check the export contract against temporary READMEs. No network or browser required."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from handbook import sources


class DiagramCopies(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.projects = Path(self.tmp.name)
        for name in json.loads((sources.ROOT / "clients.lock.json").read_bytes()):
            parent = self.projects / name
            (parent / "docs").mkdir(parents=True)
            for lang, suffix in (("ko", ".ko"), ("en", "")):
                p = "docs/recovery" + suffix + ".svg"
                art = sources.ROOT / "docs/diagrams" / (name + suffix + ".svg")
                (parent / p).write_bytes(art.read_bytes())
                link = f"{sources.SITE}flow.html?tool={name}&lang={lang}&step=1"
                (parent / ("README" + suffix + ".md")).write_text(
                    f"[![A=42 and B=0]({p})]({link})\n[Show the transfer]({link})\n"
                    f"[GIF]({sources.SITE}animations/{name}{suffix}.gif)\n"
                )

    def test_every_copy_is_exact_and_points_to_its_own_language(self):
        from handbook import project_art

        self.assertEqual(project_art.check(self.projects), 24)
        p = self.projects / "sqliteduet/README.ko.md"
        text = p.read_text()
        for replacement in (
            text.replace("lang=ko", "lang=en"),
            text.replace("sqliteduet", "gitduet"),
            text.splitlines()[0],
            text.replace("A=42 and B=0", ""),
            text.replace("sqliteduet.ko.gif", "pgduet.ko.gif"),
        ):
            p.write_text(replacement)
            with self.assertRaisesRegex(ValueError, "sqliteduet"):
                project_art.check(self.projects)
        p.write_text(text)
        (p.parent / "docs/recovery.svg").write_text("old")
        with self.assertRaisesRegex(ValueError, "sqliteduet"):
            project_art.check(self.projects)

    def test_reject_linked_copy(self):
        from handbook import project_art

        p = self.projects / "pgduet/docs/recovery.ko.svg"
        p.unlink()
        p.symlink_to(sources.ROOT / "docs/diagrams/pgduet.ko.svg")
        with self.assertRaisesRegex(ValueError, "pgduet"):
            project_art.check(self.projects)
