"""Boundary cases in the isolated order experiment, with no Docker dependency."""
import importlib
import json
import subprocess
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


@contextmanager
def load():
    example = Path(__file__).resolve().parents[1] / "examples" / "approved_route"
    with patch.object(sys, "path", [str(example)] + sys.path), patch.dict(sys.modules):
        for name in ("config", "rehearse", "postgres", "check_drain"):
            sys.modules.pop(name, None)
        yield importlib.import_module("check_drain")


def reply(code, reasons, both=True):
    payload = {"healthy": not reasons, "nodes": {"a": True, "b": both}, "reasons": reasons}
    return subprocess.CompletedProcess([], code, json.dumps(payload), "")


class DrainExample(unittest.TestCase):
    def test_accept_only_the_expected_check_on_two_nodes(self):
        pair = SimpleNamespace(root=Path("/tmp"), env={}, tool=["trial", "--config", "/dev/null"])
        cases = [
            (0, [], True, False, True),
            (1, ["a_app_sessions"], True, True, True),
            (0, [], True, True, False),
            (1, ["a_app_sessions"], True, False, False),
            (1, ["b_prepared_transactions"], True, True, False),
            (1, ["a_app_sessions", "b_drain_check"], True, True, False),
            (1, ["a_app_sessions"], False, True, False),
            (0, ["a_app_sessions"], True, True, False),
            (2, ["a_app_sessions"], True, True, False),
        ]
        with load() as trial:
            for code, faults, both, opened, valid in cases:
                with self.subTest(faults=faults, opened=opened, code=code, both=both):
                    with patch.object(subprocess, "run", return_value=reply(code, faults, both)) as execute:
                        if valid:
                            self.assertEqual(trial.probe(pair, opened)["reasons"], faults)
                        else:
                            with self.assertRaises(RuntimeError):
                                trial.probe(pair, opened)
                        self.assertEqual(execute.call_args.args[0], pair.tool + [
                            "check", "--json", "--app-role", "app", "--writer", "none", "--check-drain",
                        ])

    def test_invalid_observation_must_stop_without_printing_the_reply(self):
        pair = SimpleNamespace(root=Path("/tmp"), env={}, tool=["trial"])
        with load() as trial:
            for body in ("SECRET", "null", "{}", '{"healthy": 1, "reasons": [], "nodes":{"a":true,"b":true}}'):
                result = subprocess.CompletedProcess([], 0, body, "")
                with patch.object(subprocess, "run", return_value=result):
                    with self.assertRaises(RuntimeError) as raised:
                        trial.probe(pair, False)
                    self.assertNotIn("SECRET", str(raised.exception))

    def test_a_preexisting_report_never_starts_a_trial(self):
        with load() as trial, patch.object(trial, "Pair") as duo:
            args = ["--pgduet", ".", "--major", "16", "--report", __file__]
            with patch("sys.stderr"), self.assertRaises(SystemExit) as raised:
                trial.main(args)
            self.assertEqual(raised.exception.code, 2)
            duo.assert_not_called()
