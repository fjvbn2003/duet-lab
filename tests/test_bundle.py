"""A trusted checkout must verify a portable set of tools without running any of them."""

import hashlib
import io
import json
import os
import stat
import tarfile
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from duet_lab import __main__ as cli
from duet_lab import bundle, catalog
from duet_lab.arena import LabError
from duet_lab.report import ROOT


def sha(content):
    return hashlib.sha256(content).hexdigest()


class Inventory(unittest.TestCase):
    def test_field_guide_preserves_original_commits_and_hashes(self):
        recorded = json.loads((ROOT / "examples/fieldwork.json").read_bytes())
        pins = json.loads((ROOT / "engines.lock.json").read_bytes())
        tools = bundle.recorded_inventory(None)
        self.assertEqual(set(tools), set(recorded))
        self.assertEqual(len(tools), 12)
        for name, spec in tools.items():
            self.assertEqual(spec["commit"], recorded[name]["commit"])
            self.assertEqual(spec["files"]["bin/" + name], recorded[name]["source_sha256"])
            self.assertEqual(len(spec["files"]), 1 + int(name == "pgduet"))
        self.assertEqual(tools["pgduet"]["files"], pins["postgres"]["files"])
        self.assertEqual(list(bundle.inventory(["s3duet"])), ["s3duet"])
        for invalid in (["s3duet", "s3duet"], ["./pgduet"], ["../bin"], ["missing"], []):
            with self.subTest(choice=invalid), self.assertRaises(LabError):
                bundle.inventory(invalid)

    def test_wrong_commit_even_with_the_same_digests_blocks_build(self):
        rows = json.loads(catalog.TRIALS.read_bytes())
        rows["pgduet"]["commit"] = "a" * 40
        with mock.patch.object(catalog, "read_recording", return_value=rows), self.assertRaises(LabError):
            bundle.recorded_inventory(["pgduet"])


class OfflineBundle(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="offline pair ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.checkouts = self.home / "checkouts"
        self.out = self.home / "shipment.tar"
        self.dest = self.home / "v1"
        self.canary = self.home / "executed"
        self.content = {
            "pgduet": {
                "bin/pgduet": ("#!/bin/sh\ntouch '" + str(self.canary) + "'\n").encode(),
                "sql/pgduet.sql": b"SELECT 1;\n",
            },
            "s3duet": {"bin/s3duet": b"#!/bin/false\n"},
        }
        self.pins = {}
        self.remote = {}
        for i, (name, entries) in enumerate(self.content.items(), 1):
            commit = ("%d" % i) * 40
            files = {}
            for key, raw in entries.items():
                path = self.checkouts / name / key
                path.parent.mkdir(parents=True)
                path.write_bytes(raw)
                files[key] = sha(raw)
                self.remote[f"https://raw.githubusercontent.com/fjvbn2003/{name}/{commit}/{key}"] = raw
            self.pins[name] = dict(commit=commit, files=files)
        inventory = mock.patch.object(bundle, "inventory", return_value=self.pins)
        inventory.start()
        self.addCleanup(inventory.stop)
        offline = mock.patch.object(bundle, "fetch", side_effect=AssertionError("unexpected network"))
        self.fetch = offline.start()
        self.addCleanup(offline.stop)

    def tearDown(self):
        self.assertFalse(self.canary.exists())

    def command(self, *args, code=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            mock.patch("sys.argv", ["duet-lab", "bundle", *map(str, args)]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            try:
                result = cli.entrypoint()
            except SystemExit as error:
                result = error.code
        self.assertEqual(result, code, stderr.getvalue())
        if code:
            self.assertEqual(stdout.getvalue(), "")
            self.assertNotIn("touch", stderr.getvalue())
            return
        return json.loads(stdout.getvalue())

    def create(self):
        result = self.command("build", "--checkouts", self.checkouts, "--out", self.out, "--json")
        self.assertEqual(result["sha256"], sha(self.out.read_bytes()))
        self.assertEqual(result["tools"], ["pgduet", "s3duet"])
        self.assertEqual(stat.S_IMODE(self.out.stat().st_mode), 0o600)
        return result["sha256"]

    def unpack(self, digest, code=0):
        return self.command(
            "unpack", self.out, "--expect-sha256", digest, "--directory", self.dest, "--json", code=code
        )

    def test_repeated_build_destinations_publish_neither_archive(self):
        other = self.home / "other.tar"
        self.command("build", "--checkouts", self.checkouts, "--out", self.out, "--out", other, code=2)
        self.assertFalse(self.out.exists())
        self.assertFalse(other.exists())

    def test_repeated_bundle_digest_cannot_override_the_first_approval(self):
        digest = self.create()
        for operation in ("verify", "unpack"):
            directory = ["--directory", self.dest] if operation == "unpack" else []
            with self.subTest(operation=operation):
                self.command(
                    operation,
                    self.out,
                    "--expect-sha256",
                    "0" * 64,
                    "--expect-sha256=" + digest,
                    *directory,
                    "--json",
                    code=2,
                )
                self.assertFalse(self.dest.exists())

    def test_local_and_downloaded_artifacts_are_identical_even_across_source_times_and_modes(self):
        expected = self.create()
        alternate = self.home / "from-network.tar"
        for f in self.checkouts.glob("*/bin/*"):
            os.utime(f, (999, 999))
            f.chmod(0o700)
        again = self.home / "again.tar"
        self.command("build", "--checkouts", self.checkouts, "--out", again, "--json")
        self.fetch.side_effect = self.remote.__getitem__
        self.command("build", "--fetch", "--out", alternate, "--json")
        self.assertCountEqual([c.args[0] for c in self.fetch.call_args_list], self.remote)
        self.assertEqual(sha(alternate.read_bytes()), expected)
        self.assertEqual(again.read_bytes(), alternate.read_bytes())
        self.assertEqual(self.command("verify", self.out, "--json")["sha256"], expected)
        with tarfile.open(self.out, "r:") as package:
            self.assertEqual(
                sorted(package.getnames()),
                ["LICENSE", "SHA256SUMS", "bin/pgduet", "bin/s3duet", "manifest.json", "sql/pgduet.sql"],
            )
            self.assertTrue(all(m.isfile() and not m.mtime and not m.uid and not m.gid for m in package))
            self.assertEqual(package.extractfile("LICENSE").read(), (ROOT / "LICENSE").read_bytes())
            manifest = json.load(package.extractfile("manifest.json"))
            self.assertEqual(manifest["tools"], self.pins)
            for line in package.extractfile("SHA256SUMS").read().decode().splitlines():
                expected_hash, path = line.split("  ")
                self.assertEqual(sha(package.extractfile(path).read()), expected_hash)

    def test_stage_new_directory_and_detect_subsequent_changes(self):
        digest = self.create()
        self.assertEqual(self.unpack(digest)["sha256"], digest)
        self.assertEqual(stat.S_IMODE(self.dest.stat().st_mode), 0o700)
        for entries in self.content.values():
            for key, body in entries.items():
                path = self.dest / key
                self.assertEqual(path.read_bytes(), body)
                self.assertEqual(
                    stat.S_IMODE(path.stat().st_mode), 0o700 if key.startswith("bin/") else 0o600
                )
        self.assertEqual(
            self.command("verify", self.dest, "--expect-sha256", digest, "--json")["sha256"], digest
        )
        self.command("verify", self.dest, "--expect-sha256", "0" * 64, "--json", code=1)
        original = self.dest / "bin/pgduet"
        original.chmod(0o770)
        self.command("verify", self.dest, "--json", code=1)
        original.chmod(0o700)
        (self.dest / "bin/new").write_bytes(b"")
        self.command("verify", self.dest, "--json", code=1)
        (self.dest / "bin/new").unlink()
        (self.dest / "sql/pgduet.sql").write_bytes(b"select 2")
        self.command("verify", self.dest, "--json", code=1)

    def test_no_acceptance_of_links_pipes_or_extra_manifest_data(self):
        self.unpack(self.create())
        external = self.home / "outside"
        (self.dest / "bin").rename(external)
        (self.dest / "bin").symlink_to(external, target_is_directory=True)
        self.command("verify", self.dest, "--json", code=1)
        (self.dest / "bin").unlink()
        external.rename(self.dest / "bin")
        f = self.dest / "manifest.json"
        f.write_bytes(f.read_bytes() + b"\n")
        self.command("verify", self.dest, "--json", code=1)
        f.unlink()
        os.mkfifo(f)
        self.command("verify", self.dest, "--json", code=1)

    def test_reject_wrong_inputs_before_publication_and_refuse_overwrite(self):
        self.command("build", "--out", self.out, code=2)
        self.command("build", "--checkouts", self.checkouts, "--fetch", "--out", self.out, code=2)
        self.fetch.side_effect = lambda url: self.remote[url] + b"!"
        self.command("build", "--fetch", "--out", self.out, code=1)
        self.assertFalse(self.out.exists())
        target = self.checkouts / "pgduet/sql/pgduet.sql"
        copy = self.home / "copy"
        target.rename(copy)
        target.symlink_to(copy)
        self.command("build", "--checkouts", self.checkouts, "--out", self.out, code=1)
        self.assertFalse(self.out.exists())
        target.unlink()
        copy.rename(target)
        target.write_bytes(b"other")
        self.command("build", "--checkouts", self.checkouts, "--out", self.out, code=1)
        self.assertFalse(self.out.exists())
        target.write_bytes(self.content["pgduet"]["sql/pgduet.sql"])
        self.out.write_bytes(b"keep me")
        self.fetch.reset_mock()
        self.command("build", "--fetch", "--out", self.out, code=1)
        self.fetch.assert_not_called()
        self.assertEqual(self.out.read_bytes(), b"keep me")

    def test_unpack_requires_a_separate_digest_and_a_fresh_destination(self):
        digest = self.create()
        self.command("unpack", self.out, "--directory", self.dest, code=2)
        self.unpack("a" * 64, 1)
        self.assertFalse(self.dest.exists())
        self.dest.mkdir()
        self.unpack(digest, 1)
        self.assertEqual(list(self.dest.iterdir()), [])
        self.dest.rmdir()
        self.dest.symlink_to(self.checkouts, target_is_directory=True)
        self.unpack(digest, 1)
        self.assertTrue(self.dest.is_symlink())

    def test_even_a_matching_external_hash_never_permits_unreviewed_contents(self):
        self.create()
        data = self.out.read_bytes()
        for changed in (
            data + b"tail",
            data[:-1],
            data.replace(b"SELECT 1", b"SELECT 2"),
            bytes(len(data)),
            data[:64],
        ):
            self.assertNotEqual(data, changed)
            self.out.write_bytes(changed)
            self.unpack(sha(changed), 1)
            self.assertFalse(self.dest.exists())

    def test_write_failure_cannot_publish_a_bin_directory(self):
        digest = self.create()
        failures = []
        original = bundle.atomic_output

        def fail_at_sql(path, **kwargs):
            if path.name == "pgduet.sql":
                failures.append(path.name)
                raise OSError("simulated storage failure")
            return original(path, **kwargs)

        with mock.patch.object(bundle, "atomic_output", side_effect=fail_at_sql):
            self.unpack(digest, 1)
        self.assertEqual(failures, ["pgduet.sql"])
        self.assertFalse(self.dest.exists())
        self.command("verify", self.dest, "--json", code=1)
        self.unpack(digest)

    def test_nonstandard_member_or_metadata_cannot_be_published(self):
        self.create()
        raw = self.out.read_bytes()
        with tarfile.open(self.out, "r:") as package:
            item = package.getmember("bin/pgduet")
            offset = item.offset
        for field, change in [
            ("uid", 1),
            ("type", tarfile.SYMTYPE),
            ("type", tarfile.LNKTYPE),
            ("type", tarfile.XHDTYPE),
            ("name", "../outside"),
            ("name", "/bin/pgduet"),
            ("name", "LICENSE"),
            ("mode", 0o777),
            ("size", bundle.MAX_FILE + 1),
        ]:
            with self.subTest(field=field, change=change):
                entry = tarfile.TarInfo.frombuf(raw[offset : offset + 512], "ascii", "strict")
                setattr(entry, field, change)
                data = raw[:offset] + entry.tobuf(tarfile.USTAR_FORMAT) + raw[offset + 512 :]
                self.out.write_bytes(data)
                self.unpack(sha(data), 1)
                self.assertFalse(self.dest.exists())
                self.assertFalse((self.home / "outside").exists())

    def test_changed_or_linked_binary_cannot_pass_a_directory_audit(self):
        self.unpack(self.create())
        binary = self.dest / "bin/s3duet"
        extra = self.home / "linked"
        os.link(binary, extra)
        self.command("verify", self.dest, "--json", code=1)
        extra.unlink()
        original = bundle.check_file

        def change_during_check(name, data, digest):
            original(name, data, digest)
            if name == "bin/s3duet":
                binary.write_bytes(data)
                os.utime(binary, (44, 44))

        with mock.patch.object(bundle, "check_file", side_effect=change_during_check):
            self.command("verify", self.dest, "--json", code=1)
        self.command("verify", self.dest, "--json")

    def test_drill_keeps_original_bytes_and_rejects_a_missing_driver(self):
        digest = self.create()
        self.unpack(digest)
        cached = bundle.drill_files(self.dest, digest, ["pgduet"])
        with self.assertRaises(LabError):
            bundle.drill_files(self.dest, digest, ["etcdduet"])
        with self.assertRaises(LabError):
            bundle.drill_files(self.dest, "0" * 64, ["s3duet"])
        (self.dest / "sql/pgduet.sql").write_bytes(b"changed")
        self.assertEqual(cached["sql/pgduet.sql"], self.content["pgduet"]["sql/pgduet.sql"])
        with self.assertRaises(LabError):
            bundle.drill_files(self.dest, digest, ["pgduet"])

    def test_reject_symlink_and_large_or_fifo_archives(self):
        digest = self.create()
        real = self.out.with_suffix(".save")
        self.out.rename(real)
        self.out.symlink_to(real)
        self.unpack(digest, 1)
        self.out.unlink()
        os.mkfifo(self.out)
        self.unpack(digest, 1)
        self.out.unlink()
        with self.out.open("xb") as f:
            f.truncate(bundle.MAX_ARCHIVE + 1)
        self.command("verify", self.out, "--json", code=1)
        self.assertFalse(self.dest.exists())


class UseInstalledBundle(unittest.TestCase):
    def invoke(self, *args):
        with (
            mock.patch("sys.argv", ["duet-lab", *map(str, args)]),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            try:
                return cli.entrypoint()
            except SystemExit as exc:
                return exc.code

    def test_repeated_bundle_inputs_are_rejected_before_a_drill(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("run", "restore"):
                for extra in (["--expect-sha256", "0" * 64], ["--bundle-dir", "other"]):
                    with self.subTest(name=name, option=extra[0]):
                        self.assertEqual(
                            self.invoke(
                                name, "postgres", *extra, "--bundle-dir", folder, "--expect-sha256", "1" * 64
                            ),
                            2,
                        )

    def test_repeated_report_paths_cannot_redirect_a_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = (Path(folder) / name for name in ("first", "second"))
            for path in (a, b):
                path.write_text("prior observations")
            self.assertEqual(self.invoke("replay", "--replace", "--report", a, "--report", b), 2)
            for path in (a, b):
                self.assertEqual(path.read_text(), "prior observations")

    def test_ensure_a_cached_image_never_attempts_a_pull(self):
        pin = {"image": "example@sha256:" + "a" * 64, "tag": "sample:2"}
        with mock.patch.object(cli, "run", return_value=mock.Mock(returncode=1)) as docker:
            with self.assertRaises(LabError):
                cli.ensure_image(pin, local_only=True)
            self.assertEqual(docker.call_count, 1)
            self.assertEqual(docker.call_args.args[0], ["docker", "image", "inspect", pin["image"]])

    def test_missing_digest_invalid_selection_or_local_override_must_stop_before_docker(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(cli, "preflight") as start,
            mock.patch("duet_lab.sources.fetch") as online,
        ):
            folder = Path(tmp)
            (folder / "bin").mkdir()
            (folder / "bin" / "pgduet").write_bytes(b"wrong")
            for action in ("run", "restore"):
                args = [action, "postgres", "--bundle-dir", tmp]
                self.assertEqual(self.invoke(*args), 2)
                self.assertEqual(self.invoke(action, "postgres", "--expect-sha256", "f" * 64), 2)
                self.assertEqual(self.invoke(*args, "--expect-sha256", "a" * 64), 1)
                self.assertEqual(
                    self.invoke(action, "etcd", "--bundle-dir", tmp, "--expect-sha256", "a" * 64), 1
                )
            self.assertEqual(
                self.invoke(
                    "run",
                    "postgres",
                    "--source-dir",
                    tmp,
                    "--bundle-dir",
                    tmp,
                    "--expect-sha256",
                    "0" * 64,
                ),
                2,
            )
            start.assert_not_called()
            online.assert_not_called()

    def test_all_images_checked_before_creating_the_first_pair(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.object(cli, "preflight", return_value="28.1"),
            mock.patch.object(bundle, "drill_files", return_value={"bin/pgduet": b"x"}),
            mock.patch.object(
                cli, "run", side_effect=[mock.Mock(returncode=0), mock.Mock(returncode=1)]
            ) as docker,
            mock.patch.object(cli, "load_source") as source,
        ):
            self.assertEqual(
                self.invoke("run", "all", "--bundle-dir", folder, "--expect-sha256", "a" * 64), 1
            )
            self.assertEqual(docker.call_count, 2)
            source.assert_not_called()

    def test_pinned_driver_and_sql_copied_from_the_checked_bytes(self):
        from duet_lab.sources import load_source

        files = {"bin/pgduet": b"sample", "sql/pgduet.sql": b"test"}
        record = dict(tool="pgduet", commit="1" * 40, files={k: sha(v) for k, v in files.items()})
        with tempfile.TemporaryDirectory() as folder, mock.patch("duet_lab.sources.fetch") as online:
            root = Path(folder)
            for bad in [{}, {"bin/pgduet": b"sample"}, dict(files, **{"sql/pgduet.sql": b"wrong"})]:
                with self.assertRaises(LabError):
                    load_source(record, root, bundled=bad)
                self.assertEqual(list(root.iterdir()), [])
            binary = load_source(record, root, bundled=files)
            self.assertEqual(binary.read_bytes(), b"sample")
            self.assertEqual((root / "sql/pgduet.sql").read_bytes(), b"test")
            online.assert_not_called()
