"""A portable restore replay must expose only verified synthetic observations."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from duet_lab import report
from duet_lab.arena import LabError

ROOT = Path(__file__).resolve().parents[1]


class RecoveryView(unittest.TestCase):
    def setUp(self):
        self.data = report.read_recording(ROOT / "examples" / "restores.json")

    def test_portable_replay_shows_only_the_selected_measurements(self):
        page = report.render(self.data)
        self.assertIn("Which writes survived?", page)
        self.assertIn("복원", page)
        self.assertNotIn("@@RECORDING@@", page)
        self.assertIn(self.data["drills"][0]["restores"][0]["sha256"], page)

    def test_rejects_inconsistent_or_privacy_sensitive_fields(self):
        for path, value in [
            (("acknowledged",), True),
            (("acknowledged",), 4.0),
            (("source",), "local"),
            (("image",), "unverified:latest"),
            (("observed_at",), "yesterday"),
            (("duration_ms",), 0),
            (("engine",), "other"),
            (("verified",), 1),
            (("client_ids",), ["sensitive"]),
            (("restores", 0, "records"), 4),
            (("restores", 1, "missing"), 1),
            (("restores", 0, "sha256"), "X" * 64),
            (("restores", 0, "bytes"), 0),
            (("restores", 0, "path"), "/sensitive"),
            (("restores", 1, "restore_ms"), 2**53),
            (("partitioned", "matched"), 0),
            (("partitioned", "window"), "reconnected"),
            (("partitioned", "a", "records"), 4.0),
            (("partitioned", "b", "missing"), 0),
            (("reconnected", "exceptions"), 1),
            (("reconnected", "nodes_disagree"), 1),
            (("reconnected", "a", "changed"), 1),
            (("reconnected", "pair"), "wrong"),
        ]:
            data = copy.deepcopy(self.data)
            entry = data["drills"][0]
            for name in path[:-1]:
                entry = entry[name]
            entry[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(LabError):
                report.render(data)
        for change in (
            {"drills": []},
            {"schema": True},
            {"drills": self.data["drills"] * 2},
            {"docker": "</script><b>"},
        ):
            with self.assertRaises(LabError):
                report.render({**self.data, **change})

    def test_existing_report_is_preserved_before_any_container_is_started(self):
        import io

        from duet_lab.__main__ import main

        source = ROOT / "examples" / "restores.json"
        with (
            patch("sys.argv", ["duet-lab", "restore", "all", "--report", str(source)]),
            patch("duet_lab.__main__.exercise") as exercise,
        ):
            with patch("sys.stderr", new_callable=io.StringIO) as error, self.assertRaises(SystemExit):
                main()
            self.assertIn("exists", error.getvalue())
            exercise.assert_not_called()
        self.assertEqual(json.loads(source.read_bytes()), self.data)

    def test_published_evidence_covers_the_six_pinned_engines_on_two_hosts(self):
        pins = json.loads((ROOT / "engines.lock.json").read_text())
        self.assertIn("recovery.html?engine=", (ROOT / "docs" / "index.html").read_text())
        self.assertEqual(report.render(self.data), (ROOT / "docs" / "recovery.html").read_text())
        for data in (self.data, report.read_recording(ROOT / "examples" / "restores.linux.json")):
            self.assertEqual({item["engine"] for item in data["drills"]}, set(pins))
            self.assertIn("Which writes survived?", report.render(data))
            for item in data["drills"]:
                pin = pins[item["engine"]]
                self.assertEqual(item["source"], pin["commit"])
                self.assertEqual(item["image"], pin["image"])
