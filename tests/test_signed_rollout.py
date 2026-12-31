"""The walkthrough must distinguish a file difference from an unverifiable pair."""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from duet_lab import bundle


class SignedRollout(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH is needed for this walkthrough")
    def test_incorrect_archive_stops_before_key_generation(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "invalid.tar"
            archive.write_bytes(b"outside the manifest")
            command = [sys.executable, "-B", root / "examples/signed_rollout.py", archive]
            failed = subprocess.run(
                [*command, bundle.sha(archive.read_bytes())], check=False, capture_output=True
            )
            self.assertEqual(failed.returncode, 2)
            self.assertEqual(failed.stdout, b"")
            self.assertIn(b"stage", failed.stderr)
            self.assertNotIn(b"Traceback", failed.stderr)

    def test_both_editions_have_the_same_signed_collection_steps(self):
        root = Path(__file__).resolve().parents[1]
        reference = None
        for suffix, wiki_suffix in [("", ""), (".ko", "-KO")]:
            guide = (root / "docs" / ("deployment" + suffix + ".md")).read_text(encoding="utf-8")
            chapter = (root / "wiki" / ("Client-rollout" + wiki_suffix + ".md")).read_text(encoding="utf-8")
            examples = re.findall(r"```sh\n(.*?)\n```", guide, re.DOTALL)
            steps = [
                block
                for block in examples
                if any(
                    x in block
                    for x in (
                        "signed_rollout.py",
                        "token_hex",
                        "deploy capture",
                        "ssh-keygen -Y sign",
                        "deploy compare-signed",
                    )
                )
            ]
            self.assertEqual(len(steps), 5)
            demo, fresh, capture, sign, verify = steps
            self.assertTrue(demo in chapter)
            self.assertIn("token_hex(32)", fresh)
            self.assertIn('--node "$NODE"', capture)
            self.assertIn("duet-client-status@fjvbn2003.github.io", sign)
            for marker in ("--max-age-seconds", "--a-key", "--b-key", "--expect-sha256"):
                self.assertIn(marker, verify)
            for step in (capture, verify):
                self.assertIn("--challenge", step)
                self.assertIn("--pair orders", step)
            if reference is not None:
                self.assertEqual(steps, reference)
            reference = steps
