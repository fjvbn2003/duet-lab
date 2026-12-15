"""The heartbeat can be healthy with a partial SeaweedFS tree."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HASH = "a" * 64
REFERENCE = dict(schema=1, path="/buckets/orders", files=12, directories=0, bytes=27, tree_sha256=HASH)
HEALTH = dict(
    schema=1,
    tool="weedduet",
    healthy=True,
    reasons=[],
    nodes=dict(a=True, b=True),
    metrics={"heartbeat_age_seconds": 1},
)
COUNTS = dict(only_a=0, only_b=0, kind_mismatch=0, content_differs=0, unreadable_a=0, unreadable_b=0)
GOOD = dict(files_a=12, files_b=12, counts=COUNTS, tree_sha256=HASH)
GAP = dict(files_a=12, files_b=2, counts=dict(COUNTS, only_a=10))


class TreeCheck(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.cli = self.root / "weedduet"
        self.reference = self.root / "review.json"
        self.reference.write_text(json.dumps(REFERENCE))
        self.output = self.root / "duet_weedduet_west.prom"
        self.calls = self.root / "calls"

    def run_check(self, rc, report, *, status=HEALTH, verify="", flags=None, deadline=5):
        raw = report if isinstance(report, str) else json.dumps(report)
        script = f"""#!/usr/bin/env python3
import json,sys,time
with open({str(self.calls)!r}, "a") as out:
    print(json.dumps(sys.argv[1:]), file=out)
if sys.argv[1] == "verify":
    {verify or "pass"}
    print({raw!r})
    sys.exit({rc})
if sys.argv[1] == "check":
    print({json.dumps(status)!r})
    sys.exit({int(not status["healthy"])})
raise SystemExit(9)
"""
        self.cli.write_text(script)
        self.cli.chmod(0o700)
        p = subprocess.run(
            [
                ROOT / "duet-lab",
                "collect",
                "--directory",
                self.root,
                "--pair",
                "west",
                "--deadline",
                str(deadline),
                "--tree-reference",
                self.reference,
                self.cli,
                *(
                    ["--a", "http://a:8888", "--b=http://b:8888", "--max-age-seconds", "8"]
                    if flags is None
                    else flags
                ),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        text = self.output.read_text() if self.output.exists() else ""
        for private in ("private-data", HASH, "/buckets/orders", "http://a:8888"):
            self.assertNotIn(private, p.stdout + p.stderr + text)
        return p.returncode, text

    def gauge(self, body, name, number):
        self.assertIn("duet_" + name + '{tool="weedduet",pair="west"} ' + str(number) + "\n", body)

    def test_live_heartbeat_and_ten_absent_paths_cannot_be_healthy(self):
        code, text = self.run_check(1, GAP)
        self.assertEqual(code, 1)
        for field, value in [
            ("healthy", 0),
            ("collector_success", 1),
            ("weedduet_heartbeat_age_seconds", 1),
            ("weedduet_tree_verified", 0),
        ]:
            self.gauge(text, field, value)
        for field, counts in (
            ("files", (12, 2)),
            ("exclusive_paths", (10, 0)),
            ("unreadable_files", (0, 0)),
        ):
            self.assertEqual(text.count("# HELP duet_weedduet_tree_" + field + " "), 1)
            for node, count in zip("ab", counts):
                self.assertIn(
                    f'duet_weedduet_tree_{field}{{tool="weedduet",pair="west",node="{node}"}} {count}\n',
                    text,
                )
        self.assertIn('reason="tree_different"', text)
        self.assertNotIn('reason="heartbeat_stale"', text)

    def test_same_pair_read_before_final_heartbeat_and_bound_by_review(self):
        code, text = self.run_check(0, GOOD)
        self.assertEqual(code, 0)
        self.gauge(text, "healthy", 1)
        self.gauge(text, "weedduet_tree_verified", 1)
        scan, probe = map(json.loads, self.calls.read_text().splitlines())
        self.assertEqual((scan[0], probe[0]), ("verify", "check"))
        self.assertIn("--max-age-seconds", probe)
        self.assertNotIn("--max-age-seconds", scan)
        for opt in ("--json", "--summary", "--read-data"):
            self.assertIn(opt, scan)
        for opt, value in [
            ("--a", "http://a:8888"),
            ("--b", "http://b:8888"),
            ("--max-bytes", "54"),
            ("--min-files", "12"),
            ("--path", "/buckets/orders"),
            ("--expect-sha256", HASH),
        ]:
            self.assertEqual(scan[scan.index(opt) + 1], value)

    def test_unhealthy_link_is_not_hidden_by_matching_files(self):
        status = dict(
            HEALTH, healthy=False, metrics={"heartbeat_age_seconds": 81}, reasons=["heartbeat_stale"]
        )
        code, text = self.run_check(0, GOOD, status=status)
        self.assertEqual(code, 1)
        self.gauge(text, "healthy", 0)
        self.gauge(text, "weedduet_tree_verified", 1)
        self.assertIn('reason="heartbeat_stale"', text)

    def test_matching_sites_can_lose_the_same_file(self):
        for rc, reason in (
            (1, "tree_mismatch"),
            (2, "below_min_files"),
            (1, "read_budget"),
            (1, "listing_changed"),
            (2, "cannot_compare"),
        ):
            with self.subTest(reason=reason):
                code, text = self.run_check(rc, {"error": reason})
                self.assertEqual(code, 1)
                self.gauge(text, "healthy", 0)
                self.gauge(text, "weedduet_tree_verified", 0)
                self.assertIn(f'reason="{reason}"', text)

    def test_malformed_probe_never_keeps_a_green_sample(self):
        for rc, result in (
            (0, GAP),
            (1, GOOD),
            (0, dict(GOOD, tree_sha256="b" * 64)),
            (0, dict(GOOD, files_b=13)),
            (0, dict(GOOD, counts=dict(COUNTS, only_b=False))),
            (0, dict(GOOD, counts=dict(COUNTS, unreadable_a=1))),
            (0, dict(GOOD, files_a=12.0)),
            (1, dict(GAP, files_b=-1)),
            (1, dict(GAP, extra="private-data")),
            (1, dict(GAP, only_a=["private-data"])),
            (1, '{"error":"tree_mismatch","error":"tree_mismatch"}'),
            (1, {"error": "private-data"}),
            (0, {"error": "cannot_compare"}),
            (2, {"error": "tree_mismatch"}),
            (1, dict(GAP, counts=dict(COUNTS))),
            (0, dict(GOOD, files_a=10, files_b=10)),
            (1, dict(GAP, tree_sha256=HASH)),
            (0, "private-data"),
        ):
            with self.subTest(rc=rc, result=result):
                self.output.write_text("green")
                code, text = self.run_check(rc, result)
                self.assertEqual(code, 2)
                self.gauge(text, "healthy", 0)
                self.gauge(text, "collector_success", 0)
                self.assertNotIn("green", text)

    def test_stale_or_ambiguous_reference_cannot_authorize_a_read(self):
        for field, value in [
            ("path", "/a/../b"),
            ("path", "/a//b"),
            ("path", "/topics/.system/data"),
            ("path", "/.weedduet"),
            ("tree_sha256", HASH + "0"),
            ("schema", True),
            ("bytes", -1),
            ("files", 0),
            ("files", True),
            ("directories", -1),
            ("bytes", 10**18),
            ("path", "/orders\nprivate-data"),
            ("unknown", 1),
        ]:
            with self.subTest(field=field):
                self.reference.write_text(json.dumps(dict(REFERENCE, **{field: value})))
                code, text = self.run_check(0, GOOD)
                self.assertEqual(code, 2)
                self.gauge(text, "collector_success", 0)
                self.assertFalse(self.calls.exists())

    def test_reject_symlinks_oversized_and_changed_inputs(self):
        for value in ("{}", " " * 20000 + json.dumps(REFERENCE)):
            self.reference.write_text(value)
            self.assertEqual(self.run_check(0, GOOD)[0], 2)
        self.reference.write_text(json.dumps(REFERENCE))
        self.reference.rename(self.root / "valid")
        self.reference.symlink_to(self.root / "valid")
        self.assertEqual(self.run_check(0, GOOD)[0], 2)
        self.assertFalse(self.calls.exists())
        self.reference.unlink()
        self.reference.write_text(json.dumps(REFERENCE))
        code, text = self.run_check(0, GOOD, verify=f'open({str(self.reference)!r}, "w").close()')
        self.assertEqual(code, 2)
        self.gauge(text, "collector_success", 0)

    def test_disallow_switching_endpoints_or_commands(self):
        for flags in [
            ["--a", "foo", "--a", "other"],
            ["--a=one", "--b=two", "--b", "other"],
            ["--path", "/"],
            ["--apply"],
            ["--timeout"],
            ["--b", "--a"],
            ["--prometheus"],
        ]:
            with self.subTest(flags=flags):
                self.assertEqual(self.run_check(0, GOOD, flags=flags)[0], 2)
                self.assertFalse(self.calls.exists())

    def test_timeout_publishes_failure_and_never_runs_a_repair(self):
        code, text = self.run_check(0, GOOD, verify="time.sleep(15)", deadline=1)
        self.assertEqual(code, 2)
        self.gauge(text, "collector_success", 0)
        self.assertEqual(
            [json.loads(line)[0] for line in self.calls.read_text().splitlines()], ["verify"]
        )


if __name__ == "__main__":
    unittest.main()
