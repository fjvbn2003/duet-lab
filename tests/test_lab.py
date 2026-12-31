"""Offline tests. These must never call a real container runtime."""

import errno
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError, URLError

from duet_lab.arena import Arena, LabError, run
from duet_lab.sources import fetch, load_source
from duet_lab.trials import Trial, observe


def sample(healthy, **overrides):
    obj = dict(
        schema=1,
        tool="valkeyduet",
        healthy=healthy,
        nodes={"local": True, "peer": healthy},
        reasons=[] if healthy else ["peer_unavailable"],
        metrics={"lag_bytes": 0, "local_primary": 1} if healthy else {},
    )
    obj.update(overrides)
    return obj


class Assets(unittest.TestCase):
    def test_staging_is_pinned_and_one_bad_file_stops_startup(self):
        data = b"#!/bin/sh\n"
        record = {
            "commit": "a" * 40,
            "tool": "pgduet",
            "files": {"bin/pgduet": hashlib.sha256(data).hexdigest(), "sql/pgduet.sql": "0" * 64},
        }
        with (
            tempfile.TemporaryDirectory() as d,
            patch("duet_lab.sources.fetch", return_value=data) as get,
        ):
            with self.assertRaisesRegex(LabError, "digest"):
                load_source(record, Path(d))
            self.assertEqual(get.call_count, 2)
            self.assertTrue(all(("a" * 40) in c.args[0] for c in get.call_args_list))
            self.assertFalse((Path(d) / "bin/pgduet").exists())

    def test_pgduet_probe_is_pinned_with_the_sql_and_program(self):
        payload = {"sql/pgduet.sql": b"-- ok", "bin/pgduet": b"cli", "lib/serve.py": b"probe"}
        checks = {k: hashlib.sha256(v).hexdigest() for k, v in payload.items()}
        record = dict(tool="pgduet", commit="a" * 40, files=checks)
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)
            for wrong in ({}, {"lib/serve.py": b"changed"}):
                data = {**payload, **wrong}
                if not wrong:
                    data.pop("lib/serve.py")
                with self.assertRaises(LabError):
                    load_source(record, dest, bundled=data)
                self.assertEqual(list(dest.iterdir()), [])
            with self.assertRaises(LabError):
                load_source(dict(record, files={**checks, "lib/other.py": "0" * 64}), dest, bundled=payload)
            self.assertEqual(load_source(record, dest, bundled=payload), dest / "bin/pgduet")
            self.assertEqual((dest / "lib/serve.py").read_bytes(), b"probe")
            self.assertEqual((dest / "lib/serve.py").stat().st_mode & 0o777, 0o600)

    def test_unexpected_source_paths_are_refused_before_download(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch("duet_lab.sources.fetch", return_value=b"source") as get,
        ):
            for name in ("../other", "/unrelated", "bin/another", "sql/other.sql"):
                record = dict(tool="valkeyduet", commit="a" * 40, files={name: "0" * 64})
                with self.assertRaises(LabError):
                    load_source(record, Path(d))
            get.assert_not_called()

    def test_fetched_assets_are_bounded(self):
        reply = Mock()
        reply.read.return_value = b"x" * (1024 * 1024 + 1)
        with patch("duet_lab.sources.urlopen") as request:
            request.return_value.__enter__.return_value = reply
            with self.assertRaises(LabError):
                fetch("https://example.invalid/test")
            self.assertEqual(reply.read.call_args.args[0], 1024 * 1024 + 1)

    def test_a_failed_download_is_repeated_only_if_that_can_help(self):
        def refused(code):
            return HTTPError("https://example.invalid/test", code, "", None, None)

        reply = MagicMock()
        reply.__enter__.return_value.read.return_value = b"source"
        for failures in ([refused(429)], [refused(503), URLError("reset")], [TimeoutError()] * 3):
            with (
                patch("duet_lab.sources.urlopen", side_effect=[*failures, reply]) as request,
                patch("duet_lab.sources.time.sleep") as sleep,
            ):
                self.assertEqual(fetch("https://example.invalid/test"), b"source")
                self.assertEqual(request.call_count, len(failures) + 1)
                self.assertEqual(sleep.call_count, len(failures))
        for error, tries, why in ((refused(404), 1, "HTTP 404"), (refused(503), 4, "HTTP 503")):
            with (
                patch("duet_lab.sources.urlopen", side_effect=error) as request,
                patch("duet_lab.sources.time.sleep"),
                self.assertRaisesRegex(LabError, why),
            ):
                fetch("https://example.invalid/test")
            self.assertEqual(request.call_count, tries)

    def test_error_responses_close_before_sleep_or_returning_to_the_caller(self):
        url = "https://example.invalid/test"
        for status, attempts in [(404, 1), (429, 4), (503, 4)]:
            streams = [io.BytesIO(b"details") for _ in range(attempts)]
            errors = [HTTPError(url, status, "", None, stream) for stream in streams]
            for error in errors:
                self.addCleanup(error.close)
            closed_before_wait = []

            def check_wait(_delay, seen=closed_before_wait, replies=streams):
                seen.append(replies[len(seen)].closed)

            with (
                self.subTest(status=status),
                patch("duet_lab.sources.urlopen", side_effect=errors),
                patch("duet_lab.sources.time.sleep", side_effect=check_wait),
            ):
                with self.assertRaisesRegex(LabError, f"HTTP {status}") as raised:
                    fetch(url)
                self.assertIs(raised.exception.__cause__, errors[-1])
                self.assertEqual(closed_before_wait, [True] * (attempts - 1))
                self.assertTrue(streams[-1].closed)

    def test_local_source_is_explicit_and_staged_even_if_path_has_spaces(self):
        with tempfile.TemporaryDirectory(prefix="lab source ") as d:
            directory = Path(d)
            (directory / "valkeyduet/bin").mkdir(parents=True)
            src = directory / "valkeyduet/bin/valkeyduet"
            src.write_text("fixture")
            with patch("duet_lab.sources.fetch") as get:
                result = load_source(
                    {"tool": "valkeyduet", "files": {"bin/valkeyduet": ""}},
                    directory / "stage",
                    source=directory,
                )
                get.assert_not_called()
            self.assertNotEqual(result, src)
            self.assertEqual(result.read_text(), "fixture")
            self.assertEqual(result.stat().st_mode & 0o777, 0o700)


class Isolation(unittest.TestCase):
    def test_errors_do_not_echo_the_command_or_the_child_output(self):
        for code in ("import sys;sys.exit('secret')", "import time; time.sleep(3) # secret"):
            with self.assertRaises(LabError) as error:
                run([sys.executable, "-c", code], timeout=0.3)
            self.assertNotIn("secret", str(error.exception))

    def test_ownership_requires_the_run_network_or_a_verified_namespace(self):
        arena = Arena(Path("/tmp"), "valkey")
        arena.networks = {arena.lan("a"): "my-network-id"}
        name = arena.name("a")
        info = {
            "Name": "/" + name,
            "Id": "mine",
            "HostConfig": {},
            "NetworkSettings": {"Networks": {arena.lan("a"): {"NetworkID": "other"}}},
        }
        self.assertFalse(arena.owns(info))
        info["NetworkSettings"]["Networks"][arena.lan("a")]["NetworkID"] = "my-network-id"
        self.assertTrue(arena.owns(info))
        info["Name"] = "/unrelated"
        self.assertFalse(arena.owns(info))
        arena.ids[name] = "4" * 64
        sync = {
            "Name": "/" + name + "-sync",
            "Id": "mine2",
            "NetworkSettings": {},
            "HostConfig": {"NetworkMode": "container:" + "4" * 64},
        }
        self.assertTrue(arena.owns(sync))
        sync["HostConfig"]["NetworkMode"] = "container:" + "0" * 64
        self.assertFalse(arena.owns(sync))

    def test_clickhouse_keeper_and_data_volumes_are_both_tracked(self):
        arena = Arena(Path("/tmp"), "clickhouse")
        arena.base = "10.1.2."
        arena.docker = Mock(return_value=json.dumps(dict([arena.label.split("=", 1)])))
        trial = Trial(arena, Path("clickduet"), "test-image")
        argv = trial.up_args("a", "b")
        self.assertIn("--keeper-data", argv)
        self.assertEqual(
            arena.volumes, {argv[argv.index("--data") + 1], argv[argv.index("--keeper-data") + 1]}
        )

    def test_dynamic_ports_stay_on_loopback_except_for_required_client_probes(self):
        for engine, internal in (
            ("valkey", 6379),
            ("etcd", 2379),
            ("mariadb", 3306),
            ("clickhouse", 9000),
            ("seaweedfs", 8888),
        ):
            with self.subTest(engine=engine):
                arena = Arena(Path("/tmp"), engine)
                arena.base = "10.1.2."
                arena.docker = Mock(return_value=json.dumps(dict([arena.label.split("=", 1)])))
                arena.port = Mock(side_effect=["12456", "17890"])
                trial = Trial(arena, Path("tool"), "image")
                arena.port.assert_not_called()
                for node, peer, expected in (("a", "b", "12456"), ("b", "a", "17890")):
                    argv = trial.up_args(node, peer)
                    host = expected if engine == "seaweedfs" else ""
                    self.assertEqual(argv[argv.index("--publish") + 1], f"127.0.0.1:{host}:{internal}")
                    if engine == "clickhouse":
                        self.assertEqual(argv[argv.index("--keeper-port") + 1], expected)
                    if engine == "seaweedfs":
                        self.assertEqual(trial.ports[node], expected)
                    self.assertEqual(
                        arena.port.call_count,
                        ("ab".index(node) + 1) if engine in ("clickhouse", "seaweedfs") else 0,
                    )

    def test_fixed_ports_skip_busy_and_prior_bindings_without_using_port_zero(self):
        arena = Arena(Path("/tmp"), "seaweedfs")
        with (
            patch("duet_lab.arena.socket.socket") as socket,
            patch("duet_lab.arena.secrets.randbelow", side_effect=[1, 2, 2, 3]) as random_port,
        ):
            bind = socket.return_value.__enter__.return_value.bind
            bind.side_effect = [OSError(errno.EADDRINUSE, "busy"), None, None]
            first = int(arena.port())
            second = int(arena.port())
            self.assertEqual(random_port.call_count, 4)
            self.assertNotEqual(first, second)
            self.assertEqual([c.args[0][1] for c in bind.call_args_list], [first - 1, first, second])
            for call in bind.call_args_list:
                addr, port = call.args[0]
                self.assertEqual(addr, "127.0.0.1")
                self.assertTrue(1024 < port < 30000)

    def test_exhausted_ports_fail_instead_of_looping_forever(self):
        arena = Arena(Path("/tmp"), "clickhouse")
        with patch("duet_lab.arena.socket.socket") as socket:
            bind = socket.return_value.__enter__.return_value.bind
            bind.side_effect = OSError(errno.EADDRINUSE, "busy")
            with self.assertRaisesRegex(LabError, "loopback"):
                arena.port()
            self.assertLessEqual(bind.call_count, 64)
        self.assertFalse(arena.ports)

    def test_a_reused_volume_is_refused_before_a_node_can_write_to_it(self):
        arena = Arena(Path("/tmp"), "valkey")
        arena.docker = Mock(return_value='{"owner":"another"}')
        with self.assertRaises(LabError):
            arena.volume("a")
        self.assertFalse(arena.volumes)

    def test_changed_labels_prevent_removal_even_after_partial_start(self):
        arena = Arena(Path("/tmp"), "valkey")
        arena.docker = Mock(return_value="null")
        arena.volumes.add(arena.name("a") + "-data")
        arena.networks[arena.link] = "test-network-id"
        with self.assertRaisesRegex(LabError, "Cleanup incomplete"):
            arena.cleanup()
        self.assertFalse([c for c in arena.docker.call_args_list if c.args[:2] == ("volume", "rm")])
        arena.docker.assert_any_call("network", "rm", "test-network-id")

    def test_interrupt_unwinds_the_arena(self):
        arena = Arena(Path("/tmp"), "valkey")
        arena.prepare = Mock()
        arena.cleanup = Mock()
        with self.assertRaises(KeyboardInterrupt):
            with arena:
                raise KeyboardInterrupt
        arena.cleanup.assert_called_once()

    def test_cleanup_never_removes_unknown_objects(self):
        arena = Arena(Path("/tmp"), "valkey")
        arena.docker = Mock(return_value="")
        arena.cleanup()
        arena.docker.assert_not_called()

    def test_partial_setup_failure_still_runs_cleanup(self):
        arena = Arena(Path("/tmp"), "valkey")
        arena.prepare = Mock(side_effect=LabError("no more networks"))
        arena.cleanup = Mock()
        with self.assertRaisesRegex(LabError, "no more networks"):
            with arena:
                self.fail("setup should have failed")
        arena.cleanup.assert_called_once()


class Evidence(unittest.TestCase):
    def test_writer_audits_accept_only_known_faults_with_no_role_names(self):
        for code in (
            "a_role_unavailable",
            "b_grant_check",
            "a_unsafe_role",
            "b_unexpected_writer",
            "a_writer_missing",
            "a_app_sessions",
            "b_app_sessions",
            "a_prepared_transactions",
            "b_prepared_transactions",
            "a_drain_check",
            "b_drain_check",
            "managed_tables_mismatch",
        ):
            row = sample(False, nodes={"a": True, "b": True}, tool="pgduet", reasons=[code])
            self.assertEqual(observe("pgduet", 1, json.dumps(row)), row)
        with self.assertRaises(LabError):
            observe("pgduet", 1, json.dumps(dict(row, reasons=["user_acme_has_write_access"])))

    def test_mariadb_writer_audit_accepts_only_fixed_faults(self):
        for code in (
            "local_writer_unknown",
            "peer_unexpected_writer",
            "local_writer_missing",
            "peer_conflict_policy",
        ):
            row = sample(False, tool="mariaduet", nodes={"local": True, "peer": True}, reasons=[code])
            self.assertEqual(observe("mariaduet", 1, json.dumps(row)), row)
        with self.assertRaises(LabError):
            observe("mariaduet", 1, json.dumps(dict(row, reasons=["local_writer_is_alice"])))

    def test_transient_topology_fault_preserves_the_failed_check(self):
        report = sample(
            False,
            nodes={"local": True, "peer": True},
            reasons=["link_down", "unexpected_topology", "writes_blocked"],
            metrics={"local_primary": 1},
        )
        self.assertEqual(observe("valkeyduet", 1, json.dumps(report)), report)
        with self.assertRaises(LabError):
            observe("valkeyduet", 0, json.dumps(dict(report, healthy=True)))
        with self.assertRaises(LabError):
            observe("valkeyduet", 1, json.dumps(dict(report, reasons=["unexpected_topology_extra"])))

    def test_unreleased_clients_can_report_their_new_faults(self):
        for tool, role, codes in (
            ("valkeyduet", "local_primary", ("persistence_error", "memory_limit")),
            ("etcdduet", "local_lead", ("replication_stalled",)),
            ("mariaduet", None, ("local_history_lost", "peer_history_lost", "history_unknown")),
        ):
            for code in codes:
                with self.subTest(tool=tool, code=code):
                    row = sample(
                        False,
                        tool=tool,
                        nodes={"local": True, "peer": True},
                        reasons=[code],
                        metrics={role: 1} if role else {},
                    )
                    self.assertEqual(observe(tool, 1, json.dumps(row)), row)

    def test_etcd_with_three_voters_reports_the_third_node_and_its_faults(self):
        # Printed by the check of etcdduet with the stand-in answers of its test_expand.py.
        metrics = {
            "certificate_expiration_timestamp_seconds": 4000000000,
            "lag_entries": 0,
            "local_lead": 0,
        }
        up = {"local": True, "peer": True, "other": True}
        healthy = sample(True, tool="etcdduet", nodes=up, metrics=metrics)
        self.assertEqual(observe("etcdduet", 0, json.dumps(healthy)), healthy)
        for nodes, reasons in (
            (dict(up, other=False), ["other_unavailable"]),
            (dict(up, peer=False), ["peer_unavailable"]),
            (dict(up, peer=False, other=False), ["other_unavailable", "peer_unavailable"]),
            (up, ["peer_port_unreachable"]),
            (up, ["other_port_unreachable"]),
            (up, ["other_port_unreachable", "peer_port_unreachable"]),
        ):
            with self.subTest(reasons=reasons):
                row = sample(False, tool="etcdduet", nodes=nodes, reasons=reasons, metrics=metrics)
                self.assertEqual(observe("etcdduet", 1, json.dumps(row)), row)

    def test_a_third_node_is_only_accepted_where_etcdduet_defines_it(self):
        three = {"local": True, "peer": True, "other": True}
        metrics = {"certificate_expiration_timestamp_seconds": 1, "lag_entries": 0, "local_lead": 1}
        etcd = sample(True, tool="etcdduet", nodes=three, metrics=metrics)
        fault = dict(etcd, healthy=False, reasons=["other_port_unreachable"])
        pair = {"local": True, "peer": True}
        for tool, rc, report in (
            ("etcdduet", 0, dict(etcd, nodes=dict(three, fourth=True))),
            ("etcdduet", 0, dict(etcd, nodes=dict(pair, third=True))),
            ("etcdduet", 0, dict(etcd, nodes={"local": True, "other": True})),
            ("etcdduet", 0, dict(etcd, nodes=dict(three, other=False))),
            ("etcdduet", 0, dict(etcd, nodes=dict(three, other=1))),
            ("etcdduet", 0, dict(etcd, nodes=["local", "peer", "other"])),
            ("etcdduet", 1, dict(fault, reasons=["third_port_unreachable"])),
            ("etcdduet", 1, dict(fault, reasons=["other_port_unreachable", "192.0.2.3"])),
            # A pair has no third voter and does not probe the peer ports.
            ("etcdduet", 1, dict(fault, nodes=pair)),
            ("etcdduet", 1, dict(fault, nodes=pair, reasons=["other_unavailable"])),
            ("etcdduet", 1, dict(fault, nodes=pair, reasons=["peer_port_unreachable"])),
            ("valkeyduet", 0, sample(True, nodes=three)),
            ("valkeyduet", 1, sample(False, reasons=["other_port_unreachable"])),
        ):
            with self.subTest(tool=tool, nodes=report["nodes"], reasons=report["reasons"]):
                with self.assertRaises(LabError):
                    observe(tool, rc, json.dumps(report))

    def test_local_only_replica_reports_degraded_even_when_both_nodes_answer(self):
        report = sample(
            False,
            nodes={"local": True, "peer": True},
            reasons=["local_only"],
            metrics={"local_primary": 0, "lag_bytes": 0},
        )
        self.assertEqual(observe("valkeyduet", 1, json.dumps(report)), report)
        with self.assertRaises(LabError):
            observe("valkeyduet", 0, json.dumps(dict(report, healthy=True)))

    def test_monitor_is_not_allowed_to_report_an_inconsistent_or_wrong_pair(self):
        for report, rc in (
            (sample(True), 1),
            (sample(False), 0),
            (sample(True, tool="another"), 0),
            (sample(True, schema=2), 0),
            (sample(True, reasons=["secret!"]), 0),
            (sample(False, reasons=[]), 1),
            (sample(False), 2),
            (sample(True, metrics={"lag_bytes": "a password"}), 0),
        ):
            with self.assertRaises(LabError):
                observe("valkeyduet", rc, json.dumps(report))
        self.assertEqual(observe("valkeyduet", 1, json.dumps(sample(False))), sample(False))

    def test_unrecognized_protocol_fields_and_values_fail_closed(self):
        for report in (
            sample(True, schema=True),
            sample(True, schema=1.0),
            sample(True, secret="ignored"),
            sample(True, metrics={}),
            sample(True, metrics={"lag_bytes": 0, "local_primary": 2}),
            sample(True, metrics={"lag_bytes": -1, "local_primary": 0}),
            sample(True, metrics={"lag_bytes": 0, "local_primary": 1, "unknown": 2}),
            sample(False, reasons=["confidential_value"]),
            sample(False, reasons=["peer_unavailable", "peer_unavailable"]),
        ):
            with self.subTest(report=report), self.assertRaises(LabError):
                observe("valkeyduet", int(not report["healthy"]), json.dumps(report))
        text = json.dumps(sample(True)).replace('"schema": 1', '"schema": 2, "schema": 1')
        with self.assertRaises(LabError):
            observe("valkeyduet", 0, text)

    def test_last_read_precedes_completion_of_final_verification(self):
        trial = Mock(spec=Trial)
        trial.probe.side_effect = [sample(True), sample(False), sample(True)]
        values = iter([("v1", "v1"), ("v2", "v1"), ("v2", "v2")])
        clock = 10.0

        def read():
            nonlocal clock
            clock += 0.25
            return next(values)

        def verify():
            nonlocal clock
            clock += 1

        trial.read.side_effect = read
        trial.verify.side_effect = verify
        with patch("duet_lab.trials.time.monotonic", side_effect=lambda: clock):
            run = Trial.exercise(trial)
        self.assertEqual([step["elapsed_ms"] for step in run["steps"]], [250, 500, 750])
        self.assertEqual(run["duration_ms"], 1750)

    def test_report_requires_observed_staleness_and_verified_recovery(self):
        trial = Mock(spec=Trial)
        trial.probe.side_effect = [sample(True), sample(False), sample(True)]
        trial.read.side_effect = [("v1", "v1"), ("v2", "v1"), ("v2", "v2")]
        trial.verify.side_effect = LabError("verification failed")
        with self.assertRaisesRegex(LabError, "verification failed"):
            Trial.exercise(trial)
        trial.cut.assert_called_once()
        trial.heal.assert_called_once()
        trial.verify.assert_called_once()
        trial.write.assert_any_call("v1")
        trial.write.assert_any_call("v2")


if __name__ == "__main__":
    unittest.main()
