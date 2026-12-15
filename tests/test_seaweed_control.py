"""Keep the interrupted filer drill reproducible without requiring a particular loss count."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from duet_lab import __main__ as cli
from duet_lab import seaweed_control as sw
from duet_lab.arena import LabError
from duet_lab.report import ROOT
from duet_lab.sources import read_pins

PIN = read_pins(ROOT / "engines.lock.json")["seaweedfs"]


class StopAndResume(unittest.TestCase):
    def test_never_accept_partial_or_redirected_lists(self):
        directory = "/topics/.system/log/"
        page = dict(
            Path=directory[:-1],
            ShouldDisplayLoadMore=False,
            Entries=[{"FullPath": directory + "2026-12-15"}],
        )

        def listing(data):
            return sw.paths(json.dumps(data).encode(), directory, sw.DAY)

        self.assertEqual(listing(page), [directory + "2026-12-15"])
        for change in (
            {"Path": "/wrong"},
            {"ShouldDisplayLoadMore": True},
            {"ShouldDisplayLoadMore": 0},
            {"Entries": [{"FullPath": "http://other.example/file"}]},
            {"Entries": [{"FullPath": directory + "../bad"}]},
            {"Entries": page["Entries"] * 2},
            {"Entries": [{"FullPath": directory + "2026-12-15?x"}]},
        ):
            with self.subTest(change=change), self.assertRaises(LabError):
                listing(dict(page, **change))
        self.assertEqual(listing(dict(page, Entries=None)), [])

    def test_read_only_logs_from_this_pair_and_require_unambiguous_names(self):
        day = "/topics/.system/log/2026-12-15"
        name = day + "/01-20.80000001"

        def get(node, path, *, listing=False):
            self.assertEqual(node, "a")
            if path == name:
                self.assertFalse(listing)
                return b"x tx-00000002 x tx-00000002\\0 tx-00000003 "
            self.assertTrue(listing)
            objects = {"/topics/.system/log/": day, day + "/": name}
            return json.dumps(
                dict(Path=path[:-1], ShouldDisplayLoadMore=False, Entries=[{"FullPath": objects[path]}])
            ).encode()

        self.assertEqual(sw.logged(get), [2, 3])
        with self.assertRaises(LabError):
            sw.logged(lambda *a, **kw: b'{"Entries":null}')

    def test_output_path_is_checked_before_creating_a_sandbox(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "taken"
            out.write_bytes(b"old")
            with (
                mock.patch("sys.argv", ["duet-lab", "compare-seaweedfs", "--json", str(out)]),
                mock.patch.object(cli, "preflight") as start,
                mock.patch("sys.stderr"),
                self.assertRaises(SystemExit) as err,
            ):
                cli.main()
            self.assertEqual(err.exception.code, 2)
            start.assert_not_called()
            self.assertEqual(out.read_bytes(), b"old")

    def test_container_operations_use_only_inspected_ids(self):
        trial = mock.Mock()
        trial.a.name.side_effect = lambda node: "run-" + node
        trial.a.ids = {"run-a": "c" * 64, "run-a-sync": "d" * 64, "run-b-sync": "e" * 64}
        sw.container(trial, "kill", "a-sync", "a")
        trial.a.docker.assert_called_once_with("kill", "d" * 64, "c" * 64)
        for action, node in (("kill", "b"), ("start", "missing"), ("rm", "a"), ("kill", "b-sync")):
            with self.subTest(action=action, node=node), self.assertRaises(LabError):
                sw.container(trial, action, node)
        self.assertEqual(trial.a.docker.call_count, 1)

    def test_restored_heartbeat_does_not_hide_payload_loss(self):
        self.assertEqual(sw.present(lambda node, path: b"v1" if path.endswith("01") else None, "b"), [1])
        with self.assertRaises(LabError):
            sw.present(lambda node, path: b"wrong", "b")
        with self.assertRaises(LabError):
            sw.present(lambda node, path: b"", "b")

    def test_supplementary_records_cover_isolation_method_and_signer_failures(self):
        sample = json.loads((ROOT / "examples/seaweed-operations.json").read_text())
        self.assertEqual(sample["source"], PIN["commit"])
        self.assertEqual(sample["image"], PIN["image"])
        modes = ["live", "early", "partial", "late", "stop"]
        experiments = sample["experiments"]
        self.assertEqual(len(experiments), 4)
        self.assertEqual([g["isolation"] for g in experiments], ["pause_b"] * 3 + ["link_cut"])
        for index, g in enumerate(experiments):
            self.assertEqual([r["mode"] for r in g["runs"]], modes)
            for run, logged, read in zip(
                g["runs"], [0, 0, 7, 12, 0], [12, 12 if index == 3 else 2, 7, 12, 2]
            ):
                self.assertEqual(run["visible_ids"], list(range(1, logged + 1)))
                self.assertEqual(run["b_before"], [1, 2])
                self.assertEqual(run["a_after"], list(range(1, 13)))
                self.assertEqual(len(run["b_after"]), 2)
                self.assertEqual(run["b_after"], [list(range(1, read + 1))] * 2)
                if index == 2:
                    expected = int(read < 12)
                    self.assertEqual(run["collector_exits"], [expected, 2, 2, expected])
                    self.assertEqual(run["collector_success"], [True, False, False, True])
                    if run["mode"] != "live":
                        self.assertEqual(run["stop_exit"], 0 if run["mode"] == "stop" else 137)
                        self.assertEqual(run["offline_missing"], 10)
                        self.assertIs(run["b_write_denied"], True)

    def test_known_fixtures_require_the_later_two_samples_and_physical_reads(self):
        for file in ("seaweed.json", "seaweed.linux.json"):
            record = json.loads((ROOT / "examples" / file).read_text())
            sw.check_recording(record, PIN)
            for path, new in [
                (("source",), "0" * 40),
                (("image",), "unreviewed"),
                (("runs", 1, "baseline"), [1]),
                (("runs", 1, "status_before"), 0),
                (("runs", 0, "restarted"), True),
                (("runs", 2, "logged"), list(range(1, 13))),
                (("runs", 2, "resumed"), list(range(1, 13))),
                (("runs", 2, "samples", 0, "b"), [1, 2, 2]),
                (("runs", 2, "samples", -1, "age_seconds"), True),
                (("runs", 2, "samples", -1, "verification_exit"), 0),
                (("runs", 2, "samples", -1, "after_ms"), 0),
                (("runs", 3, "samples", 0, "a"), [1, 2]),
                (("runs", 3, "samples", 0, "only_a"), 1),
                (("runs", 3, "samples", 0, "advanced"), False),
                (("runs", 3, "samples", 0, "b"), [1, 2, 13]),
                (("runs", 3, "samples", 0, "extra"), "unknown"),
            ]:
                broken = copy.deepcopy(record)
                obj = broken
                for part in path[:-1]:
                    obj = obj[part]
                obj[path[-1]] = new
                with self.subTest(path=path), self.assertRaises(LabError):
                    sw.check_recording(broken, PIN)


if __name__ == "__main__":
    unittest.main()
