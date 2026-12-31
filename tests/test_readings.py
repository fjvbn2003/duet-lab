"""Compare the text-only report with the same source as the interactive replay."""

import json
import unittest
from html.parser import HTMLParser

from duet_lab.report import ROOT, render


class Rows(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.active = False
        self.cell = False
        self.rows = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag == "table" and dict(attrs).get("id") == "read-table":
            self.active = True
        if self.active and tag == "tr" and "data-engine" in dict(attrs):
            self.rows.append([dict(attrs)["data-engine"]])
        if self.active and self.rows and tag == "td":
            self.cell = True
            self.rows[-1].append("")

    def handle_endtag(self, tag):
        if tag == "td":
            self.cell = False
        if tag == "table":
            self.active = False

    def handle_data(self, data):
        if self.cell:
            self.rows[-1][-1] += data


class StaticReadings(unittest.TestCase):
    def check_rows(self, name, group, field, key):
        data = json.loads((ROOT / "examples" / name).read_bytes())
        data[group].reverse()
        for count in range(1, len(data[group]) + 1):
            with self.subTest(file=name, count=count):
                sample = dict(data, **{group: data[group][:count]})
                page = render(sample)
                rows = Rows(page).rows
                expected = [
                    [run["engine"], *(f"{entry[key]:,}" for entry in run[field])]
                    for run in sample[group]
                ]
                self.assertEqual(rows, expected)
                self.assertIn('<div id="playback" hidden>', page)
                self.assertIn('id="readings"', page)
                self.assertNotIn("@@", page)

    def test_all_rows_use_the_observed_offsets_or_individual_restore_times(self):
        for suffix in (".json", ".linux.json"):
            self.check_rows("results" + suffix, "runs", "steps", "elapsed_ms")
            self.check_rows("restores" + suffix, "drills", "restores", "restore_ms")

    def test_text_never_interpolates_recording_metadata_into_markup_or_code(self):
        data = json.loads((ROOT / "examples/results.json").read_bytes())
        before = render(data)
        data["docker"] = '</script><aside id="from-record">@@READINGS@@</aside>'
        data["runs"][0]["observed_at"] = "2026-12-31T00:00:00+00:00"
        after = render(data)
        self.assertNotIn('<aside id="from-record">', after)
        self.assertEqual(after.partition("<script")[0], before.partition("<script")[0])
        self.assertEqual(after.rsplit("<script>", 1)[1], before.rsplit("<script>", 1)[1])
        self.assertEqual(after.count("@@READINGS@@"), 1)

    def test_custom_elapsed_times_change_only_the_table_and_recording(self):
        data = json.loads((ROOT / "examples/results.json").read_bytes())
        data["runs"] = data["runs"][:1]
        run = data["runs"][0]
        before = render(data)
        run["duration_ms"] = run["steps"][2]["elapsed_ms"] = 2**53 - 1
        after = render(data)
        self.assertEqual(after.split("</head>")[0], before.split("</head>")[0])
        self.assertEqual(Rows(after).rows[0][-1], "9,007,199,254,740,991")
        self.assertEqual(len(Rows(after).rows), 1)
