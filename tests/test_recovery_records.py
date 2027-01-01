"""Check what an acknowledgment, an archive comparison or a Git audit can establish."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from handbook import sources


ROOT = Path(__file__).resolve().parents[1]
CASES = (("valkeyduet", "replica-window", 4), ("gitduet", "saved-refs", 3), ("s3duet", "saved-invoice", 5))


class RecoveryRecords(unittest.TestCase):
    def test_case_links_work_online_and_offline_in_both_languages(self):
        guide = (ROOT / "docs/guide.html").read_text(encoding="utf-8")
        for sub, lang, suffix in (("", "", ""), ("ko/", "-KO", ".ko")):
            operations = (ROOT / f"wiki/Operations{lang}.md").read_text(encoding="utf-8")
            deploy = (ROOT / f"docs/deployment{suffix}.md").read_text(encoding="utf-8")
            notes = (ROOT / f"docs/validation{suffix}.md").read_text(encoding="utf-8")
            for tool, fragment, count in CASES:
                with self.subTest(tool=tool, lang=lang):
                    target = f"cases/{sub}{tool}.html#{fragment}"
                    page = (ROOT / "docs" / target.split("#")[0]).read_text(encoding="utf-8")
                    self.assertEqual(page.count(f'id="{fragment}"'), 1)
                    self.assertEqual(page.count(f'href="#{fragment}"'), 1)
                    self.assertIn(f'<a id="{fragment}"></a>', notes)
                    self.assertIn(f"]({target})", deploy)
                    self.assertIn(sources.SITE + target, operations)
                    self.assertIn('href="' + sources.SITE + target + '"', guide)
                    self.assertIn(f"validation{suffix}.md#{fragment}", page)
                    block = page.split(f'id="{fragment}"', 1)[1].split("</section>", 1)[0]
                    self.assertEqual(block.count('name="record-step"'), count)
                    self.assertEqual(block.count('class="record-scene '), count)
                    self.assertNotIn("<script", page)
                    self.assertNotIn("bundle-kept", block)
                    if tool == "s3duet":
                        self.assertEqual(block.count('class="archive-slip record-drawing"'), 5)
                        self.assertIn("daily/closed", block)
                        self.assertIn("store-7", block)
                        self.assertIn("store-9", block)
                        self.assertIn("x-amz-missing-meta", block)
                        self.assertIn("same_28_bytes", notes)
                    elif tool == "gitduet":
                        self.assertIn("18b6ed22", block)
                        self.assertIn("reviewed 700", block)
                        self.assertNotIn("WAIT 1 100", block)
                    else:
                        for marker in ["NOREPLICAS", "WAIT 1 100", "178.876", "208", "209", "cec3ed22"]:
                            self.assertIn(marker, block)

    def test_valkey_trial_uses_actual_replies_and_has_a_separate_wait_run(self):
        from handbook import recovery_records as rr

        doc = json.loads((ROOT / "examples/valkey-receipts.json").read_bytes())
        rows = rr.valkey_rows(doc)
        self.assertEqual(len(rows), 24)
        self.assertEqual(sum(r["attempts"] for r in rows.values()), 2784)
        self.assertEqual(rows["f8"]["ok"], 208)
        self.assertEqual(rows["w8"]["acknowledged"], 0)
        self.assertEqual(rows["p8"]["acknowledged"], 8)
        for suffix in ("", ".ko"):
            notes = (ROOT / f"docs/validation{suffix}.md").read_text(encoding="utf-8")
            for name in ("f7", "f8", "f1", "f2"):
                row = rows[name]
                counts = f'{row["first_refusal_us"] / 1000:,.3f} ms | {row["ok"]} | {row["attempts"] - row["ok"]} |'
                self.assertIn(counts, notes)
        for name, field, bad in [
            ("h8", "on_b", 39),
            ("c7", "on_a", 0),
            ("c2", "acknowledged", 0),
            ("f8", "ok", True),
            ("f7", "first_refusal_us", 105),
            ("d8", "min_replicas", 1),
            ("w8", "acknowledged", 1),
            ("p8", "attempts", 40),
            ("p7", "pace_ms", 50),
        ]:
            changed = deepcopy(doc)
            changed["runs"][name][field] = bad
            with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                rr.valkey_rows(changed)
        for run, key, invalid in [("f8", "reply_us", -1), ("w8", "wait_start_us", 0), ("w8", "acks", False)]:
            changed = deepcopy(doc)
            changed["detail"][run][0][key] = invalid
            with self.subTest(run=run, key=key), self.assertRaises(ValueError):
                rr.valkey_rows(changed)
        for bad in [None, [], {}, dict(doc, runs=None), dict(doc, runs={"h8": rows["h8"]})]:
            with self.assertRaises(ValueError):
                rr.valkey_rows(bad)

    def test_git_audit_covers_the_active_refs_even_when_history_is_absent(self):
        from handbook import recovery_records as rr

        data = json.loads((ROOT / "examples/git-kept.json").read_bytes())
        trials = rr.git_trials(data)
        self.assertEqual([r["format"] for r in trials], ["sha1", "sha256"])
        for i, case in enumerate(trials):
            self.assertEqual(case["restore"]["plain"]["active"], 2)
            self.assertEqual(case["restore"]["plain"]["kept"], 0)
            self.assertEqual(case["restore"]["both"]["previous"], "43 700")
            for field, bad in [("format", "sha512"), ("saved", {}), ("refused", []), ("restore", None)]:
                wrong = deepcopy(data)
                wrong["trials"][i][field] = bad
                with self.assertRaises(ValueError):
                    rr.git_trials(wrong)
            wrong = deepcopy(data)
            wrong["trials"][i]["restore"]["both"]["tag_kind"] = "commit"
            with self.assertRaises(ValueError):
                rr.git_trials(wrong)
        for bad in [None, {}, dict(data, trials=trials[1:])]:
            with self.assertRaises(ValueError):
                rr.git_trials(bad)

    def test_saved_invoice_keeps_the_checkpoint_separate_from_agreement(self):
        from handbook import recovery_records as rr

        doc = json.loads((ROOT / "examples/s3-invoice.json").read_bytes())
        rows = rr.invoice_rows(doc)
        self.assertEqual(len(rows), 5)
        self.assertEqual([r["bytes"] for r in rows], [28] * 5)
        self.assertEqual([r["objects"] for r in rows], [2, 2, 2, 2, 1])
        self.assertEqual([r["equal"] for r in rows], [True, False, True, True, True])
        self.assertEqual([r["saved_match"] for r in rows], [True, False, False, True, False])
        self.assertIs(doc["result"]["standby_only"]["verified"], False)
        for change in (
            lambda d: d["result"]["stages"][2].update(saved_match=True),
            lambda d: d["result"]["stages"][2].update(equal=False),
            lambda d: d["result"]["stages"][1].update(source="store-9"),
            lambda d: d["result"]["stages"][0].update(close_marker=1),
            lambda d: d["result"]["stages"][3].update(bytes=28.0),
            lambda d: d["result"]["stages"][4].update(objects=True),
            lambda d: d["result"]["stages"].pop(),
            lambda d: d["result"]["stages"].reverse(),
            lambda d: d["result"]["standby_only"].update(verified=True),
            lambda d: d["result"].update(source_stopped=False),
            lambda d: d.update(guests=3),
            lambda d: d.update(source_sha256="0" * 64),
            lambda d: d.update(observer="a"),
        ):
            bad = deepcopy(doc)
            change(bad)
            with self.assertRaises(ValueError):
                rr.invoice_rows(bad)

    def test_rehearsal_refuses_an_unreviewed_executable_before_running_anything(self):
        with tempfile.TemporaryDirectory() as d:
            tool = Path(d) / "other.py"
            marker = Path(d) / "ran"
            tool.write_text("from pathlib import Path\nPath(__file__).with_name('ran').touch()\n", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-IB", ROOT / "examples/git_kept.py", tool],
                cwd=d, capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("18b6ed22", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)
            self.assertFalse(marker.exists())
            self.assertEqual(list(Path(d).iterdir()), [tool])
