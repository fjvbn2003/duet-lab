"""Exercise the same four choices as the restore worksheet, in a new directory."""

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from handbook.sources import ROOT


class Order43(unittest.TestCase):
    def test_current_cli_rejects_both_ambiguous_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            result = subprocess.run(
                [sys.executable, "-B", ROOT / "examples/order_43.py"],
                env={**os.environ, "PATH": "", "HOME": directory, "TMPDIR": directory},
                cwd=home,
                check=False,
                capture_output=True,
                text=True,
                timeout=45,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "B at close   42 43",
                    "B restored   42",
                    "Exit    reconcile arguments for B",
                    "0       --b b.at-close",
                    "1       --b b.after",
                    "2       --b b.after --b b.at-close",
                    "2       --b b.at-close --b b.after",
                ],
            )
            self.assertEqual(list(home.iterdir()), [])

    def test_the_worksheet_keeps_both_revisions_and_each_order(self):
        from handbook.order_43 import readings, render

        record = json.loads((ROOT / "examples/order-43.json").read_bytes())
        self.assertEqual(readings(record), {"earlier": [0, 1, 0, 1], "checked": [0, 1, 2, 2]})
        page = render()
        self.assertEqual(page.encode(), (ROOT / "docs/order-43.html").read_bytes())
        for text in ("connect-src 'none'", "b.at-close", "b.after", "order-43.json", "order_43.py"):
            self.assertIn(text, page)
        for suffix, lang in (("", "en"), (".ko", "ko")):
            for name in (f"docs/reconciliation{suffix}.md", f"README{suffix}.md", "docs/guide.html"):
                self.assertIn(f"order-43.html?lang={lang}", (ROOT / name).read_text(encoding="utf-8"))
            self.assertIn(f'id="q-{lang}"', page)

    def test_a_switched_backup_or_a_relabelled_archive_breaks_the_worksheet(self):
        from handbook.order_43 import readings

        before = json.loads((ROOT / "examples/order-43.json").read_bytes())
        for path, value in [
            (("order_ids", "b.after"), [42, 43]),
            (("restores", "guests", "integrity", 1), "error"),
            (("runs", "earlier", 3, "b"), ["b.after", "b.at-close"]),
            (("runs", "checked", 3, "refused"), "--a"),
            (("runs", "earlier", 1, "details"), []),
            (("archives", 1, "archive"), before["archives"][0]["archive"]),
            (("archives", 3, "exits", 0), False),
            (("prereleases", "v0.1.0-rc.1"), before["prereleases"]["v0.1.0-rc.2"]),
        ]:
            changed = copy.deepcopy(before)
            section = changed
            for step in path[:-1]:
                section = section[step]
            section[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                readings(changed)

    def test_public_preview_has_a_description_and_the_promised_size(self):
        import struct

        page = (ROOT / "docs/order-43.html").read_text(encoding="utf-8")
        self.assertIn('property="og:image" content="https://fjvbn2003.github.io/duet-lab/order-43.png"', page)
        self.assertIn('property="og:image:alt" content="The closing copy', page)
        self.assertIn('property="og:image:width" content="1200"', page)
        self.assertIn('property="og:image:height" content="630"', page)
        png = (ROOT / "docs/order-43.png").read_bytes()
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(struct.unpack_from(">II", png, 16), (1200, 630))
