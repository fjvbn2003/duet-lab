"""An isolated process can exit long before its first successful read."""

import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from duet_lab import isolated
from duet_lab.arena import LabError


class Startup(unittest.TestCase):
    def setUp(self):
        self.node = isolated.Isolated(Path.cwd(), "mariadb", "example")
        self.node.a.docker = Mock(side_effect=self.docker)
        self.state = "running 0 false"
        self.cid = "a" * 64
        self.elapsed = 0.0
        self.result = 1
        self.probes = []
        self.checks = []
        self.clock = Mock(monotonic=lambda: self.elapsed, sleep=self.pause)
        for name, fake in [("time", self.clock), ("run", self.probe)]:
            ctx = patch.object(isolated, name, fake)
            ctx.start()
            self.addCleanup(ctx.stop)

    def pause(self, seconds):
        self.assertGreater(seconds, 0)
        self.assertLessEqual(seconds, 2)
        self.elapsed += seconds

    def probe(self, args, **kwargs):
        self.assertEqual(args, ["docker", "exec", "-e", "MYSQL_PWD", self.cid, "mariadb", "ping"])
        self.assertEqual(kwargs["accept"], (0, 1, 2))
        self.assertLessEqual(kwargs["timeout"], 12)
        self.probes.append(self.elapsed)
        rc = self.result() if callable(self.result) else self.result
        return subprocess.CompletedProcess(args, rc, "raw data", "private diagnostic")

    def docker(self, *args, **kwargs):
        if args == ("start", self.cid):
            return ""
        self.assertEqual(
            args,
            (
                "container",
                "inspect",
                "--format",
                "{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}",
                self.cid,
            ),
        )
        self.assertLessEqual(kwargs["timeout"], 5)
        self.checks.append(self.elapsed)
        if isinstance(self.state, Exception):
            raise self.state
        return self.state

    def start(self):
        self.node.start(self.cid, "mariadb", "ping", options=("-e", "MYSQL_PWD"))

    def test_no_probe_for_one_shot_restore_helpers(self):
        self.node.start(self.cid)
        self.node.a.docker.assert_called_once_with("start", self.cid)
        self.assertFalse(self.probes)

    def test_no_inspect_on_immediate_success(self):
        self.result = 0
        self.start()
        self.assertEqual(self.probes, [0])
        self.assertFalse(self.checks)

    def test_normal_startup_and_retryable_exit_codes(self):
        results = iter([1, 2, 1, 0])
        self.result = lambda: next(results)
        self.start()
        self.assertEqual(len(self.probes), 4)
        self.assertLess(self.elapsed, 6)

    def test_exits_and_oom_kills_do_not_consume_the_deadline(self):
        for status in [
            "exited 0 false",
            "exited 7 false",
            "exited 137 true",
            "dead 1 false",
            "running 0 true",
        ]:
            with self.subTest(status=status):
                self.state = status
                with self.assertRaises(LabError) as failure:
                    self.start()
                message = str(failure.exception)
                for detail in ["mariadb", "probe exit 1", *status.split()]:
                    self.assertIn(detail, message)
                self.assertLess(self.elapsed, 10)
                self.assertNotIn("private", message)

    def test_malformed_state_and_inspect_errors_fail_without_leaking(self):
        for state in [
            "exited 1 false\nPASSWORD",
            "private 0 true",
            "running secret false",
            "running 0 false more",
            "running 0 SECRET",
            LabError("internal"),
        ]:
            with self.subTest(state=state):
                self.state = state
                with self.assertRaisesRegex(LabError, "Cannot confirm.*mariadb") as failure:
                    self.start()
                message = str(failure.exception)
                for secret in ["PASSWORD", "SECRET", "internal", "private", "secret", self.cid]:
                    self.assertNotIn(secret, message)

    def test_slow_server_reports_bounded_probes_and_last_state(self):
        self.result = 2
        with self.assertRaises(LabError) as failure:
            self.start()
        message = str(failure.exception)
        for detail in ["120", "running", "probe exit 2", str(len(self.probes)) + " probes"]:
            self.assertIn(detail, message)
        self.assertEqual(self.elapsed, 120)
        self.assertLessEqual(len(self.probes), 65)
        self.assertLessEqual(len(self.checks), 26)
        self.assertEqual(self.checks[-1], self.elapsed)
        for secret in ["raw data", "private diagnostic", self.cid, "MYSQL_PWD"]:
            self.assertNotIn(secret, message)

    def test_no_success_past_deadline(self):
        def late():
            self.elapsed = 121
            return 0

        self.result = late
        with self.assertRaisesRegex(LabError, "Timed out.*mariadb"):
            self.start()
        self.assertEqual(len(self.probes), 1)

    def test_unexpected_probe_errors_abort_immediately(self):
        def failed():
            raise LabError("restore readiness probe failed (exit 125)")

        self.result = failed
        with self.assertRaisesRegex(LabError, "probe failed"):
            self.start()
        self.assertEqual(len(self.probes), 1)


if __name__ == "__main__":
    unittest.main()
