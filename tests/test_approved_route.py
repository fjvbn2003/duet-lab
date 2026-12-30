"""The exercise must produce exactly one data route, even if both probes are up."""
import re
import runpy
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "approved_route"
CONFIG = EXAMPLE / "config.py"


class ApprovedRoute(unittest.TestCase):
    def test_one_address_for_data_and_two_for_health(self):
        profiles = {
            "pgduet": (5432, 8432, "writer", "writer"),
            "mariaduet": (3306, 8306, "writer", "writer"),
            "valkeyduet": (6379, 8009, "primary", "replica"),
            "weedduet": (8888, 8889, "filer", "filer"),
            "clickduet": (8123, 8124, "lead", "lead"),
        }
        module = runpy.run_path(str(CONFIG))
        self.assertEqual(set(module["TOOLS"]), set(profiles))
        for tool, (port, check, role, remote) in profiles.items():
            for selected, left, right in (("A", "192.0.2.11", "192.0.2.12"), ("B", "192.0.2.12", "192.0.2.11")):
                with self.subTest(tool=tool, node=selected):
                    args = [tool, selected, "--a", "192.0.2.11", "--b", "192.0.2.12"]
                    text = subprocess.check_output([sys.executable, str(CONFIG)] + args, text=True)
                    targets = re.findall(r"(?m)^    server (\S+) (\S+)", text)
                    self.assertEqual(targets, [(selected, f"{left}:{port}")])
                    self.assertNotIn(f"{right}:{port}", text)
                    self.assertNotIn("backup", text)
                    self.assertIn(" mode 600 level admin\n", text)
                    self.assertIn("bind 127.0.0.1:", text)
                    self.assertIn("init-state fully-down", text)
                    self.assertIn("on-marked-down shutdown-sessions", text)
                    self.assertIn("tcp-request content reject unless { lua.duet-approved -m bool }", text)
                    self.assertIn("lua-load /etc/duet-route/approval.lua " + tool, text)
                    self.assertIn(f"http-check connect addr {right} port {check}", text)
                    self.assertIn(f"http-check connect port {check}", text)
                    self.assertIn("http-check send meth GET uri /" + remote + "\n", text)
                    self.assertIn(f"uri /{role}\n    http-check expect status 200", text)
                    if remote in ("writer", "lead"):
                        self.assertIn(f"uri /{remote}\n    http-check expect status 503", text)
                    if tool != "clickduet":
                        self.assertIn("uri /health\n", text)

    def test_http_error_is_not_evidence_of_a_standby(self):
        module = runpy.run_path(str(CONFIG))
        for tool, reason in {
            "pgduet": "writer_missing",
            "mariaduet": "not_selected read_only",
            "clickduet": "not_lead",
            "valkeyduet": None,
            "weedduet": None,
        }.items():
            text = module["render"](tool, "B", "192.0.2.11", "192.0.2.12")
            with self.subTest(tool=tool):
                exchanges = text.split("http-check connect ")[1:]
                self.assertEqual(len(exchanges), 4)
                for i, exchange in enumerate(exchanges):
                    denied = i == 1 and reason is not None
                    body = f"no: {reason}" if denied else "yes"
                    self.assertIn(f"http-check expect status {503 if denied else 200}\n", exchange)
                    self.assertIn(f"http-check expect hdr name content-length value -m str {len(body)+1}\n", exchange)
                    self.assertIn('http-check expect string "' + body + '\\n"\n', exchange)

    def test_repeated_and_ambiguous_options_are_invalid(self):
        args = [sys.executable, str(CONFIG), "pgduet", "A", "--a", "192.0.2.11", "--b", "192.0.2.12"]
        for option in ("--a", "--b", "--addr"):
            proc = subprocess.run(args + [option, "192.0.2.13"], text=True, capture_output=True, check=False, timeout=10)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(proc.stdout, "")

    def test_language_options_are_available_without_a_running_proxy(self):
        for script in ("rehearse.py", "postgres.py"):
            help_text = subprocess.check_output([sys.executable, "-B", str(EXAMPLE / script), "--help"], text=True)
            self.assertIn("--lang {en,ko}", help_text)

    def test_bad_inputs_produce_no_configuration(self):
        for args in (
            ("pgduet", "A", "192.0.2.11", "192.0.2.11"),
            ("pgduet", "B", "0.0.0.0", "192.0.2.12"),
            ("valkeyduet", "B", "224.0.0.1", "192.0.2.12"),
            ("clickduet", "A", "192.0.2.11", "192.0.2.12\n  server bypass 10.1.1.1:1"),
            ("mariaduet", "both", "192.0.2.11", "192.0.2.12"),
            ("etcdduet", "A", "192.0.2.11", "192.0.2.12"),
        ):
            tool, target, a, b = args
            proc = subprocess.run(
                [sys.executable, str(CONFIG), tool, target, "--a", a, "--b", b],
                text=True, capture_output=True, check=False, timeout=10,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("error:", proc.stderr)
            self.assertEqual(proc.stdout, "")


if __name__ == "__main__":
    unittest.main()
