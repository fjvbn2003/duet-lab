"""Never turn unverified input or the user's own repository into a control."""

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from duet_lab import controls
from duet_lab.arena import LabError
from duet_lab.report import read_recording


class Controls(unittest.TestCase):
    def test_examples_bind_the_observations_to_tool_source(self):
        report = read_recording(controls.EXAMPLE)
        controls.validate(report)
        for name, changes in [
            ("gitduet", {"duet_kept_branch": 1}),
            ("gitduet", {"mirror_moved_tag": False}),
            ("sqliteduet", {"old_rows": 2}),
            ("sqliteduet", {"fresh_request_accepted_old": True}),
        ]:
            updated = dict(report)
            updated[name] = dict(updated[name], **changes)
            with self.subTest(name=name, changed=changes), self.assertRaises(LabError):
                controls.validate(updated)
        for changes in [{"source": {}}, {"schema": True}, {"time": ""}, {"extra": "oops"}]:
            with self.subTest(changes=changes), self.assertRaises(LabError):
                controls.validate(dict(report, **changes))

    def test_staged_source_is_checked_before_any_program_can_run(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)
            marker = root / "ran"
            for tool in controls.TOOLS:
                binary = root / tool / "bin" / tool
                binary.parent.mkdir(parents=True)
                binary.write_text("open(%r, 'w')" % str(marker))
            with patch.object(controls, "fetch", side_effect=AssertionError):
                with self.assertRaises(LabError):
                    controls.run(root)
            self.assertFalse(marker.exists())

    def test_never_run_a_changed_download(self):
        with patch.object(controls, "fetch", return_value=b"print('unexpected')") as get:
            with self.assertRaises(LabError):
                controls.run(None)
            self.assertEqual(get.call_count, 1)
            self.assertRegex(
                get.call_args.args[0],
                r"^https://raw\.githubusercontent\.com/fjvbn2003/(git|sqlite)duet/[0-9a-f]{40}/bin/(git|sqlite)duet$",
            )

    def test_child_environment_ignores_the_callers_repository_and_credentials(self):
        with (
            tempfile.TemporaryDirectory() as home,
            patch.dict(
                os.environ,
                GIT_DIR="/unrelated",
                GIT_CONFIG_COUNT="2",
                PYTHONPATH="/unrelated",
                GH_TOKEN="example",
            ),
        ):
            env = controls.environment(Path(home))
            for key in ("GIT_DIR", "GIT_CONFIG_COUNT", "PYTHONPATH", "GH_TOKEN"):
                self.assertNotIn(key, env)
            self.assertEqual(env["HOME"], home)
            self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "file")
            self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")

    def test_exact_bytes_are_copied_before_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            name = "gitduet"
            file = root / name / "bin" / name
            file.parent.mkdir(parents=True)
            file.write_bytes(b"print(42)")
            pin = {"commit": "a" * 40, "source_sha256": hashlib.sha256(file.read_bytes()).hexdigest()}
            copy = controls.source(name, pin, root)
            file.write_bytes(b"print('changed')")
            self.assertEqual(copy, b"print(42)")
            with self.assertRaises(LabError):
                controls.source(name, pin, root)


if __name__ == "__main__":
    unittest.main()
