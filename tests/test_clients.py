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
            {"clickduet", "etcdduet", "valkeyduet"},
        )
        self.assertEqual(bundle.inventory(["s3duet"]), {"s3duet": actual["s3duet"]})
        engines = clients.live_pins()
        for engine, old in read_pins(ROOT / "engines.lock.json").items():
            self.assertEqual(engines[engine], {**old, **actual[old["tool"]]})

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
            lambda x: x["pgduet"]["files"].update({"sql/pgduet.sql": "a" * 63}),
            lambda x: x["gitduet"]["files"].update({"bin/gitduet": "a" * 64}),
            lambda x: x["s3duet"]["reports"].update({"../two-guest.json": "a" * 64}),
            lambda x: x["natsduet"].update(reports={}),
            lambda x: x["clickduet"]["reports"].pop("test/results/rolling-reboot.json"),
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


class MeasurementSources(unittest.TestCase):
    def test_checkpoints_distinguish_the_two_sets_of_inputs(self):
        old = read_recording(ROOT / "examples/attempts.json")
        attempts.validate(old)
        row = copy.deepcopy(old)
        row["schema"] = 2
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
        row["schema"] = 2
        with self.assertRaises(LabError):
            confirmations.validate(row)
        current = clients.live_pins()
        for engine in ("mariadb", "valkey"):
            row[engine].update(confirmations.source(current[engine]))
        confirmations.validate(row)
        row["mariadb"] = old["mariadb"]
        with self.assertRaises(LabError):
            confirmations.validate(row)


class UpgradeEvidence(unittest.TestCase):
    def test_rc1_and_current_kit_match_the_two_host_trial(self):
        measured = read_recording(ROOT / "examples/upgrade-rc1.json")
        self.assertEqual(measured["guests"], 2)
        self.assertEqual(measured["hosts"], 2)
        archives = measured["archive_sha256"]
        for key, name in (("rc1", "fieldwork"), ("candidate", "duet-tools")):
            record = ROOT / "examples" / (name + ".sha256")
            self.assertEqual(record.read_text(), archives[key] + "  duet-tools.tar\n")
        old = bundle.recorded_inventory(None)
        new = bundle.inventory(None)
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
