"""A reviewed client release can be staged and reversed without running it or moving data."""

import fcntl
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from duet_lab import __main__ as cli
from duet_lab import bundle


class Deployment(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory(prefix="client kit ")
        self.addCleanup(area.cleanup)
        self.home = Path(area.name)
        self.root = self.home / "client root"
        self.active = self.root / "ACTIVE"
        self.releases = self.root / "versions"
        self.marker = self.home / "executed"
        cancel = mock.patch.object(bundle, "fetch", side_effect=AssertionError("must stay offline"))
        cancel.start()
        self.addCleanup(cancel.stop)
        self.addCleanup(lambda: self.assertFalse(self.marker.exists()))

    def call(self, operation, *args, code=0, output=True):
        argv = ["duet-lab", "deploy", operation, "--root", str(self.root), *map(str, args)]
        if output:
            argv.append("--json")
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch("sys.argv", argv), redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                result = cli.entrypoint()
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, code, stderr.getvalue())
        if code:
            self.assertEqual(stdout.getvalue(), "")
            self.assertNotIn("Traceback", stderr.getvalue())
            return stderr.getvalue()
        return json.loads(stdout.getvalue()) if output else stdout.getvalue()

    def make(self, revision, extra=False):
        script = ("#!/bin/sh\n# " + revision + "\ntouch '" + str(self.marker) + "'\n").encode()
        data = {"bin/pgduet": script, "sql/pgduet.sql": ("-- " + revision + "\n").encode()}
        pins = {"pgduet": {"commit": revision * 40, "files": {n: bundle.sha(b) for n, b in data.items()}}}
        if extra:
            data["bin/s3duet"] = script
            pins["s3duet"] = {"commit": revision * 40, "files": {"bin/s3duet": bundle.sha(script)}}
        _, meta = bundle.layout(pins)
        raw = bundle.encode({**meta, **data})
        deck = self.home / (revision + ".tar")
        deck.write_bytes(raw)
        return deck, pins, bundle.sha(raw)

    def stage(self, revision, extra=False):
        deck, pins, digest = self.make(revision, extra)
        with mock.patch.object(bundle, "inventory", return_value=pins):

            def stage():
                return self.call("stage", deck, "--expect-sha256", digest)

            self.assertEqual(stage()["staged"], digest)
            self.assertEqual(stage()["staged"], digest)
        return digest

    def switch(self, before, after, *flags, code=0):
        return self.call("switch", "--from", before, "--to", after, *flags, code=code)

    def install(self):
        old = self.stage("a")
        self.assertEqual(self.call("status")["active"], "none")
        self.assertFalse(self.switch("none", old)["applied"])
        self.assertEqual(self.active.read_bytes(), b"none\n")
        self.assertTrue(self.switch("none", old, "--apply")["applied"])
        return old

    def path(self, digest, code=0):
        return self.call("path", "--expect-sha256", digest, code=code, output=False)

    def test_rollback_binds_old_script_and_sql_even_after_checkout_changed(self):
        old = self.install()
        pinned = Path(self.path(old).rstrip("\n"))
        self.assertTrue(pinned.is_absolute())
        self.assertTrue(pinned.samefile(self.releases / old))
        new = self.stage("b", True)
        self.path(new, code=1)
        self.assertEqual(self.switch(old, new)["added"], ["s3duet"])
        self.assertEqual(self.switch(old, new, "--apply")["active"], new)
        self.assertEqual(self.call("status")["tools"], ["pgduet", "s3duet"])
        self.path(old, code=1)
        self.assertEqual((pinned / "sql/pgduet.sql").read_bytes(), b"-- a\n")
        self.assertEqual((Path(self.path(new).strip()) / "sql/pgduet.sql").read_bytes(), b"-- b\n")
        self.assertEqual(self.switch(new, old)["removed"], ["s3duet"])
        self.switch(new, old, "--apply", code=1)
        self.switch(old, new, "--apply", code=1)
        self.assertEqual(self.call("status")["active"], new)
        self.switch(new, old, "--allow-remove", "--apply")
        self.assertEqual(self.call("status")["active"], old)
        self.assertTrue((self.releases / new).is_dir())

    def test_plan_identifies_different_code_and_sql_for_retained_tools(self):
        old = self.install()
        new = self.stage("b", True)
        before = self.call("status")
        plan = self.switch(old, new)
        self.assertEqual(plan["added"], ["s3duet"])
        self.assertEqual(plan["changed_files"], ["bin/pgduet", "sql/pgduet.sql"])
        self.assertEqual(plan["file_sha256"], before["file_sha256"])
        self.assertEqual(plan["file_sha256"]["sql/pgduet.sql"], bundle.sha(b"-- a\n"))
        after = self.switch(old, new, "--apply")
        self.assertEqual(after["file_sha256"]["sql/pgduet.sql"], bundle.sha(b"-- b\n"))
        self.assertEqual(after["changed_files"], plan["changed_files"])
        self.assertIn("bin/s3duet", after["file_sha256"])
        self.assertEqual(self.switch(new, new)["changed_files"], [])
        human = self.call("switch", "--from", new, "--to", old, output=False)
        self.assertIn("Changed files bin/pgduet, sql/pgduet.sql", human)

    def test_untrusted_deck_creates_no_root_even_with_matching_download_hash(self):
        deck, _, actual = self.make("a")
        for pin in ("0" * 64, actual, "../", actual.upper()):
            self.call("stage", deck, "--expect-sha256", pin, code=1)
            self.assertFalse(self.root.exists())

    def test_no_implicit_apply_or_approval(self):
        old = self.install()
        new = self.stage("b")
        self.switch(old, new, "--ap", code=2)
        self.switch(old, new, "--apply=false", code=2)
        self.call("switch", "--to", new, "--apply", code=2)
        for pin in ("../", "0" * 65, "a" * 64 + "\n", new.upper(), "0" * 64):
            self.switch(old, pin, "--apply", code=1)
            self.path(pin, code=1)
        self.assertEqual(self.call("status")["active"], old)

    def test_tampered_target_never_reinstalled_over_or_activated(self):
        old = self.install()
        new = self.stage("b")
        bad = self.releases / new / "sql/pgduet.sql"
        bad.write_bytes(b"changed")
        self.switch(old, new, "--apply", code=1)
        deck, pins, digest = self.make("b")
        with mock.patch.object(bundle, "inventory", return_value=pins):
            self.call("stage", deck, "--expect-sha256", digest, code=1)
        self.assertEqual(bad.read_bytes(), b"changed")
        self.assertEqual(self.call("status")["active"], old)

    def test_damaged_current_stops_switch_and_resolution(self):
        old = self.install()
        new = self.stage("b")
        folder = self.releases / old
        entry = folder / "bin/pgduet"
        for alter, undo in [
            (lambda: entry.chmod(0o755), lambda: entry.chmod(0o700)),
            (lambda: os.link(entry, self.home / "alias"), lambda: (self.home / "alias").unlink()),
            (lambda: (folder / "extra").touch(), lambda: (folder / "extra").unlink()),
            (lambda: folder.chmod(0o755), lambda: folder.chmod(0o700)),
            (lambda: self.releases.chmod(0o755), lambda: self.releases.chmod(0o700)),
        ]:
            alter()
            self.path(old, code=1)
            self.call("status", code=1)
            self.switch(old, new, "--apply", code=1)
            undo()
        entry.write_bytes(b"changed")
        self.path(old, code=1)
        self.switch(old, new, "--apply", code=1)
        self.assertEqual(self.active.read_text(), old + "\n")

    def test_no_linked_path_or_ambiguous_state(self):
        old = self.install()
        new = self.stage("b")
        for path in (
            self.active,
            self.root,
            self.releases,
            self.releases / old,
            self.releases / old / "bin",
            self.releases / old / "bin/pgduet",
        ):
            backup = path.with_name("saved")
            path.rename(backup)
            path.symlink_to(backup)
            self.switch(old, new, "--apply", code=1)
            self.path(old, code=1)
            path.unlink()
            backup.rename(path)
        os.link(self.active, self.home / "alias")
        self.switch(old, new, "--apply", code=1)
        (self.home / "alias").unlink()
        self.active.chmod(0o644)
        self.call("status", code=1)
        self.active.chmod(0o600)
        for value in [old, old + "\n\n", "../\n", "x" * 64 + "\n", "none\r\n"]:
            self.active.write_text(value)
            self.call("status", code=1)

    def test_resolution_detects_rewrites_during_final_archive_hash(self):
        old = self.install()
        entry = self.releases / old / "bin/pgduet"
        original = bundle.sha

        def change(raw):
            result = original(raw)
            entry.write_bytes(b"changed")
            os.utime(entry, (17, 17))
            return result

        with mock.patch.object(bundle, "sha", side_effect=change):
            self.path(old, code=1)

    def test_deactivation_keeps_the_release_and_requires_approval(self):
        old = self.install()
        self.switch(old, "none", "--apply", code=1)
        self.switch(old, "none", "--allow-remove", "--apply")
        self.assertEqual(self.call("status")["tools"], [])
        self.assertTrue((self.releases / old).is_dir())
        self.path("none", code=1)
        self.path(old, code=1)
        self.assertEqual(self.switch("none", old, "--apply")["active"], old)

    def test_never_claim_existing_directory(self):
        deck, pins, digest = self.make("a")
        self.root.mkdir(mode=0o700)
        (self.root / "keep").touch()
        with mock.patch.object(bundle, "inventory", return_value=pins):
            self.call("stage", deck, "--expect-sha256", digest, code=1)
        self.assertEqual(list(self.root.iterdir()), [self.root / "keep"])

    def test_ambiguous_acknowledgement_requires_rereading_the_active_pin(self):
        old = self.install()
        new = self.stage("b")
        replace = os.replace

        def lost_after_publish(source, target):
            replace(source, target)
            raise OSError("simulated lost acknowledgement after rename")

        with mock.patch("os.replace", side_effect=lost_after_publish):
            error = self.switch(old, new, "--apply", code=1)
        self.assertIn("status", error)
        self.assertEqual(self.call("status")["active"], new)
        self.switch(old, new, "--apply", code=1)
        self.switch(new, old, "--apply")

    def test_concurrent_operation_and_interrupted_replace_leave_previous_selection(self):
        old = self.install()
        new = self.stage("b")
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.switch(old, new, "--apply", code=1)
        finally:
            os.close(fd)
        with mock.patch("os.replace", side_effect=OSError("simulated interruption")):
            self.switch(old, new, "--apply", code=1)
        self.assertEqual(self.call("status")["active"], old)
        self.assertEqual(set(self.root.iterdir()), {self.active, self.releases})
