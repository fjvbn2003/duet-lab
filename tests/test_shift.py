"""The workbook must agree with the published drills, even without JavaScript."""

import json
import re
import unittest
from html import unescape
from unittest.mock import patch

from duet_lab.portable import policy
from handbook import fieldnotes, receipts, sources
from handbook.shift import evidence, render

ROOT = sources.ROOT


class ShiftNotes(unittest.TestCase):
    def test_rebuilds_both_languages_without_external_scripts_or_fonts(self):
        text = render()
        self.assertEqual(text.encode(), (ROOT / "docs/shift.html").read_bytes())
        (script,) = re.findall(r"<script>(.*?)</script>", text, re.S)
        (style,) = re.findall(r"<style>(.*?)</style>", text, re.S)
        self.assertIn(policy(script, style), text)
        self.assertNotRegex(
            text, r"unsafe-inline|https?://[^\" ]+\.js|\sstyle=|<script src|<img src|@import"
        )
        self.assertIn('rel="canonical" href="' + sources.SITE + 'shift.html"', text)
        self.assertEqual(text.count("<main>"), 1)
        self.assertEqual(text.count("<article "), 10)
        self.assertEqual(text.count('class="page"'), 4)
        names = re.findall(r'\sid="([^"]+)"', text)
        self.assertCountEqual(names, set(names))
        for control in re.findall(r'aria-controls="([^"]+)"', text):
            self.assertIn(control, names)
        self.assertIn("r-003", text)
        for phrase in ("교대 수첩", "Shift notes", "28번", "File 28", "16:40:14", "16:40:36"):
            self.assertIn(phrase, text)

    def test_each_expanded_record_uses_the_checked_input(self):
        readings = evidence.records()
        cells = re.findall(r"<pre [^>]+>(.*?)</pre>", render(), re.S)
        self.assertEqual([json.loads(unescape(text)) for text in cells], list(readings) * 2)
        choices, orders, pg, files, receipts_reading = readings
        self.assertEqual(
            choices["selected_kst"][1][1:], choices["selected_kst"][3][1:]
        )
        self.assertEqual(orders["restored"], [[42], [42, 43], [42, 43]])
        self.assertEqual([r["connections_closed"] for r in pg], [35, 35])
        self.assertEqual(files["a_get_404_for_b"], [28, *range(33, 51)])
        self.assertEqual(receipts_reading["rows"][0], ["r-003", "ack", "missing", "missing", "equal"])

    def test_handover_date_follows_the_record_in_korea(self):
        pair = json.loads(evidence.ARCHIVE.read_bytes())
        for i, stage in enumerate(pair["selections"]):
            stage["checked"] = f"2026-12-31T15:01:0{i}+00:00"
        choices, orders = evidence.installation(pair)
        self.assertEqual(choices["date_kst"], "2027-01-01")
        self.assertEqual(choices["selected_kst"][1], ["00:01:01", "RC2", "candidate"])
        with patch.object(evidence, "records", return_value=(choices, orders, *evidence.records()[2:])):
            sample = render()
            self.assertIn("01/01 · KST", sample)
            self.assertNotIn("12/31 · KST", sample)
            self.assertIn("00:01:01에는 B", sample)
            self.assertIn("At 00:01:03, A", sample)
        # A time-only row would hide the day change and confuse the handover.
        for invalid in ("2027-01-01T15:01:04+00:00", "2026-12-31T15:01:04.500+00:00"):
            pair["selections"][-1]["checked"] = invalid
            with self.assertRaises(ValueError):
                evidence.installation(pair)

    def test_read_both_times_from_the_record_and_reject_out_of_order_readings(self):
        pair = json.loads(evidence.ARCHIVE.read_bytes())
        stages = pair["selections"]
        for entry, second in zip(stages, (0, 2, 10, 19, 23)):
            entry["checked"] = f"2026-12-30T22:03:{second:02d}+00:00"
        with patch.object(evidence, "records", return_value=(*evidence.installation(pair), *evidence.records()[2:])):
            page = render()
            self.assertIn("07:03:02에는 B", page)
            self.assertIn("At 07:03:19, A", page)
        for stamp in (stages[1]["checked"], "2026-12-30T22:03:18", stages[4]["checked"]):
            stages[3]["checked"] = stamp
            with self.assertRaises(ValueError):
                evidence.installation(pair)

    def test_rejects_a_reversed_rollout_or_missing_order_on_rollback(self):
        pair = json.loads((ROOT / "examples/upgrade-rc2.json").read_bytes())
        pair["selections"][3]["selected"].reverse()
        with self.assertRaises(ValueError):
            evidence.installation(pair)
        pair["selections"][3]["selected"].reverse()
        pair["restores"][2]["restored"] = [42]
        with self.assertRaises(ValueError):
            evidence.installation(pair)

    def test_rejects_different_missing_paths_even_when_counts_match(self):
        sample, second = fieldnotes.partition_records()
        case = sample["reproduction"]["named"]
        case["a_get_404_for_b"][0] = 27
        case["a_distinct_b_ids_with_lookup_failure"][0] = 27
        with (
            patch.object(fieldnotes, "partition_records", return_value=(sample, second)),
            self.assertRaises(ValueError),
        ):
            render()

    def test_checks_the_same_ledger_as_the_cli(self):
        sample = receipts.incident()
        sample["b"][1].append(("r-003", b"charge-3"))
        with patch.object(receipts, "incident", return_value=sample), self.assertRaises(ValueError):
            render()
