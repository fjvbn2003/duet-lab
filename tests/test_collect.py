import fcntl
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_lab import sample

ROOT = Path(__file__).resolve().parents[1]


class Collector(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.base = Path(self.folder.name)
        self.cli = self.base / "valkeyduet"
        self.dest = self.base / "duet_valkeyduet_west.prom"

    def collect(self, script, *, pair="west", deadline=None):
        self.cli.write_text("#!/usr/bin/env python3\n" + script)
        self.cli.chmod(0o700)
        result = subprocess.run(
            [
                str(ROOT / "duet-lab"),
                "collect",
                "--directory",
                str(self.base),
                "--pair",
                pair,
                *(["--deadline", str(deadline)] if deadline is not None else []),
                str(self.cli),
                "--name",
                "one",
            ],
            text=True,
            capture_output=True,
            timeout=15,
        )
        if deadline is None:
            # A launch delay must never stand in for a rejected response.
            self.assertNotIn("timed out", result.stderr)
        return result

    def test_repeated_collector_options_stop_before_probe_or_publication(self):
        ran = self.base / "ran"
        self.cli.write_text(f"#!/usr/bin/env python3\nopen({str(ran)!r}, 'w').close()\n")
        self.cli.chmod(0o700)
        self.dest.write_text("previous sample")
        for first in ["--pair=east", "--deadline=30", "--directory=other"]:
            with self.subTest(first=first):
                p = subprocess.run(
                    [
                        ROOT / "duet-lab",
                        "collect",
                        first,
                        "--directory",
                        self.base,
                        "--pair",
                        "west",
                        "--deadline",
                        "30",
                        self.cli,
                    ],
                    text=True,
                    check=False,
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(p.returncode, 2, p.stderr)
                self.assertFalse(ran.exists())
                self.assertEqual(self.dest.read_text(), "previous sample")

    def test_default_allows_a_probe_that_needs_more_than_one_second(self):
        probe = "import time\ntime.sleep(1.1)\nprint(%r)" % json.dumps(sample(True))
        result = self.collect(probe)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('duet_healthy{tool="valkeyduet",pair="west"} 1\n', self.dest.read_text())

    def test_healthy_is_atomic_and_adds_a_pair_label(self):
        self.dest.write_text("last sample")
        with self.dest.open() as old:
            script = (
                "import sys\nassert sys.argv[1:] == ['check', '--json', '--name', 'one']\n"
                "print(%r)" % json.dumps(sample(True, metrics={"lag_bytes": 123, "local_primary": 1}))
            )
            p = self.collect(script)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(old.read(), "last sample")
        text = self.dest.read_text()
        self.assertIn('duet_healthy{tool="valkeyduet",pair="west"} 1\n', text)
        self.assertIn('duet_valkeyduet_lag_bytes{tool="valkeyduet",pair="west"} 123\n', text)
        self.assertIn("duet_sample_timestamp_seconds", text)
        self.assertIn("# HELP duet_collector_success ", text)
        self.assertIn("# TYPE duet_valkeyduet_lag_bytes gauge", text)
        self.assertEqual(self.dest.stat().st_mode & 0o777, 0o644)

    def test_degraded_is_collected_even_with_exit_one(self):
        p = self.collect("print(%r)\nraise SystemExit(1)" % json.dumps(sample(False)))
        self.assertEqual(p.returncode, 1)
        text = self.dest.read_text()
        self.assertIn('duet_healthy{tool="valkeyduet",pair="west"} 0\n', text)
        self.assertIn('duet_collector_success{tool="valkeyduet",pair="west"} 1\n', text)
        self.assertIn('reason="peer_unavailable"} 1', text)

    def test_hung_or_malformed_probe_cannot_leave_stale_green_health(self):
        for deadline, script in (
            (1, "import time; time.sleep(30)"),
            (None, "print('do not publish')"),
            (None, "raise SystemExit('do not publish')"),
            (None, "print(%r)" % json.dumps(sample(True, metrics={"do not publish": 1}))),
        ):
            self.dest.write_text("old healthy result")
            p = self.collect(script, deadline=deadline)
            self.assertEqual(p.returncode, 2)
            if deadline is not None:
                self.assertIn("timed out after 1", p.stderr)
            text = self.dest.read_text()
            self.assertNotIn("do not publish", text + p.stdout + p.stderr)
            self.assertNotIn("old healthy result", text)
            self.assertIn('duet_collector_success{tool="valkeyduet",pair="west"} 0\n', text)
            self.assertIn('duet_healthy{tool="valkeyduet",pair="west"} 0\n', text)

    def test_pair_must_be_safe_in_a_label_and_filename(self):
        for key in ("../x", "bad\nvalue", 'a"b', "", "a" * 1000):
            self.assertEqual(self.collect("pass", pair=key).returncode, 2)
        self.assertFalse(list(self.base.glob("*.prom")))

    def test_lock_symlink_is_rejected_without_creating_a_target(self):
        outside = self.base / "other"
        lock = self.base / ("." + self.dest.name + ".lock")
        lock.symlink_to(outside)
        p = self.collect("print(%r)" % json.dumps(sample(True)))
        self.assertEqual(p.returncode, 2)
        self.assertFalse(outside.exists())
        self.assertFalse(self.dest.exists())

    def test_overlap_does_not_publish_a_partial_or_outdated_result(self):
        self.dest.write_text("current")
        with (self.base / ("." + self.dest.name + ".lock")).open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.collect("pass").returncode, 2)
        self.assertEqual(self.dest.read_text(), "current")

    def test_three_etcd_voters_are_published_as_three_nodes(self):
        self.cli = self.base / "etcdduet"
        self.dest = self.base / "duet_etcdduet_west.prom"
        check = dict(
            schema=1,
            tool="etcdduet",
            healthy=True,
            nodes={"local": True, "peer": True, "other": True},
            reasons=[],
            metrics={
                "certificate_expiration_timestamp_seconds": 4000000000,
                "lag_entries": 0,
                "local_lead": 0,
            },
        )
        p = self.collect("print(%r)" % json.dumps(check))
        self.assertEqual(p.returncode, 0, p.stderr)
        for node in ("local", "peer", "other"):
            self.assertIn('duet_node_up{tool="etcdduet",pair="west",node="%s"} 1\n' % node, self.dest.read_text())
        check.update(healthy=False, reasons=["other_unavailable"], nodes=dict(check["nodes"], other=False))
        p = self.collect("print(%r)\nraise SystemExit(1)" % json.dumps(check))
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertIn('node="other"} 0\n', self.dest.read_text())
        self.assertIn('duet_fault{tool="etcdduet",pair="west",reason="other_unavailable"} 1\n', self.dest.read_text())

    def test_sqlite_archive_components_have_distinct_meanings(self):
        self.cli = self.base / "sqliteduet"
        self.dest = self.base / "duet_sqliteduet_west.prom"
        check = dict(
            schema=1,
            tool="sqliteduet",
            healthy=True,
            reasons=[],
            nodes={"receipt": True, "snapshot": True},
            metrics={"snapshot_bytes": 8192, "age_seconds": 60},
        )
        result = self.collect("print(%r)" % json.dumps(check))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('duet_sqliteduet_age_seconds{tool="sqliteduet",pair="west"} 60', self.dest.read_text())
        self.assertIn(
            'duet_component_ok{tool="sqliteduet",pair="west",component="receipt"} 1', self.dest.read_text()
        )
        self.assertNotIn("duet_node_up", self.dest.read_text())
        check.update(healthy=False, reasons=["snapshot_stale"])
        self.assertEqual(self.collect("print(%r)\nraise SystemExit(1)" % json.dumps(check)).returncode, 1)
        check["reasons"] = ["a_private_path"]
        self.assertEqual(self.collect("print(%r)\nraise SystemExit(1)" % json.dumps(check)).returncode, 2)
        self.assertNotIn("a_private_path", self.dest.read_text())

    def test_transfer_reports_have_strict_counts_and_endpoint_labels(self):
        cases = [
            (
                "gitduet",
                "source_refs missing_refs retained_refs different_refs",
                "different_refs",
                "different_refs",
            ),
            ("ociduet", "manifests blobs total_bytes missing_objects", "missing_objects", "missing_objects"),
            (
                "couchduet",
                "source_docs target_docs attachments tombstones body_bytes conflicts pending_docs retained_docs",
                "pending_changes",
                "pending_docs",
            ),
            (
                "s3duet",
                "source_objects target_objects source_bytes retained_objects pending_objects conflicting_objects",
                "conflicting_objects",
                "conflicting_objects",
            ),
            (
                "natsduet",
                "source_messages target_messages source_bytes pending_messages",
                "pending_messages",
                "pending_messages",
            ),
        ]
        for tool, fields, reason, drift in cases:
            with self.subTest(tool=tool):
                self.cli = self.base / tool
                self.dest = self.base / ("duet_" + tool + "_west.prom")
                payload = dict(
                    schema=1,
                    tool=tool,
                    healthy=True,
                    nodes={"a": True, "b": True},
                    reasons=[],
                    metrics=dict.fromkeys(fields.split(), 0),
                )

                def probe(rc, payload=payload):
                    return self.collect("print(%r)\nraise SystemExit(%d)" % (json.dumps(payload), rc))

                p = probe(0)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn('duet_node_up{tool="%s",pair="west",node="a"} 1' % tool, self.dest.read_text())
                self.assertNotIn("Measurement from", self.dest.read_text())
                payload["metrics"][drift] = 1
                self.assertEqual(probe(0).returncode, 2, "must reject a contradictory healthy report")
                payload.update(healthy=False, reasons=[reason])
                self.assertEqual(probe(1).returncode, 1)
                self.assertIn('reason="%s"} 1' % reason, self.dest.read_text())
                payload["reasons"] = ["private_document_name"]
                self.assertEqual(probe(1).returncode, 2)
                self.assertNotIn("private_document_name", self.dest.read_text())

    def test_healthy_requires_the_same_number_of_items_on_both_sides(self):
        from duet_lab.arena import LabError
        from duet_lab.protocol import METRICS, validate_check

        for tool, key in (
            ("s3duet", "target_objects"),
            ("natsduet", "target_messages"),
            ("couchduet", "target_docs"),
        ):
            with self.subTest(tool=tool):
                metrics = dict.fromkeys(METRICS[tool], 0)
                metrics[key] = 1
                with self.assertRaises(LabError):
                    validate_check(
                        tool,
                        0,
                        dict(
                            schema=1,
                            tool=tool,
                            healthy=True,
                            nodes={"a": True, "b": True},
                            reasons=[],
                            metrics=metrics,
                        ),
                    )

    def test_every_allowed_metric_has_a_specific_help_message(self):
        from duet_lab.collect import HELP
        from duet_lab.protocol import METRICS

        self.assertEqual(len(METRICS), 12)
        for tool, fields in METRICS.items():
            for field in fields:
                self.assertIn("duet_%s_%s" % (tool, field), HELP)
