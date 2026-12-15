"""Recovery is a disposable experiment. No live addresses or real backups."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from duet_lab import restore
from duet_lab.arena import Arena, LabError
from duet_lab.events import columns

ROOT = Path(__file__).resolve().parents[1]
EVENTS = {i: f"v{i}".encode() for i in range(1, 5)}
FIRST = {1: b"v1", 2: b"v2"}


class Restore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_restore_command_never_accepts_an_external_source_or_target(self):
        for args in (
            ["--help"],
            ["valkey", "--source-dir", "/tmp"],
            ["valkey", "--to", "existing"],
            ["http://other"],
        ):
            p = subprocess.run(
                [sys.executable, ROOT / "duet-lab", "restore", *args],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if args == ["--help"]:
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn("etcd", p.stdout)
                self.assertIn("disposable", p.stdout)
            else:
                self.assertEqual(p.returncode, 2)
                self.assertNotIn("Traceback", p.stderr)

    def test_artifact_is_private_regular_nonempty_and_bounded(self):
        src = self.root / "db"
        src.touch()
        with self.assertRaises(LabError):
            restore.Artifact.capture(src)
        src.write_bytes(b"snapshot")
        artifact = restore.Artifact.capture(src)
        self.assertEqual(src.stat().st_mode & 0o777, 0o600)
        self.assertEqual(artifact.size, 8)
        artifact.check()
        src.write_bytes(b"tampered")
        with self.assertRaisesRegex(LabError, "changed"):
            artifact.check()
        src.unlink()
        src.symlink_to(self.root / "other")
        (self.root / "other").write_bytes(b"snapshot")
        with self.assertRaises((LabError, OSError)):
            artifact.check()
        src.unlink()
        os.mkfifo(src)
        with self.assertRaises(LabError):
            restore.Artifact.capture(src)
        src.unlink()
        with src.open("wb") as f:
            f.truncate(restore.MAX_BYTES + 1)
        with self.assertRaises(LabError):
            restore.Artifact.capture(src)

    def test_exact_record_parsing_detects_duplicates_truncation_and_changed_payloads(self):
        self.assertEqual(columns("1\t7631\n2\t7632"), FIRST)
        self.assertEqual(columns("1\t763120"), {1: b"v1 "})
        for raw in (
            "1\t76\n1\t76",
            "01\t7631",
            "2\t7",
            "1\t 7631",
            "1\t7631|v1",
            "1\t",
            "1\t7631\nunexpected",
        ):
            with self.subTest(raw=raw), self.assertRaises(LabError):
                columns(raw)

    def test_isolated_container_requires_label_no_network_and_expected_id(self):
        arena = Arena(self.root, "postgres")
        name = arena.name("restore")
        info = {
            "Id": "1" * 64,
            "Name": "/" + name,
            "HostConfig": {"NetworkMode": "none", "Privileged": False, "PortBindings": {}},
            "Config": {"Labels": dict([arena.label.split("=", 1)])},
        }
        self.assertTrue(arena.owns(info))
        for change in (
            {"NetworkMode": "bridge"},
            {"Privileged": True},
            {"PortBindings": {"1234/tcp": [{}]}},
        ):
            self.assertFalse(arena.owns({**info, "HostConfig": {**info["HostConfig"], **change}}))
        self.assertFalse(arena.owns({**info, "Config": {"Labels": {}}}))
        self.assertFalse(arena.owns({**info, "Name": "/" + arena.name("external")}))
        arena.ids[name] = "9" * 64
        self.assertFalse(arena.owns(info))

    def test_failure_in_scratch_environment_removes_only_verified_id(self):
        target = restore.Isolated(self.root, "postgres", "example@sha256:" + "1" * 64)
        names = []

        def docker(*args, **kwargs):
            names.append(args)
            if args[0] == "create":
                self.assertIn("--network", args)
                self.assertEqual(args[args.index("--network") + 1], "none")
                self.assertNotIn("-p", args)
                self.assertIn(target.a.label, args)
                return "3" * 64
            if args[0:2] == ("container", "inspect"):
                return json.dumps(
                    [
                        {
                            "Id": "3" * 64,
                            "Name": "/" + target.a.name("restore"),
                            "HostConfig": {
                                "NetworkMode": "none",
                                "Privileged": False,
                                "PortBindings": {},
                            },
                            "Config": {"Labels": dict([target.a.label.split("=", 1)])},
                        }
                    ]
                )
            return ""

        target.a.docker = docker
        with self.assertRaisesRegex(LabError, "failed synthetic"):
            with target:
                self.assertEqual(target.create(), "3" * 64)
                raise LabError("failed synthetic")
        self.assertIn(("rm", "-fv", "3" * 64), names)

    def simulated(self, alter=None, corrupt=False):
        calls = []
        pair = MagicMock()
        pair.__enter__.return_value.prefix = "synthetic"
        pair.__exit__.side_effect = lambda *args: calls.append("remove pair")
        source = MagicMock()
        state = {}

        def write(i):
            state[i] = EVENTS[i]
            calls.append(f"ack {i}")

        source.write_event.side_effect = write
        cut = [False]
        source.cut.side_effect = lambda: cut.__setitem__(0, True)
        source.heal.side_effect = lambda: cut.__setitem__(0, False)
        source.probe.side_effect = lambda: dict(healthy=not cut[0])
        source.events.side_effect = lambda node: dict(FIRST if cut[0] and node == "b" else state)

        def save(path):
            path.write_bytes(bytes(state))
            calls.append(f"backup {len(state)}")

        source.backup.side_effect = save

        def read(artifact):
            self.assertIn("remove pair", calls)
            calls.append("restore")
            restored = {i: EVENTS[i] for i in artifact.path.read_bytes()}
            if corrupt:
                artifact.path.write_bytes(b"bad copy")
            return alter if alter is not None else restored

        with (
            patch.object(restore, "Arena", return_value=pair),
            patch.object(restore, "EventTrial", return_value=source),
            patch.object(restore, "Isolated") as isolated,
        ):
            isolated.return_value.__enter__.return_value.read.side_effect = read
            result = restore.drill(self.root, "postgres", Path("pgduet"), "image")
        self.assertEqual(
            calls,
            [
                "ack 1",
                "ack 2",
                "backup 2",
                "ack 3",
                "ack 4",
                "backup 4",
                "remove pair",
                "restore",
                "restore",
            ],
        )
        source.verify.assert_called_once()
        source.cut.assert_called_once()
        source.heal.assert_called_once()
        return result

    def test_healthy_restoration_of_old_copy_still_omits_two_writes(self):
        report = self.simulated()
        self.assertEqual(report["acknowledged"], 4)
        self.assertEqual(report["partitioned"]["b"]["missing"], 2)
        self.assertEqual(report["reconnected"]["exceptions"], 0)
        old, new = report["restores"]
        self.assertEqual((old["records"], old["missing"], new["records"], new["missing"]), (2, 2, 4, 0))
        self.assertTrue(report["verified"])
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_each_stage_checks_both_single_node_views_against_the_full_comparison(self):
        seen = []
        inspect = restore.ledger.inspect_survivor

        def audit(*args, **kwargs):
            result = inspect(*args, **kwargs)
            seen.append((result["window"], result["node"], result["exceptions"]))
            return result

        with patch.object(restore.ledger, "inspect_survivor", side_effect=audit):
            self.simulated()
        self.assertEqual(
            seen,
            [
                ("partitioned", "a", 0),
                ("partitioned", "b", 2),
                ("reconnected", "a", 0),
                ("reconnected", "b", 0),
                ("restored", "a", 2),
                ("restored", "b", 0),
            ],
        )

    def test_single_node_disagreement_stops_the_drill(self):
        inspect = restore.ledger.inspect_survivor

        def mismatch(*args, **kwargs):
            report = inspect(*args, **kwargs)
            report[report["node"]]["records"] += 1
            return report

        with patch.object(restore.ledger, "inspect_survivor", side_effect=mismatch):
            with self.assertRaisesRegex(LabError, "single-node"):
                self.simulated()

    def test_live_ledger_cannot_be_satisfied_by_a_different_pair_of_rows(self):
        with self.assertRaises(LabError):
            self.simulated(alter={1: b"v1", 3: b"v3"})

    def test_modified_artifact_during_restore_invalidates_results(self):
        with self.assertRaises(LabError):
            self.simulated(corrupt=True)


class Fixtures(unittest.TestCase):
    def test_etcd_empty_range_is_not_a_parse_error(self):
        from duet_lab.events import etcd_rows

        self.assertEqual(etcd_rows('{"header":{"revision":1}}'), {})
        self.assertEqual(
            etcd_rows('{"count":1,"kvs":[{"key":"ZXZlbnQvMQ==","value":"djE="}]}'), {1: b"v1"}
        )
        for data in (
            "{}",
            '{"count":1}',
            '{"kvs":[],"count":1}',
            '{"more":true,"count":0}',
            '{"count":1,"kvs":[{"key":"c2VjcmV0","value":"djE="}]}',
            '{"count":1,"kvs":[{"key":"ZXZlbnQvMQ==","value":"$"}]}',
        ):
            with self.subTest(data=data), self.assertRaises(LabError):
                etcd_rows(data)

    def test_restore_requires_complete_independent_filer_entries(self):
        from duet_lab.events import filenames

        entry = {"FullPath": "/events/2.txt", "FileSize": 2}
        data = {"Path": "/events", "Entries": [entry]}
        self.assertEqual(filenames(json.dumps(data)), {2: 2})
        for change in (
            {"Path": "/private"},
            {"ShouldDisplayLoadMore": True},
            {"Entries": [entry, entry]},
            {"Entries": [{**entry, "FullPath": "/events/../1.txt"}]},
            {"Entries": [{**entry, "FileSize": True}]},
            {"Entries": [{**entry, "FileSize": 100}]},
        ):
            with self.subTest(change=change), self.assertRaises(LabError):
                filenames(json.dumps({**data, **change}))

    def test_verify_must_preserve_the_existing_file_mode(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "temp"
            path.write_bytes(b"snapshot")
            artifact = restore.Artifact.capture(path)
            path.chmod(0o400)
            artifact.check()
            self.assertEqual(path.stat().st_mode & 0o777, 0o400)

    def test_reject_multiple_hardlinks_before_changing_artifact_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            original = Path(d) / "original"
            original.write_bytes(b"snapshot")
            original.chmod(0o644)
            path = Path(d) / "copy"
            os.link(original, path)
            with self.assertRaises(LabError):
                restore.Artifact.capture(path)
            self.assertEqual(original.stat().st_mode & 0o777, 0o644)
