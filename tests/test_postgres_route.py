"""Refuse an untrusted checkout, an external endpoint or an inconclusive refusal."""
import importlib
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "approved_route"


@contextmanager
def load():
    # Load the example without Docker, HAProxy or the optional database driver.
    with patch.object(sys, "path", [str(EXAMPLE)] + sys.path), patch.dict(sys.modules):
        for name in ("config", "rehearse", "postgres"):
            sys.modules.pop(name, None)
        yield importlib.import_module("postgres")


class PostgreSQLDrill(unittest.TestCase):
    def test_staging_b_never_redirects_the_first_process(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp, load() as pg:
            probes = {"A": 25001, "B": 25002}
            a = pg.Exercise(Path(tmp), "pgduet", "A", probes, 25101)
            b = pg.Exercise(Path(tmp), "pgduet", "B", probes, 25102)
            self.assertIn("server A 127.0.0.1:25101 ", a.file.read_text())
            self.assertIn("server B 127.0.0.1:25102 ", b.file.read_text())
            self.assertNotEqual(a.socket, b.socket)

    def test_restart_does_not_follow_a_reassigned_port(self):
        with load() as pg:
            probes, data = pg.choose_ports()
            self.assertEqual(len(set(probes.values()) | set(data.values())), 4)
            pair = object.__new__(pg.Pair)
            pair.data = {"A": 32770}
            pair.nodes = {"A": "a"}
            changed = patch.object(pair, "docker", return_value="127.0.0.1:32771")
            with changed, self.assertRaisesRegex(RuntimeError, "port"):
                pair.check_port("A")

    def test_temporary_socket_during_database_initialization_is_not_ready(self):
        with load() as pg:
            pair = object.__new__(pg.Pair)
            with patch.object(pair, "sql", side_effect=["f", "t"]) as execute:
                self.assertFalse(pair.ready("A"))
                self.assertTrue(pair.ready("A"))
                self.assertIn("listen_addresses", execute.call_args.args[1])

    def test_exact_image_uses_no_tags_and_refuses_other_versions(self):
        with load() as pg:
            for n in (16, 19):
                self.assertRegex(pg.image_name(n), r"^postgres@sha256:[0-9a-f]{64}$")
                self.assertEqual(pg.image_name(n, local_tag=True), f"postgres:{n}")
            with self.assertRaises(ValueError):
                pg.image_name(17)

    def test_local_ports_only(self):
        with load() as pg:
            self.assertEqual(pg.local_port("127.0.0.1:54320"), 54320)
            for host in ["0.0.0.0:5432", "localhost:80", "127.0.0.1:0", "127.0.0.1:65536",
                         "127.0.0.1:1\n127.0.0.1:2", "127.0.0.1:22", "[::]:54320"]:
                with self.subTest(host=host), self.assertRaises(ValueError):
                    pg.local_port(host)

    def test_untrusted_tree_is_rejected_before_any_process_starts(self):
        with tempfile.TemporaryDirectory() as tmp, load() as pg:
            path = Path(tmp)
            src = path / "src"
            src.mkdir()
            for name in pg.PINNED:
                file = src / name
                file.parent.mkdir(exist_ok=True)
                file.write_text("not the tested copy")
            run_mock = patch.object(pg.subprocess, "run")
            spawn_mock = patch.object(pg.subprocess, "Popen")
            with run_mock as run, spawn_mock as popen, self.assertRaisesRegex(ValueError, "pgduet"):
                pg.stage(src, path / "target")
            run.assert_not_called()
            popen.assert_not_called()
            self.assertFalse((path / "target/bin/pgduet").exists())

    def test_only_a_closed_connection_counts(self):
        with load() as pg:
            for message in ["server closed the connection unexpectedly", "Connection reset by peer"]:
                self.assertTrue(pg.was_closed(message))
            for message in ["connection refused", "connection timeout expired", "role does not exist",
                            "authentication failed", "permission denied for table moves", ""]:
                self.assertFalse(pg.was_closed(message))

    def test_report_preserves_existing_files_and_never_follows_a_link(self):
        with tempfile.TemporaryDirectory() as tmp, load() as pg:
            folder = Path(tmp)
            record = folder / "my.json"
            link = folder / "link"
            link.symlink_to(record)
            with self.assertRaises(FileExistsError):
                pg.save_report(link, {"version": "16.16"})
            self.assertFalse(record.exists())
            pg.save_report(record, {"version": "19.0"})
            self.assertEqual(record.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                pg.save_report(record, {"version": "16.16"})
            self.assertEqual(pg.json.loads(record.read_text())["version"], "19.0")

    def test_only_the_expected_local_resources_are_removed(self):
        with load() as pg:
            self.assertEqual(pg.scratch_ids("a" * 64), ["a" * 64])
            self.assertEqual(pg.scratch_ids(""), [])
            for raw in ["redis", "-f", "a" * 63, "a" * 64 + " extra", "b" * 64 + "\nmissing"]:
                with self.assertRaises(ValueError):
                    pg.scratch_ids(raw)


if __name__ == "__main__":
    unittest.main()
