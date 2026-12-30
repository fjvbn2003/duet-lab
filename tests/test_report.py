import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from duet_lab.arena import LabError
from duet_lab.report import publish, render, validate

ROOT = Path(__file__).resolve().parents[1]


def recording():
    observations = []
    for i, (phase, a, b) in enumerate(
        (("connected", "v1", "v1"), ("partitioned", "v2", "v1"), ("reconnected", "v2", "v2"))
    ):
        report = dict(
            schema=1,
            tool="valkeyduet",
            healthy=a == b,
            nodes=dict(local=True, peer=a == b),
            reasons=[] if a == b else ["peer_unavailable"],
            metrics={"lag_bytes": 0, "local_primary": 1} if a == b else {},
        )
        observations.append(dict(phase=phase, a=a, b=b, elapsed_ms=1000 * i, check=report))
    return {
        "schema": 1,
        "docker": "29.7.2",
        "runs": [
            dict(
                engine="valkey",
                image="valkey/valkey@sha256:" + "0" * 64,
                source="local",
                steps=observations,
                verified=True,
                duration_ms=2172,
                observed_at="2026-12-14T15:00:00+00:00",
            )
        ],
    }


class Reports(unittest.TestCase):
    def test_embedded_data_cannot_escape_its_script(self):
        data = recording()
        data["docker"] = "</script><script>die()</script>"
        html = render(data)
        self.assertNotIn(data["docker"], html)
        # The report data must not change which JS the browser can run.
        self.assertEqual(html.split("</head>", 1)[0], render(recording()).split("</head>", 1)[0])
        self.assertNotIn("https://cdn", html)
        self.assertIn('id="recording"', html)
        self.assertIn("peer_unavailable", html)

    def test_replay_rejects_incomplete_or_inconsistent_evidence(self):
        validate(recording())
        for mutate in (
            lambda run: run.update(verified=False),
            lambda run: run.update(duration_ms=float("inf")),
            lambda run: run.update(duration_ms=2000.5),
            lambda run: run.update(source="random"),
            lambda run: run.update(image="valkey:latest"),
            lambda run: run.update(observed_at="missing"),
            lambda run: run.update(debug="private"),
            lambda run: run["steps"][0].update(log="private"),
            lambda run: run["steps"].pop(),
            lambda run: run["steps"][1].update(b="v2"),
            lambda run: run["steps"][2]["check"].update(tool="wrong"),
            lambda run: run["steps"][1].update(elapsed_ms=-1),
        ):
            data = recording()
            mutate(data["runs"][0])
            with self.assertRaises(LabError):
                validate(data)

    def test_two_node_replay_refuses_a_report_from_three_voters(self):
        data = recording()
        run = data["runs"][0]
        run["engine"] = "etcd"
        for step in run["steps"]:
            check = step["check"]
            check["tool"] = "etcdduet"
            if check["healthy"]:
                check["metrics"] = {
                    "certificate_expiration_timestamp_seconds": 1,
                    "lag_entries": 0,
                    "local_lead": 1,
                }
        validate(data)
        run["steps"][0]["check"]["nodes"]["other"] = True
        with self.assertRaises(LabError):
            validate(data)

    def test_output_is_exclusive_and_a_symlink_never_redirects_a_write(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "output.json"
            other = Path(folder) / "other"
            publish(other, "old")
            dest.symlink_to(other)
            with self.assertRaises(LabError):
                publish(dest, "collision")
            publish(dest, "new", replace=True)
            self.assertFalse(dest.is_symlink())
            self.assertEqual(other.read_text(), "old")
            self.assertEqual(dest.read_text(), "new")
            self.assertEqual(len(list(Path(folder).iterdir())), 2)

    def test_offline_cli_requires_no_docker(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "recording.json"
            source.write_text(json.dumps(recording()))
            call = subprocess.run(
                [str(ROOT / "duet-lab"), "replay", str(source), "--report", "out.html"],
                cwd=folder,
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertEqual(call.returncode, 0, call.stderr)
            self.assertIn("peer_unavailable", (Path(folder) / "out.html").read_text())

    def test_replay_only_reads_bounded_regular_files(self):
        import os

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "source.json").write_text(json.dumps(recording()))
            (root / "link.json").symlink_to("source.json")
            (root / "large.json").write_text(" " * (1024 * 1024) + json.dumps(recording()))
            os.mkfifo(root / "pipe")
            for name in ("link.json", "large.json", "pipe", "."):
                result = subprocess.run(
                    [str(ROOT / "duet-lab"), "replay", name],
                    cwd=root,
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                self.assertNotEqual(result.returncode, 0, name)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse((root / "report.html").exists())

    def test_shipped_replay_and_pins_agree(self):
        from duet_lab.sources import read_pins

        pins = read_pins(ROOT / "engines.lock.json")
        for filename in ("results.json", "results.linux.json"):
            with self.subTest(filename=filename):
                evidence = json.loads((ROOT / "examples" / filename).read_bytes())
                page = render(evidence)
                if filename == "results.json":
                    self.assertEqual((ROOT / "docs/index.html").read_text(), page)
                self.assertEqual(set(pins), {r["engine"] for r in evidence["runs"]})
                for run in evidence["runs"]:
                    pin = pins[run["engine"]]
                    self.assertEqual(run["image"], pin["image"])
                    self.assertEqual(run["source"], pin["commit"])
