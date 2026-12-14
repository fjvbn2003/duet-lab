"""Offline assertions for the bilingual field guide and its pinned observations."""

import copy
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from duet_lab import catalog
from duet_lab.arena import LabError
from duet_lab.protocol import METRICS

ROOT = Path(__file__).resolve().parents[1]


class Catalog(unittest.TestCase):
    def records(self):
        return json.loads((ROOT / "examples/fieldwork.json").read_text())

    def test_offline_guide_is_current_and_complete(self):
        records = self.records()
        self.assertEqual(set(records), set(METRICS))
        page = catalog.render(records)
        self.assertEqual(page, (ROOT / "docs/tools.html").read_text())
        self.assertNotIn("@@RECORDS@@", page)
        self.assertIsNone(re.search(r'<(?:script|link|img)[^>]+(?:href|src)="https?://', page))
        for name, row in records.items():
            self.assertEqual(row["guests"], 2)
            self.assertIn(row["commit"], page)
            self.assertIn(name, page)
            self.assertIn(row["source_sha256"], page)

    def test_partial_unpinned_or_unbounded_data_cannot_drive_the_guide(self):
        rows = self.records()
        for field, bad in [
            ("commit", "main"),
            ("guests", 3),
            ("observed_at", "2020-01-01"),
            ("source_sha256", "a" * 63),
            ("facts", ["</script>"]),
            ("facts", [True]),
            ("extra", "untrusted"),
        ]:
            with self.subTest(field=field):
                other = copy.deepcopy(rows)
                other["s3duet"][field] = bad
                with self.assertRaises(LabError):
                    catalog.render(other)
        del rows["pgduet"]
        with self.assertRaises(LabError):
            catalog.render(rows)

    @patch("duet_lab.catalog.fetch")
    def test_refresh_never_downloads_arbitrary_urls(self, get):
        for tool, commit in [("a/b", "0" * 40), ("s3duet", "../main"), ("pgduet", "HEAD")]:
            with self.assertRaises(LabError):
                catalog.read_trial(tool, commit)
        get.assert_not_called()

    @patch("duet_lab.catalog.fetch")
    def test_refresh_verifies_evidence_against_the_same_revision(self, get):
        row = self.records()["natsduet"]
        record = {"source_sha256": row["source_sha256"], "guests": 2, "observed_at": row["observed_at"]}
        get.side_effect = lambda url: json.dumps(record).encode() if url.endswith(".json") else b"modified"
        with self.assertRaisesRegex(LabError, "digest"):
            catalog.read_trial("natsduet", row["commit"])
        self.assertEqual(get.call_count, 2)
        for args, _kwargs in get.call_args_list:
            self.assertTrue(
                args[0].startswith(
                    "https://raw.githubusercontent.com/fjvbn2003/natsduet/" + row["commit"] + "/"
                )
            )
