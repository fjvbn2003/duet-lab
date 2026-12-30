"""Keep a missing XA sample distinct from a measured zero."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from duet_lab.arena import LabError
from duet_lab.protocol import observe
from test_lab import sample

ROOT = Path(__file__).resolve().parents[1]


def report(*reasons, **counts):
    return sample(
        not reasons,
        tool="mariaduet",
        nodes={"local": "local_unavailable" not in reasons, "peer": "peer_unavailable" not in reasons},
        reasons=list(reasons),
        metrics={"lag_seconds": 0, **counts},
    )


class PreparedXA(unittest.TestCase):
    def check(self, row):
        return observe("mariaduet", int(not row["healthy"]), json.dumps(row))

    def test_old_reports_and_new_samples(self):
        for row in [
            report(),
            report(local_prepared_xa=0, peer_prepared_xa=0),
            report("peer_xa_pending", local_prepared_xa=0, peer_prepared_xa=1),
            report("peer_xa_unknown", local_prepared_xa=0),
            report("local_xa_unknown", "peer_xa_unknown"),
            report("local_xa_pending", "peer_unavailable", local_prepared_xa=2),
        ]:
            with self.subTest(row=row):
                self.assertEqual(self.check(row), row)

    def test_no_partial_success_or_mislabelled_counts(self):
        for row in [
            report(local_prepared_xa=0),
            report(peer_prepared_xa=0),
            report(local_prepared_xa=1, peer_prepared_xa=0),
            report(local_prepared_xa=False, peer_prepared_xa=0),
            report("peer_xa_pending", local_prepared_xa=0),
            report("peer_xa_pending", local_prepared_xa=0, peer_prepared_xa=0),
            report("peer_xa_unknown", local_prepared_xa=0, peer_prepared_xa=1),
            report("peer_xa_unknown", local_prepared_xa=0, peer_prepared_xa=0),
            report("local_unavailable", local_prepared_xa=0, peer_prepared_xa=0),
            report("local_xa_pending", "local_xa_unknown", local_prepared_xa=1, peer_prepared_xa=0),
            report("peer_xa_unknown", "peer_xa_pending", local_prepared_xa=0),
            report("local_xa_pending", local_prepared_xa=1, peer_prepared_xa=2),
            report("peer_xa_unknown"),
            report("local_xa_pending_private_id", local_prepared_xa=1, peer_prepared_xa=0),
        ]:
            with self.subTest(row=row), self.assertRaises(LabError):
                self.check(row)

    def collect(self, row, checked=True):
        with tempfile.TemporaryDirectory() as folder:
            tool = Path(folder) / "mariaduet"
            flags = ["--writer", "none", *(["--check-xa"] if checked else [])]
            tool.write_text(
                "#!/usr/bin/env python3\nimport sys\n"
                f"assert sys.argv[1:] == {['check', '--json', *flags]!r}\n"
                f"print({json.dumps(row)!r})\nsys.exit({int(not row['healthy'])})\n"
            )
            tool.chmod(0o700)
            run = subprocess.run(
                [ROOT / "duet-lab", "collect", "--directory", folder, "--pair", "orders", tool, *flags],
                capture_output=True,
                text=True,
                timeout=20,
            )
            text = (Path(folder) / "duet_mariaduet_orders.prom").read_text()
            return run.returncode, text

    def test_export_reports_an_expected_hold_without_printing_an_id(self):
        code, text = self.collect(report("peer_xa_pending", local_prepared_xa=0, peer_prepared_xa=1))
        self.assertEqual(code, 1)
        labels = 'tool="mariaduet",pair="orders"'
        self.assertIn(f"duet_collector_success{{{labels}}} 1\n", text)
        self.assertIn(f"duet_healthy{{{labels}}} 0\n", text)
        self.assertIn(f'duet_fault{{{labels},reason="peer_xa_pending"}} 1\n', text)
        self.assertIn(f"duet_mariaduet_peer_prepared_xa{{{labels}}} 1\n", text)
        self.assertIn("# TYPE duet_mariaduet_local_prepared_xa gauge\n", text)

    def test_require_samples_only_when_the_user_requested_them(self):
        self.assertEqual(self.collect(report(), checked=False)[0], 0)
        self.assertEqual(self.collect(report(local_prepared_xa=0, peer_prepared_xa=0))[0], 0)
        code, text = self.collect(report())
        self.assertEqual(code, 2)
        self.assertIn('duet_collector_success{tool="mariaduet",pair="orders"} 0\n', text)
        self.assertNotIn("prepared_xa", text)
