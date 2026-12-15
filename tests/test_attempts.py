"""Show what a client can conclude from a partial reply and each node's actual contents."""

import copy
import json
import unittest
from unittest import mock

from duet_lab import attempts
from duet_lab.arena import LabError
from duet_lab.report import ROOT


class Attempts(unittest.TestCase):
    def test_compare_each_inspected_set_separately_with_the_journals(self):
        for va, vb, both, one in [
            (True, False, "partial", "absent"),
            (True, True, "present", "present"),
            (False, False, "absent", "absent"),
            (False, True, "partial", "present"),
        ]:
            s = dict(a=["v1", "v2"] if va else ["v1"], b=["v1", "v2"] if vb else ["v1"])
            self.assertEqual(attempts.reconcile(s), dict(both=both, b_only=one))
        with self.assertRaises(LabError):
            attempts.reconcile(dict(a=["v1", "bad"], b=["v1"]))

    def test_only_two_clear_outcomes_arm_the_interruption(self):
        trial = mock.Mock(engine="valkey")
        trial.a.docker.side_effect = ["OK\n1", "OK\n0", "OK", "OK\n2"]
        self.assertEqual(attempts.write(trial, 1), "WAIT 1")
        self.assertEqual(attempts.write(trial, 2), "WAIT 0")
        for _ in range(2):
            with self.assertRaises(LabError):
                attempts.write(trial, 2)
        self.assertEqual(trial.a.docker.call_args.kwargs["stdin"], "SET tx-2 v2\nWAIT 1 100\n")

    def test_refuse_to_call_unrelated_failures_an_ambiguous_insert(self):
        trial = mock.Mock(engine="clickhouse")
        for rc, stderr in [
            (63, "Code: 319. Different failure"),
            (0, "Code: 319. UNKNOWN_STATUS_OF_INSERT"),
            (4, "Code: 123. UNKNOWN_STATUS_OF_INSERT"),
            (21, "not started"),
        ]:
            with (
                mock.patch.object(attempts, "run", return_value=mock.Mock(returncode=rc, stderr=stderr)),
                self.assertRaises(LabError),
            ):
                attempts.write(trial, 2)

    def test_recordings_replay_offline_and_reject_changed_conditions(self):
        for name in ("attempts.json", "attempts.linux.json"):
            data = json.loads((ROOT / "examples" / name).read_bytes())
            with (
                mock.patch.object(attempts, "preflight", side_effect=AssertionError),
                mock.patch.object(attempts, "load_source", side_effect=AssertionError),
            ):
                self.assertEqual(attempts.validate(data), 8)
            for path, change in [
                (("schema",), True),
                (("pairs", 1, "source"), "0" * 40),
                (("pairs", 0, "response"), "WAIT 1"),
                (("pairs", 0, "baseline", "b"), ["v1", "v2"]),
                (("pairs", 1, "elapsed_ms"), True),
                (("pairs", 1, "samples", 1, "b"), ["v1", "v2"]),
                (("pairs", 0, "samples", 2, "healthy"), False),
                (("pairs", 0, "samples", 3, "a"), ["v1", "wrong"]),
                (("pairs", 0, "samples", 3, "extra"), "private"),
                (("pairs", 1, "samples", 0, "observation", "both"), "not-checked"),
            ]:
                altered = copy.deepcopy(data)
                ref = altered
                for key in path[:-1]:
                    ref = ref[key]
                ref[path[-1]] = change
                with self.subTest(path=path), self.assertRaises(LabError):
                    attempts.validate(altered)
