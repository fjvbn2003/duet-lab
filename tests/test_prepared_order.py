"""An unresolved transaction can outlive its app connection."""
import importlib
import json
import subprocess
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


@contextmanager
def example():
    path = Path(__file__).resolve().parents[1] / "examples" / "approved_route"
    with patch.object(sys, "path", [str(path)] + sys.path), patch.dict(sys.modules):
        for name in ("config", "rehearse", "postgres", "check_drain", "check_prepared"):
            sys.modules.pop(name, None)
        yield importlib.import_module("check_prepared")


class PreparedOrder(unittest.TestCase):
    def test_no_implicit_grants_or_ambiguous_results(self):
        pair = SimpleNamespace(root=Path("/tmp"), env={}, tool=["trial", "--config", "/dev/null"])
        hold = ["a_prepared_transactions"]
        with example() as mod:
            for wait in (True, False):
                valid = dict(schema=1, tool="pgduet", nodes=dict(a=True, b=True),
                             healthy=not wait, reasons=hold if wait else [])
                code = int(wait)
                for changes, status, stderr in (
                    ({}, code, ""), ({}, 1 - code, ""), ({"healthy": int(not wait)}, code, ""),
                    ({"nodes": {"a": True}}, code, ""), ({"nodes": {"a": True, "b": 1}}, code, ""),
                    ({"reasons": ["b_prepared_transactions"]}, code, ""),
                    ({"reasons": ["a_app_sessions"]}, code, ""),
                    ({"reasons": [] if wait else hold}, code, ""),
                    ({"tool": "other"}, code, ""), ({"schema": True}, code, ""), ({}, code, "private"),
                ):
                    with self.subTest(wait=wait, changes=changes, status=status, stderr=bool(stderr)):
                        out = subprocess.CompletedProcess([], status, json.dumps(dict(valid, **changes)), stderr)
                        with patch.object(subprocess, "run", return_value=out) as execute:
                            if changes or status != code or stderr:
                                with self.assertRaises(RuntimeError) as fail:
                                    mod.drain(pair, wait)
                                self.assertNotIn("private", str(fail.exception))
                            else:
                                self.assertEqual(mod.drain(pair, wait), valid["reasons"])
                            self.assertEqual(execute.call_args.args[0], pair.tool + [
                                "check", "--json", "--app-role", "app", "--writer", "none", "--check-drain",
                            ])

    def test_malformed_reply_cannot_be_mistaken_for_a_disconnected_app(self):
        pair = SimpleNamespace(root=Path("/tmp"), env={}, tool=["trial"])
        with example() as mod:
            for body in ("private", "null", "{}", "[]", '{"healthy":true}'):
                out = subprocess.CompletedProcess([], 0, body, "")
                with patch.object(subprocess, "run", return_value=out):
                    with self.assertRaises(RuntimeError) as stop:
                        mod.drain(pair, False)
                    self.assertNotIn("private", str(stop.exception))

    def test_stop_before_creating_a_pair_if_the_destination_is_taken(self):
        with example() as mod, patch.object(mod, "Pair") as pair:
            with patch("sys.stderr"), self.assertRaises(SystemExit):
                mod.main(["--pgduet", ".", "--major", "16", "--report", __file__])
            pair.assert_not_called()

    def test_branch_names_cannot_supply_sql(self):
        with example() as mod:
            pair = Mock()
            for choice in ("", "commit;", "cancel", "COMMIT", None):
                with self.assertRaises(ValueError):
                    mod.replay(pair, choice)
                self.assertFalse(pair.mock_calls)
