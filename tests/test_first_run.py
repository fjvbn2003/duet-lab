"""A new user can test recovery without a live server, a package manager or credentials."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from duet_lab import __main__ as cli
from duet_lab import bundle


class FirstRun(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Duet 첫 실습 ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.archive = self.home / "duet-tools.tar"
        self.canary = self.home / "unauthorized"
        self.fixture = (
            "from pathlib import Path\nPath(" + repr(str(self.canary)) + ").touch()\n"
        ).encode()
        self.pins = {
            "sqliteduet": dict(commit="1" * 40, files={"bin/sqliteduet": bundle.sha(self.fixture)})
        }
        _, files = bundle.layout(self.pins)
        self.good = bundle.encode({**files, "bin/sqliteduet": self.fixture})
        self.archive.write_bytes(self.good)
        self.addCleanup(lambda: self.assertFalse(self.canary.exists()))

    def run_cli(self, *args, code=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            mock.patch("sys.argv", ["duet-lab", *map(str, args)]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            try:
                result = cli.entrypoint()
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, code, stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())
        return stdout.getvalue(), stderr.getvalue()

    def test_missing_input_does_not_use_the_network(self):
        path = self.home / "missing.tar"
        with mock.patch.object(bundle, "fetch", side_effect=AssertionError("unexpected download")):
            out, err = self.run_cli("doctor", "--archive", path, "--json", code=1)
            self.assertFalse(json.loads(out)["ready"])
            self.assertIn("duet-tools.tar", out)
            self.assertEqual(err, "")
            _, err = self.run_cli("demo", "--archive", path, code=1)
            self.assertIn("--fetch", err)

    def test_a_different_bundle_never_runs_even_when_it_is_internally_consistent(self):
        with mock.patch("subprocess.run", side_effect=AssertionError("unverified client")):
            self.run_cli("demo", "--archive", self.archive, code=1)
            self.run_cli("doctor", "--archive", self.archive, "--json", code=1)
            with mock.patch.object(bundle, "fetch", return_value=self.fixture):
                self.run_cli("demo", "--fetch", code=1)

    def test_doctor_checks_the_exact_client_without_running_it(self):
        with (
            mock.patch.object(bundle, "inventory", return_value=self.pins),
            mock.patch("subprocess.run", side_effect=AssertionError("unexpected")),
        ):
            out, err = self.run_cli("doctor", "--archive", self.archive, "--json")
            value = json.loads(out)
            self.assertTrue(value["ready"])
            self.assertEqual(value["tool"], "sqliteduet")
            self.assertEqual(value["sha256"], bundle.sha(self.good))
            self.assertEqual(err, "")
            self.archive.write_bytes(self.good[:-1])
            self.run_cli("doctor", "--archive", self.archive, "--json", code=1)

    def test_local_requirements_are_specific_to_each_tool(self):
        real = bundle.inventory(None)
        fake = {
            name: dict(commit="2" * 40, files={f: bundle.sha(b"x") for f in lock["files"]})
            for name, lock in real.items()
        }
        _, meta = bundle.layout(fake)
        self.archive.write_bytes(
            bundle.encode({**meta, **{f: b"x" for name in fake for f in fake[name]["files"]}})
        )
        with (
            mock.patch.object(bundle, "inventory", return_value=fake),
            mock.patch.dict(os.environ, {"PATH": ""}, clear=True),
        ):
            for name in real:
                blocked = name in (
                    "pgduet",
                    "valkeyduet",
                    "etcdduet",
                    "clickduet",
                    "mariaduet",
                    "weedduet",
                    "gitduet",
                )
                out, _ = self.run_cli(
                    "doctor", "--archive", self.archive, "--tool", name, "--json", code=int(blocked)
                )
                report = json.loads(out)
                self.assertEqual(report["tool"], name)
                self.assertEqual(report["ready"], not blocked)
                self.assertEqual(report["scope"], "local_only")
                self.assertEqual(bool(report["missing"]), blocked)

    def test_demo_cli_does_not_accept_a_database_or_ambiguous_source(self):
        self.run_cli("demo", "--archive", self.archive, "--fetch", code=2)
        self.run_cli("demo", str(self.home / "user.db"), code=2)
        self.run_cli("demo", "--fe", code=2)

    def test_only_isolated_python_runs_for_the_local_drill(self):
        from duet_lab import first_run

        with (
            mock.patch.object(
                first_run.subprocess, "run", side_effect=first_run.subprocess.TimeoutExpired("test", 1)
            ) as start,
            mock.patch.object(bundle, "inventory", return_value=self.pins),
        ):
            _, err = self.run_cli("demo", "--archive", self.archive, code=1)
            self.assertIn("time", err.lower())
            self.assertEqual(start.call_args.args[0][:4], [sys.executable, "-I", "-B", "-S"])
            self.assertNotIn("PATH", start.call_args.kwargs["env"])
            self.assertFalse(Path(start.call_args.kwargs["cwd"]).exists())
