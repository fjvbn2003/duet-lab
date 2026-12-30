"""A portable restore replay must expose only verified synthetic observations."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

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

    def test_snapshot_example_has_the_same_byte_count_and_different_contents_on_both_hosts(self):
        for data in (self.data, report.read_recording(ROOT / "examples" / "restores.linux.json")):
            (drill,) = (item for item in data["drills"] if item["engine"] == "etcd")
            first, second = drill["restores"]
            self.assertEqual([(s["bytes"], s["records"]) for s in (first, second)], [(20512, 2), (20512, 4)])
            self.assertNotEqual(first["sha256"], second["sha256"])

    def test_display_id_03_names_the_key_file_or_row_used_by_the_fixture(self):
        from duet_lab.events import EventTrial

        for engine in ("etcd", "valkey", "seaweedfs", "postgres", "mariadb", "clickhouse"):
            with self.subTest(engine=engine):
                trial = EventTrial(Mock(engine=engine), Path("unused"), "unused")
                trial.query = Mock(return_value="OK")
                trial.filer = Mock()
                trial.write_event(3)
                if engine == "seaweedfs":
                    trial.filer.assert_called_once_with("a", "v3", filename="3.txt")
                elif engine in ("etcd", "valkey"):
                    op, key = ("put", "event/3") if engine == "etcd" else ("SET", "event:3")
                    trial.query.assert_called_once_with("a", op, key, "v3")
                else:
                    table = "events" if engine == "postgres" else "app.events"
                    trial.query.assert_called_once_with("a", f"INSERT INTO {table} VALUES (3, 'v3')")
