"""The second request can lose even when both copies agree."""

import hashlib
import json
import unittest
from itertools import permutations
from pathlib import Path

from handbook import sources


class OrderOfWrites(unittest.TestCase):
    def test_same_wait_different_winners_without_javascript(self):
        cases = sources.ROOT / "docs/cases"
        for folder, lang in [("ko", "ko"), ("", "en")]:
            html = (cases / folder / "pgduet.html").read_text(encoding="utf-8")
            self.assertIn('href="#two-clocks"', html, lang)
            self.assertIn('id="two-clocks"', html)
            self.assertNotIn("<script", html)
            for number, pause, gap, kept in [(52, "100.232", "−4.173", "a"), (53, "100.162", "+1.145", "b")]:
                start = f'<article id="key-{number}"'
                self.assertIn(start, html)
                card = html.split(start, 1)[1].split("</article>", 1)[0]
                self.assertIn(pause, card)
                self.assertIn(gap, card)
                self.assertIn(f"<code>{kept}</code>", card)
                self.assertIn("kept_local", card)
                self.assertIn("applied_remote", card)
                self.assertIn('role="img"', card)
            self.assertIn("pgduet_ts", html)
            self.assertIn("pgduet.conflict_log", html)
            self.assertNotIn('id="two-clocks"', (cases / folder / "mariaduet.html").read_text(encoding="utf-8"))

    def test_wiki_readers_can_find_the_correct_language(self):
        for lang, suffix in [("ko/", "-KO"), ("", "")]:
            path = sources.ROOT / f"wiki/Operations{suffix}.md"
            body = path.read_text(encoding="utf-8")
            self.assertIn(f"{sources.SITE}cases/{lang}pgduet.html#two-clocks", body)
            self.assertIn("pgduet.conflict_log", body)
            self.assertIn("--assume-synced", body)

    def test_check_both_conflict_logs_and_both_reads(self):
        from handbook import clock_order

        raw = (Path(clock_order.__file__).with_suffix(".json")).read_text(encoding="utf-8")
        reference = clock_order.checked(json.loads(raw))
        self.assertEqual([r["key"] for r in reference], [52, 53])
        for change in (
            lambda rows: rows.reverse(),
            lambda rows: rows.pop(),
            lambda rows: rows[0].update(key=True),
            lambda rows: rows[0].update(after_ack_us=99999),
            lambda rows: rows[1].update(stamp_gap_us=0),
            lambda rows: rows[0].update(stamp_gap_us=4173),
            lambda rows: rows[0].update(after_ack_us=100234),
            lambda rows: rows[1].update(stamp_gap_us=1145.0),
            lambda rows: rows[0]["b"].update(read="b"),
            lambda rows: rows[0]["a"].update(lost="a"),
            lambda rows: rows[1]["a"].update(resolution="kept_local"),
            lambda rows: rows[1]["b"].update(lost="b"),
            lambda rows: rows[0].update(extra="unreviewed field"),
        ):
            data = json.loads(raw)
            change(data["rows"])
            with self.assertRaises(ValueError):
                clock_order.checked(data)
        for k, bad in (("verify_exit", 2), ("verify_exit", False), ("client", "main"),
                       ("version_a", "19.0"), ("version_b", "16.16"), ("extra", "private")):
            data = json.loads(raw)
            data[k] = bad
            with self.assertRaises(ValueError):
                clock_order.checked(data)

    def test_preloaded_orders_and_unmanaged_table_on_two_distinct_builds(self):
        raw = (sources.ROOT / "examples/pgduet-pair.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), "df6ff9ffe9169b5041de3c11c03a70a3cf989d072cd4e7638a1a62cd8aebd7d5")
        data = json.loads(raw)
        self.assertEqual(data["clients"]["lab"]["commit"], "2f2f344259a765bc8b1cfa88d4e8bb856da5f3d1")
        self.assertEqual(data["clients"]["pg"]["commit"], "2c7166684c6856bb67e7af6fdb4bd83077d3b25f")
        self.assertNotEqual(data["clients"]["lab"]["bin_sha256"], data["clients"]["pg"]["bin_sha256"])
        self.assertEqual(set(data["postgres"]), {"16.16", "17.12", "18.7", "19.0"})
        self.assertCountEqual(
            [(p["a"], p["b"]) for p in data["placements"]], permutations(data["postgres"], 2)
        )
        mismatch = []
        for run in data["placements"]:
            new = max(("a", "b"), key=lambda n: int(run[n].split(".")[0]))
            self.assertEqual(run["client_version"], run[new])
            for label in ("lab", "pg"):
                observed = run[label]
                self.assertEqual(observed["copy_older_schema"], 0)
                self.assertEqual(observed["copy_newer_schema"], 1)
                self.assertEqual(observed["app_grants"], 0)
                self.assertEqual(observed["drain"], new + "_prepared_transactions")
                self.assertEqual(observed["one_empty"], [0, 2] if label == "lab" else [1])
                self.assertEqual(observed["payments"], [0, 1] if label == "lab" else [0, 2])
                if "changed" in observed:
                    mismatch.append((label, run["a"], run["b"]))
                    self.assertEqual(observed["changed"], [0, 2])
                    self.assertEqual(observed["matched"], [0, 0])
        self.assertCountEqual(
            mismatch,
            [(label, a, b) for label in ("lab", "pg") for old in ("16.16", "17.12")
             for a, b in [(old, "19.0"), ("19.0", old)]],
        )
        for suffix in ("", ".ko"):
            text = (sources.ROOT / f"docs/validation{suffix}.md").read_text(encoding="utf-8")
            self.assertEqual(text.count('<a id="pgduet-pair"></a>'), 1)
            for label in ("lab", "pg"):
                self.assertIn(data["clients"][label]["commit"], text)
            self.assertIn("../examples/pgduet-pair.json", text)
            self.assertIn("../handbook/clock_order.json", text)
