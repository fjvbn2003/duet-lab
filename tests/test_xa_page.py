"""One order, two observations. Check the records beneath the printed page."""
import json
import unittest
from hashlib import sha256
from unittest.mock import patch

from duet_lab import clients
from duet_lab.arena import LabError
from handbook import xa
from handbook.sources import ROOT, SITE


class TwoLedgers(unittest.TestCase):
    def test_pin_controls_what_can_go_on_the_page(self):
        raw = (ROOT / "handbook/xa.json").read_bytes()
        lock = clients.selection()[0]["mariaduet"]
        self.assertIn(sha256(raw).hexdigest(), lock["reports"].values())
        with self.assertRaises(ValueError):
            xa.record(raw + b" ", lock)
        changed = json.loads(raw)
        changed["trials"][1]["pending"]["prepared"]["B"] = 0
        changed = json.dumps(changed).encode()
        lock["reports"][xa.REPORT] = sha256(changed).hexdigest()
        with self.assertRaises((LabError, ValueError)):
            xa.record(changed, lock)

    def test_only_the_checked_client_can_supply_the_readings(self):
        raw = (ROOT / "handbook/xa.json").read_bytes()
        lock = clients.selection()[0]["mariaduet"]
        lock["files"]["bin/mariaduet"] = "1" * 64
        with self.assertRaises(ValueError):
            xa.record(raw, lock)
        with patch.object(xa.prepared, "validate", side_effect=ValueError("unexpected ledger")):
            with self.assertRaisesRegex(ValueError, "unexpected ledger"):
                xa.render()

    def test_all_views_exist_without_javascript(self):
        page = xa.render()
        self.assertEqual((ROOT / "docs/xa.html").read_text(encoding="utf-8"), page)
        self.assertIn(f'<link rel="canonical" href="{SITE}xa.html">', page)
        for lang in ("en", "ko"):
            self.assertIn(f'route.html?lang={lang}#prepared-{lang}', page)
            for state in ("pending", "commit", "rollback"):
                self.assertEqual(1, page.count(f'id="{state}-{lang}"'))
        self.assertIn("11.8.10", page)
        self.assertIn("16.16", page)
        self.assertIn("19.0", page)
        self.assertNotIn("XA COMMIT", page)
        self.assertNotIn("XA ROLLBACK", page)

    def test_repository_previews_and_sitemap(self):
        page = xa.render()
        for lang in ("ko", "en"):
            readme = ROOT / ("README.ko.md" if lang == "ko" else "README.md")
            image = f"docs/xa-mariadb.{lang}.png"
            raw = (ROOT / image).read_bytes()
            self.assertLess(len(raw), 250000)
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual([int.from_bytes(raw[i:i + 4], "big") for i in [16, 20]], [1200, 630])
            self.assertIn(f"]({image})]({SITE}xa.html?lang={lang})", readme.read_text(encoding="utf-8"))
        self.assertIn(SITE + "xa-mariadb.en.png", page)
        self.assertIn(SITE + "xa.html", (ROOT / "docs/sitemap.xml").read_text(encoding="utf-8"))
