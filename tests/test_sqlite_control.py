"""Prove that an intermediate Litestream restore was actually observed."""

import copy
import json
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from duet_lab import controls
from duet_lab import sqlite_control as history
from duet_lab.arena import LabError
from duet_lab.report import read_recording


class History(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.db = self.root / "copy.db"

    def test_reads_rows_only_after_checks_on_closed_database(self):
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY)")
            conn.execute("INSERT INTO orders VALUES (5), (1)")
            conn.commit()
        self.assertEqual(history.inspect(self.db), [1, 5])
        for suffix in ("-wal", "-journal", "-shm"):
            path = self.root / (self.db.name + suffix)
            for linked in (False, True):
                if linked:
                    path.symlink_to("missing")
                else:
                    path.touch()
                with self.subTest(suffix=suffix, symlink=linked), self.assertRaises(LabError):
                    history.inspect(self.db)
                path.unlink()
        self.db.write_bytes(b"invalid database")
        with self.assertRaises(LabError):
            history.inspect(self.db)

    def test_untrusted_source_never_starts_replication(self):
        source = self.root / "sqliteduet/bin"
        source.mkdir(parents=True)
        (source / "sqliteduet").write_text("changed")
        with mock.patch("subprocess.Popen") as start, self.assertRaises(LabError):
            history.compare(self.root / "local", self.root)
        start.assert_not_called()

    def test_requires_the_next_published_txid(self):
        process = mock.Mock()
        process.poll.return_value = None

        def plan(txid):
            return subprocess.CompletedProcess(
                [], 0, stdout=json.dumps({"max_txid": txid, "replica": "file"}).encode()
            )

        with (
            mock.patch(
                "subprocess.run", side_effect=[plan("0000000000000001"), plan("0000000000000002")]
            ) as run,
            mock.patch("time.sleep"),
        ):
            obj = history.published(self.root, Path("/fake/stream"), self.db.as_uri(), process, 1)
            self.assertEqual(obj, "0000000000000002")
            self.assertEqual(run.call_count, 2)
        for invalid in ("0000000000000000", True, "-1", "2", None):
            with (
                self.subTest(invalid=invalid),
                mock.patch("subprocess.run", return_value=plan(invalid)),
                self.assertRaises(LabError),
            ):
                history.published(self.root, Path("/fake/stream"), self.db.as_uri(), process, 1)
        process.poll.return_value = 1
        with self.assertRaises(LabError):
            history.published(self.root, Path("/fake/stream"), self.db.as_uri(), process, 0)

    def test_expired_deadline_is_a_failure(self):
        with (
            mock.patch("time.monotonic", side_effect=[0, 90]),
            mock.patch("subprocess.run") as run,
            self.assertRaises(LabError),
        ):
            history.published(self.root, Path("/fake/stream"), self.db.as_uri(), mock.Mock(), 0)
        run.assert_not_called()

    def test_incorrect_or_unverifiable_target_cannot_pass(self):
        with (
            mock.patch.object(
                controls, "command", return_value='{"txid":"0000000000000003","replica":"file"}'
            ),
            mock.patch.object(history, "inspect") as inspect,
            self.assertRaises(LabError),
        ):
            history.restore(
                self.root,
                Path("/fake/stream"),
                "file:///ignored",
                self.db,
                "0000000000000002",
                latest=False,
            )
        inspect.assert_not_called()

    def test_replication_process_is_stopped_on_interrupt(self):
        process = mock.Mock()
        process.poll.return_value = None
        process.wait.side_effect = [subprocess.TimeoutExpired("replicate", 10), -9]
        with mock.patch("subprocess.Popen", return_value=process), self.assertRaises(KeyboardInterrupt):
            with history.replicating(self.root, Path("/fake/stream"), self.db, "file:///ignored"):
                raise KeyboardInterrupt
        process.terminate.assert_called_once()
        process.kill.assert_called_once()
        self.assertEqual(process.wait.call_count, 2)

    def test_both_published_runs_are_bound_to_input_and_actual_restores(self):
        for filename in ("sqlite.json", "sqlite.linux.json"):
            report = read_recording(controls.ROOT / "examples" / filename)
            history.validate(report)
            for key, value in (
                ("intermediate", [1, 3]),
                ("intermediate", [True, 2]),
                ("latest", [1, 2]),
                ("first_snapshot", [1, 2]),
                ("second_snapshot", [1]),
                ("txids", ["0000000000000001"] * 3),
                ("source", {}),
                ("schema", True),
                ("unexpected", True),
            ):
                with self.subTest(key=key, value=value), self.assertRaises(LabError):
                    history.validate(dict(report, **{key: value}))
            bad = copy.deepcopy(report)
            bad["runtime"]["litestream"] = "unknown"
            with self.assertRaises(LabError):
                history.validate(bad)
