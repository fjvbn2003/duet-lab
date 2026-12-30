"""Keep the current client selection separate from historical replay inputs."""

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from duet_lab import attempts, bundle, catalog, clients, confirmations
from duet_lab.arena import LabError
from duet_lab.report import ROOT, read_recording
from duet_lab.sources import read_pins


class Selection(unittest.TestCase):
    def setUp(self):
        self.pins = read_recording(clients.LOCK)
        self.rows = read_recording(clients.TRIALS)

    def test_complete_archive_and_live_sources_use_current_evidence(self):
        actual = bundle.inventory(None)
        historical = bundle.recorded_inventory(None)
        self.assertEqual(set(actual), set(catalog.FIELDS))
        self.assertEqual(len(actual), 12)
        for name, entry in actual.items():
            self.assertEqual(entry["commit"], self.rows[name]["commit"])
            self.assertEqual(entry["files"]["bin/" + name], self.rows[name]["source_sha256"])
            self.assertEqual(entry["files"], self.pins[name]["files"])
        self.assertEqual(
            {name for name in actual if actual[name]["files"] != historical[name]["files"]},
            set(actual),
        )
        self.assertEqual(bundle.inventory(["s3duet"]), {"s3duet": actual["s3duet"]})
        engines = clients.live_pins()
        for engine, old in read_pins(ROOT / "engines.lock.json").items():
            self.assertEqual(engines[engine], {**old, **actual[old["tool"]]})

    def test_archive_and_current_locks_are_not_interchangeable(self):
        previous = ROOT / "examples" / "rc2"
        locks = read_recording(previous / "clients.lock.json")
        rows = read_recording(previous / "client-trials.json")
        clients.validate(locks, rows, current=False)
        with self.assertRaises(LabError):
            clients.validate(locks, rows)
        with self.assertRaises(LabError):
            clients.validate(self.pins, self.rows, current=False)
        for bad in (self.pins, {}, {"pgduet": locks["pgduet"]}):
            with patch.object(clients, "read_recording", side_effect=[bad, rows]), self.assertRaises(LabError):
                clients.measurement_pins(2)
        with patch.object(clients, "read_recording", side_effect=FileNotFoundError), self.assertRaises(LabError):
            clients.measurement_pins(2)

    def test_wrong_commit_with_identical_source_bytes(self):
        self.rows["pgduet"]["commit"] = "a" * 40
        with self.assertRaises(LabError):
            clients.validate(self.pins, self.rows)

    def test_even_subset_rejects_incomplete_or_rebound_lock(self):
        for change in (
            lambda x: x.pop("pgduet"),
            lambda x: x.update(unknown={}),
            lambda x: x["pgduet"].update(commit="a" * 40),
            lambda x: x["pgduet"]["files"].pop("sql/pgduet.sql"),
            lambda x: x["pgduet"]["files"].pop("lib/serve.py"),
            lambda x: x["pgduet"]["reports"].pop("test/results/ubuntu/approved-route.json"),
            lambda x: x["pgduet"]["files"].update({"lib/other.py": "5" * 64}),
            lambda x: x["valkeyduet"]["files"].update({"lib/serve.py": "5" * 64}),
            lambda x: x["ociduet"].update(reports={"tests/two-guest.json": "0" * 64}),
            lambda x: x["pgduet"]["files"].update({"sql/pgduet.sql": "a" * 63}),
            lambda x: x["gitduet"]["files"].update({"bin/gitduet": "a" * 64}),
            lambda x: x["s3duet"]["reports"].update({"../two-guest.json": "a" * 64}),
            lambda x: x["natsduet"].update(reports={}),
            lambda x: x["clickduet"]["reports"].pop("test/results/ubuntu/rolling-reboot.json"),
            lambda x: x["valkeyduet"]["files"].update({"bin/valkeyduet": True}),
            lambda x: x["pgduet"].update(extra=1),
            lambda x: x.update(s3duet=None),
        ):
            pins = copy.deepcopy(self.pins)
            change(pins)
            with (
                self.subTest(change=change),
                patch.object(clients, "read_recording", side_effect=[pins, self.rows]),
                self.assertRaises(LabError),
            ):
                bundle.inventory(["couchduet"])

    def test_inconsistent_derived_trials(self):
        for key, bad in (
            ("guests", 2.0),
            ("guests", 1),
            ("source_sha256", False),
            ("observed_at", "2025-03-04"),
            ("observed_at", 0),
            ("facts", {}),
        ):
            rows = copy.deepcopy(self.rows)
            rows["s3duet"][key] = bad
            with self.subTest(key=key, value=bad), self.assertRaises(LabError):
                clients.validate(self.pins, rows)

    def test_duplicate_key_and_missing_lock_never_select_old_drivers(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "clients.lock.json"
            with patch.object(clients, "LOCK", path):
                with self.assertRaises(LabError):
                    bundle.inventory(None)
                one = json.dumps(self.pins)
                path.write_text('{"gitduet": {},' + one[1:])
                with self.assertRaises(LabError):
                    bundle.inventory(None)

    def test_package_compares_raw_reports_and_recomputed_measurements(self):
        name = "pgduet"
        pin = self.pins[name]
        row = self.rows[name]
        with patch.object(catalog, "evidence", return_value=(row, pin["files"], pin["reports"])):
            clients.verify_tree(name, pin, row, self.fail)
        for data in (
            ({**row, "observed_at": "2027-01-01T12:52:00+00:00"}, pin["files"], pin["reports"]),
            (row, {**pin["files"], "sql/pgduet.sql": "0" * 64}, pin["reports"]),
            (row, pin["files"], {key: "0" * 64 for key in pin["reports"]}),
        ):
            with patch.object(catalog, "evidence", return_value=data), self.assertRaises(LabError):
                clients.verify_tree(name, pin, row, self.fail)

    def test_the_current_probe_and_reboots_are_verified_in_the_same_source_tree(self):
        name = "pgduet"
        code = {"bin/pgduet": b"program", "lib/serve.py": b"probe", "sql/pgduet.sql": b"sql"}
        hashes = {path: bundle.sha(data) for path, data in code.items()}
        trial = {
            "observed_at": "2026-12-30T12:00:00+00:00",
            "guests": 2,
            "source_sha256": hashes,
        }
        trial.update(engine="postgres", source="b" * 40, server_version="16.16", pinned="sha256:fixture")
        observations = []
        for i, event in enumerate(("migration", "reboot_b", "reboot_a"), 1):
            observations.append(
                dict(
                    event=event,
                    read_before_write=[f"v{i}"] * 2,
                    read_after_write=[f"v{i + 1}"] * 2,
                    verified=True,
                    ssh_boot_id_observed_ms=100 if i > 1 else None,
                )
            )
        boot = dict(
            source_sha256=hashes["bin/pgduet"],
            sql_sha256=hashes["sql/pgduet.sql"],
            source=trial["source"],
            observations=observations,
            post_reboot_promtool=True,
            engine="postgres",
            server_version="16.16",
            pinned="sha256:fixture",
        )
        route = dict(
            source_sha256=hashes.copy(),
            runs=[
                dict(
                    guests=2,
                    probe_location=["a", "b"],
                    pgduet=trial["source"],
                    matches_local=True,
                    cleaned=True,
                    result=dict(
                        version=ver,
                        closed=[35] * 5,
                        states=["HELD", "OPEN", "HELD", "HELD", "HELD", "HELD", "OPEN", "HELD"],
                        writers=["A", "B"],
                        orders_a=[1, 2, 3],
                        orders_b=[1, 2, 3],
                        moves_a=0,
                        moves_b=0,
                        foreign_keys_ok=True,
                        direct_rejections=["42501"] * 5,
                        direct_rollbacks=["A", "B"],
                    ),
                )
                for ver in ("16.16", "19.0")
            ],
        )
        reports = {
            "test/results/ubuntu/two-guest.json": json.dumps(trial).encode(),
            "test/results/ubuntu/rolling-reboot.json": json.dumps(boot).encode(),
            "test/results/ubuntu/approved-route.json": json.dumps(route).encode(),
        }
        files = {**code, **reports}
        with patch.object(catalog, "summarize", return_value=(100, 200, 2)):
            row, sources, evidence = catalog.evidence(name, "a" * 40, files.__getitem__, current=True)
            self.assertEqual(sources, hashes)
            self.assertEqual(set(evidence), set(reports))
            lock = dict(commit="a" * 40, files=hashes, reports=evidence)
            clients.verify_tree(name, lock, row, files.__getitem__)
            for key in files:
                with self.subTest(key=key), self.assertRaises(LabError):
                    clients.verify_tree(name, lock, row, lambda k: files[k] + (b" " if k == key else b""))
            for bad in (dict(hashes, **{"lib/extra.py": "a" * 64}), {"bin/pgduet": hashes["bin/pgduet"]}):
                trial["source_sha256"] = bad
                files["test/results/ubuntu/two-guest.json"] = json.dumps(trial).encode()
                with self.assertRaises(LabError):
                    catalog.evidence(name, "a" * 40, files.__getitem__, current=True)
            for record, patch_data in (
                ("rolling-reboot", lambda r: r.update(sql_sha256="old")),
                ("rolling-reboot", lambda r: r.update(source="c" * 40)),
                ("rolling-reboot", lambda r: r["observations"][1].update(ssh_boot_id_observed_ms=True)),
                ("rolling-reboot", lambda r: r["observations"][2].update(ssh_boot_id_observed_ms=-10)),
                ("approved-route", lambda r: r["runs"][0]["result"].update(states=["OPEN"] * 8)),
                ("approved-route", lambda r: r["runs"][1].update(cleaned=False)),
                ("approved-route", lambda r: r["runs"][1].update(matches_local=False)),
                ("approved-route", lambda r: r["runs"][0].update(pgduet="d" * 40)),
                ("rolling-reboot", lambda r: r.update(server_version="9.6")),
                ("rolling-reboot", lambda r: r.update(pinned="different image")),
                ("rolling-reboot", lambda r: r["observations"][1].update(read_before_write=["v1", "v2"])),
                ("rolling-reboot", lambda r: r["observations"].pop()),
                ("approved-route", lambda r: r["source_sha256"].update({"lib/serve.py": "old"})),
                ("approved-route", lambda r: r["runs"].pop()),
                ("approved-route", lambda r: r["runs"][0].update(guests=2.0)),
                ("approved-route", lambda r: r["runs"][1]["result"].update(version="16.16")),
                ("approved-route", lambda r: r["runs"][1]["result"].update(closed=[35, 35, 35, 34, 35])),
                ("approved-route", lambda r: r["runs"][0]["result"].update(orders_b=[1, 2])),
                ("approved-route", lambda r: r["runs"][0]["result"].update(direct_rollbacks=[])),
            ):
                path = "test/results/ubuntu/" + record + ".json"
                files.update(reports)
                bad = json.loads(reports[path])
                patch_data(bad)
                files[path] = json.dumps(bad).encode()
                with self.subTest(record=record, change=patch_data), self.assertRaises(LabError):
                    catalog.evidence(name, "a" * 40, files.__getitem__, current=True)

        for engine, field in (("clickhouse", "strict_boot"), ("seaweedfs", "sync_restarted_with_server")):
            current = dict(boot, engine=engine)
            with self.subTest(engine=engine):
                catalog.check_reboot(current, dict(current, **{field: True}))
                for value in (False, 1, None):
                    with self.subTest(value=value), self.assertRaises(LabError):
                        catalog.check_reboot(current, dict(current, **{field: value}))

    def test_trial_git_tree_read_is_local_and_checked(self):
        name = "sqliteduet"
        code = b"sample"
        body = {
            "observed_at": "2026-12-14T03:00:00+00:00",
            "guests": 2,
            "source_sha256": hashlib.sha256(code).hexdigest(),
        }
        payload = {"bin/" + name: code, "tests/two-guest.json": json.dumps(body).encode()}
        with (
            patch.object(catalog, "fetch", side_effect=AssertionError),
            patch.object(catalog, "summarize", return_value=(1, 1, 4)),
        ):
            row, files, reports = catalog.evidence(name, "1" * 40, payload.__getitem__)
            self.assertEqual(row["source_sha256"], files["bin/sqliteduet"])
            self.assertEqual(
                reports,
                {"tests/two-guest.json": hashlib.sha256(payload["tests/two-guest.json"]).hexdigest()},
            )
            payload["bin/sqliteduet"] += b"\n"
            with self.assertRaises(LabError):
                catalog.evidence(name, "1" * 40, payload.__getitem__)


class AdditionalTrials(unittest.TestCase):
    def test_current_only_requires_supplemental_reports(self):
        for name, files in (
            ("gitduet", ["sha1.json", "sha256.json"]),
            ("weedduet", ["quadlet-start.json"]),
            ("clickduet", ["first-start.json"]),
        ):
            with self.subTest(name=name):
                paths = catalog.report_paths(name, current=True)
                self.assertEqual([Path(path).name for path in paths[-len(files):]], files)
                old = catalog.report_paths(name, current=False)
                self.assertFalse(any(Path(path).name in files for path in old))

    def test_dependent_sync_is_only_removed_from_the_managed_pair(self):
        for key in ("mount", "legacy", "managed"):
            outcome = {
                "inspection_read_only": True, "replacement_blocked": True,
                "server_untouched": True, "marker_unchanged": True,
                "stopped_sync_removed": key == "managed", "refused": key != "managed",
                "mount_count": 0 if key == "managed" else 1, "retry_noop": key == "managed",
            }
            catalog.check_sync_case(key, outcome)
            for attr in ("marker_unchanged", "stopped_sync_removed", "server_untouched", "mount_count"):
                with self.subTest(key=key, attr=attr), self.assertRaises(LabError):
                    catalog.check_sync_case(key, {**outcome, attr: not outcome[attr]})

    def test_seaweedfs_needs_the_server_exit_even_when_systemctl_succeeded(self):
        stop = dict(
            state="inactive", status="success", ms=12010, exit=0,
            server_timeout=60, signal_timeout=False,
        )
        paired = dict(stop, systemd_timeout=90, systemctl_exit=0, starts_logged=3, stops_logged=2)
        single = dict(stop, readback=True)
        killed = dict(exit=137, down_exit_codes=[1, 1], same_server=True, volume_kept=True,
                      wrong_role_refused=True, wrong_role_readback=True)
        host = dict(paired=paired, stop1=single, stop2=single.copy(), forced_exit=killed)
        trial = {"a": host, "b": copy.deepcopy(host)}
        catalog.check_shutdown(trial)
        with self.assertRaises(LabError):
            catalog.check_shutdown({"a": host})
        for name in trial:
            for part, key, value in (
                ("paired", "exit", 137), ("paired", "exit", False), ("paired", "systemctl_exit", 1),
                ("paired", "status", "exit-code"), ("paired", "state", "failed"),
                ("paired", "systemd_timeout", 60), ("paired", "stops_logged", 0),
                ("stop1", "signal_timeout", True), ("stop2", "server_timeout", 10),
                ("stop2", "readback", False), ("stop2", "ms", True),
                ("forced_exit", "volume_kept", False), ("forced_exit", "same_server", False),
                ("forced_exit", "wrong_role_refused", False), ("forced_exit", "wrong_role_readback", False),
                ("forced_exit", "exit", 0), ("forced_exit", "down_exit_codes", [1, 0]),
                ("forced_exit", "down_exit_codes", [True, True]),
            ):
                row = copy.deepcopy(trial)
                row[name][part][key] = value
                with self.subTest(host=name, part=part, key=key, value=value), self.assertRaises(LabError):
                    catalog.check_shutdown(row)

    def test_sync_must_start_without_a_local_connection_refusal_on_either_host(self):
        ok = dict(restarts=0, activation_lines=1, local_error=0, refused_local=0, failed=0)
        catalog.check_filer_start({"a": ok, "b": ok})
        with self.assertRaises(LabError):
            catalog.check_filer_start({"a": ok})
        for attr, value in (
            ("restarts", -1), ("failed", 1), ("activation_lines", 0),
            ("local_error", 1), ("refused_local", 1), ("refused_local", False),
        ):
            for host in ("a", "b"):
                rows = {"a": ok, "b": ok, host: {**ok, attr: value}}
                with self.subTest(host=host, attr=attr, value=value), self.assertRaises(LabError):
                    catalog.check_filer_start(rows)

    def test_dns_failure_creates_no_resources(self):
        hosts = dict(source_sha256="f" * 64, dns_enabled=False, exit_status=1, keeper_named=True,
                     config_created=False, containers=0, volumes=0)
        for role in ("lead", "follow"):
            record = dict(hosts, role=role)
            catalog.check_dns(record, role, hosts["source_sha256"], False)
            for attr in ("config_created", "dns_enabled", "containers", "volumes"):
                with self.subTest(role=role, attr=attr), self.assertRaises(LabError):
                    catalog.check_dns({**record, attr: True}, role, hosts["source_sha256"], False)
            with self.assertRaises(LabError):
                catalog.check_dns(record, role, hosts["source_sha256"], True)


class MeasurementSources(unittest.TestCase):
    def test_checkpoints_distinguish_the_two_sets_of_inputs(self):
        old = read_recording(ROOT / "examples/attempts.json")
        attempts.validate(old)
        row = copy.deepcopy(old)
        row["schema"] = 3
        with self.assertRaises(LabError):
            attempts.validate(row)
        current = clients.live_pins()
        for pair in row["pairs"]:
            pair["source"] = current[pair["engine"]]["commit"]
        attempts.validate(row)
        row["pairs"][1]["source"] = old["pairs"][1]["source"]
        with self.assertRaises(LabError):
            attempts.validate(row)

    def test_both_confirmation_cases_must_belong_to_the_selected_edition(self):
        old = read_recording(confirmations.FILES[0])
        confirmations.validate(old)
        row = copy.deepcopy(old)
        row["schema"] = 3
        with self.assertRaises(LabError):
            confirmations.validate(row)
        current = clients.live_pins()
        for engine in ("mariadb", "valkey"):
            row[engine].update(confirmations.source(current[engine]))
        confirmations.validate(row)
        row["mariadb"] = old["mariadb"]
        with self.assertRaises(LabError):
            confirmations.validate(row)

    def test_rc2_comparisons_still_use_the_original_tools(self):
        old = clients.measurement_pins(2)
        new = clients.measurement_pins(3)
        self.assertEqual(new, clients.live_pins())
        self.assertNotIn("lib/serve.py", old["postgres"]["files"])
        self.assertIn("lib/serve.py", new["postgres"]["files"])
        for schema in (False, 2.0, 3.0, "3", 4):
            with self.subTest(schema=schema), self.assertRaises(LabError):
                clients.measurement_pins(schema)
        row = copy.deepcopy(read_recording(ROOT / "examples/attempts.json"))
        row["schema"] = 2
        for pair in row["pairs"]:
            pair["source"] = old[pair["engine"]]["commit"]
        attempts.validate(row)
        row["schema"] = 3
        with self.assertRaises(LabError):
            attempts.validate(row)
        row = copy.deepcopy(read_recording(confirmations.FILES[0]))
        row["schema"] = 2
        for engine in ("mariadb", "valkey"):
            row[engine].update(confirmations.source(old[engine]))
        confirmations.validate(row)
        row["schema"] = 3
        with self.assertRaises(LabError):
            confirmations.validate(row)


class UpgradeEvidence(unittest.TestCase):
    def test_rc1_and_rc2_still_match_the_original_two_host_trial(self):
        measured = read_recording(ROOT / "examples/upgrade-rc1.json")
        self.assertEqual(measured["guests"], 2)
        self.assertEqual(measured["hosts"], 2)
        archives = measured["archive_sha256"]
        for key, name in (("rc1", "fieldwork"), ("candidate", "rc2/duet-tools")):
            record = ROOT / "examples" / (name + ".sha256")
            self.assertEqual(record.read_text(), archives[key] + "  duet-tools.tar\n")
        old = bundle.recorded_inventory(None)
        previous = clients.rc2_selection()
        new = {tool: clients.driver(pin) for tool, pin in previous.items()}
        self.assertEqual(measured["checked_tools_per_guest"], len(new))
        changed = sorted("bin/" + k for k in new if new[k]["files"] != old[k]["files"])
        self.assertEqual(changed, measured["changed_client_files"])
        self.assertEqual(old["sqliteduet"]["files"], new["sqliteduet"]["files"])
        self.assertEqual(
            [s["selected"] for s in measured["operator_selections"]],
            [
                ["RC1", "RC1"],
                ["RC1", "candidate"],
                ["candidate", "candidate"],
                ["RC1", "candidate"],
                ["RC1", "RC1"],
            ],
        )
        self.assertIs(measured["refused_previous_request"], True)
        self.assertEqual(measured["published_after_refusal"], 0)
        first, second, rollback = measured["restores"]
        self.assertEqual(first["restored"], [42])
        self.assertEqual(first["missing"], [43])
        for step in first, second:
            self.assertEqual(step["acknowledged"], [42, 43])
            self.assertIs(step["mismatch_refused"], True)
        for step in second, rollback:
            self.assertEqual(step["restored"], [42, 43])
            self.assertEqual(step["missing"], [])

    def test_two_guest_rollout_uses_the_same_tools_as_the_guide(self):
        from handbook.rollouts import steps

        measured = read_recording(ROOT / "examples/upgrade-rc2.json")
        self.assertEqual(measured["guests"], 2)
        self.assertIs(measured["synthetic"], True)
        self.assertIs(measured["isolated_loopback"], True)
        for label, where in (("RC2", "rc2/"), ("candidate", "")):
            digest = (ROOT / "examples" / (where + "duet-tools.sha256")).read_text()
            self.assertEqual(digest, measured["archive_sha256"][label] + "  duet-tools.tar\n")

        def files(key, locks):
            checked = measured["checked_per_guest"][key]
            self.assertEqual(checked["tools"], len(locks))
            self.assertEqual(checked["reports"], sum(len(v["reports"]) for v in locks.values()))
            return {p: h for row in locks.values() for p, h in row["files"].items()}

        old = files("RC2", clients.rc2_selection())
        new = files("candidate", clients.selection()[0])
        self.assertEqual(sorted(p for p in old if old[p] != new[p]), measured["changed_files"])
        self.assertEqual(sorted(new.keys() - old.keys()), ["lib/serve.py"])
        self.assertEqual(measured["removed_on_rollback"], measured["added_files"])
        self.assertEqual(measured["added_files"], ["lib/serve.py"])
        self.assertEqual(measured["pgduet_without_server"], {"writer": 503, "health": 503, "state": 200})
        self.assertEqual(measured["pgduet_version_both"], "0.1.0")

        labels = {"new": "candidate", "RC2": "RC2"}
        expected = [[labels[a], labels[b]] for a, b, *_ in steps(lambda ko, en: en)]
        self.assertEqual([s["selected"] for s in measured["selections"]], expected)
        first, second, after = measured["restores"]
        self.assertIs(first["replay_refused"], True)
        self.assertEqual(first["published"], 0)
        self.assertEqual(first["acknowledged"], [42, 43])
        self.assertEqual(first["missing"], [43])
        self.assertEqual(first["restored"], [42])
        self.assertEqual(second["restored"], [42, 43])
        self.assertEqual(after["restored"], [42, 43])
        self.assertEqual(after["receiver"], "RC2")
        for attempt in (first, second, after):
            self.assertEqual(attempt["integrity"], "ok")
            self.assertIs(attempt["mismatch_refused"], True)
