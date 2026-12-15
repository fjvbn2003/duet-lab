"""Keep the public selector and offline alternatives guide in sync."""

import copy
import hashlib
import json
import unittest
from unittest import mock

from duet_lab import catalog, comparison
from duet_lab.arena import LabError
from duet_lab.report import read_recording


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.alts = read_recording(comparison.SOURCE)
        self.trials = read_recording(catalog.TRIALS)

    def test_every_tool_has_an_explicit_tradeoff_and_a_versioned_drill(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        self.assertEqual(set(rows), set(catalog.FIELDS))
        for name, entry in rows.items():
            for lang in ("en", "ko"):
                for key in ("question", "native", "fit", "cost", "outcome", "need", "prefer"):
                    self.assertTrue(entry[lang][key].strip())
                    self.assertNotEqual(entry["en"][key], entry["ko"][key])
            self.assertIn("/" + self.trials[name]["commit"] + "/", entry["trial"])
            self.assertTrue(entry["trial"].endswith("two-guest.json"))
            self.assertGreaterEqual(len(entry["sources"]), 2)

    def test_each_requirement_has_a_specific_next_step_in_both_languages(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for language in ("en", "ko"):
            guide = comparison.markdown(rows, language)
            steps = set()
            for name, row in rows.items():
                local = row[language]
                for key in ("existing_step", "duet_step"):
                    self.assertIn(local[key], guide)
                    self.assertNotIn(local[key], steps)
                    self.assertLessEqual(len(local[key]), 200)
                    steps.add(local[key])
                self.assertIn(name, local["duet_step"])
        self.assertIn("three", rows["etcdduet"]["en"]["existing_step"])
        self.assertIn("두 대", rows["etcdduet"]["ko"]["existing_step"])

    def test_comparison_tables_cover_every_engine_and_both_guides(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        guides = {lang: comparison.markdown(rows, lang) for lang in ("en", "ko")}
        for name, entry in rows.items():
            with self.subTest(project=name):
                self.assertEqual(len(entry["en"]["results"]), len(entry["ko"]["results"]))
                for lang, guide in guides.items():
                    table = entry[lang]["results"]
                    self.assertGreaterEqual(len(table), 3)
                    self.assertIn(len(table[0]), (3, 4))
                    for row in table:
                        self.assertEqual(len(row), len(table[0]))
                        self.assertIn("| " + " | ".join(row) + " |", guide)

    def test_translations_preserve_values_signs_units_and_column_positions(self):
        # A reader must get the same measurements in either language.
        for value in ("-1.5%", "1.5%", "+1.5", "+1.6%", "+1.5% 0"):
            data = copy.deepcopy(self.alts)
            data["pgduet"]["en"]["results"][1][-1] = "+1.5%"
            data["pgduet"]["ko"]["results"][1][-1] = value
            with self.subTest(value=value), self.assertRaises(LabError):
                comparison.compile_rows(data, self.trials)
        data = copy.deepcopy(self.alts)
        row = data["valkeyduet"]["ko"]["results"][1]
        row[1], row[2] = row[2], row[1]
        with self.assertRaises(LabError):
            comparison.compile_rows(data, self.trials)
        data = copy.deepcopy(self.alts)
        data["natsduet"]["en"]["results"][1][1] = "1, 3, 2"
        with self.assertRaises(LabError):
            comparison.compile_rows(data, self.trials)

    def test_keeper_votes_and_insert_timeouts_have_distinct_outcomes(self):
        row = comparison.compile_rows(self.alts, self.trials)["clickduet"]
        for lang in ("en", "ko"):
            for label in ("imok", "v1", "v2", "319"):
                self.assertIn(label, row[lang]["outcome"])

    def test_rejects_truncated_translations_repeated_rows_and_markup_in_tables(self):
        for edit in ("short", "translation", "empty", "markup", "duplicate", "wide", "type"):
            data = copy.deepcopy(self.alts)
            table = data["s3duet"]["ko"]["results"]
            if edit == "short":
                table[1].pop()
            if edit == "translation":
                table.pop()
            if edit == "empty":
                table[2][1] = ""
            if edit == "markup":
                table[1][2] = "</td>"
            if edit == "duplicate":
                table[1][0] = table[2][0]
            if edit == "wide":
                table[0][0] = "!" * 100
            if edit == "type":
                table[1] = "oops"
            with self.subTest(edit=edit), self.assertRaises(LabError):
                comparison.compile_rows(data, self.trials)

    def test_preserves_native_controls_and_distinguishes_unmeasured_products(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        self.assertIn("controls.json", rows["sqliteduet"]["proof"])
        self.assertIn("controls.json", rows["gitduet"]["proof"])
        self.assertIn("paired-benchmark", rows["pgduet"]["proof"])
        for name in ("valkeyduet", "weedduet"):
            self.assertEqual(rows[name]["kind"], "paired")
            for lang in ("en", "ko"):
                guide = comparison.markdown(rows, lang)
                self.assertIn("| " + name + " | `make compare`", guide)
                item = rows[name][lang]
                if name == "valkeyduet":
                    for label in ("FAILOVER", "switch", "Sentinel"):
                        self.assertIn(label, item["outcome"])
                if name == "weedduet":
                    for label in ("001", "filer.sync"):
                        self.assertIn(label, item["outcome"])

    def test_mariadb_separates_the_galera_disconnection_from_the_gtid_conflict_drill(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        row = rows["mariaduet"]
        self.assertEqual(row["kind"], "paired")
        self.assertIn("replication-modes.md", row["proof"])
        for lang in ("en", "ko"):
            observation = row[lang]["outcome"]
            self.assertIn("Galera", observation)
            self.assertIn("1047", observation)
            self.assertIn("GTID", observation)
            self.assertIn("IDEMPOTENT", str(row[lang]["results"]))
            self.assertIn("1062", str(row[lang]["results"]))
            guide = comparison.markdown(rows, lang)
            self.assertIn("| mariaduet | `make compare`", guide)
            self.assertIn("test/scenarios.sh t03 t04", guide)

    def test_unsafe_source_incomplete_text_or_spurious_category_is_rejected(self):
        for key, val in (
            ("kind", "winner"),
            ("sources", [["SQLite", "javascript:location.reload()"], ["PG", "https://example.org/"]]),
            (
                "sources",
                [["Bad", "https://git-scm.com@invalid.example/archive"], ["PG", "https://example.org/"]],
            ),
            ("sources", [["Bad", "https://git-scm.com/docs)"], ["PG", "https://example.org/"]]),
            ("ko", {"question": "질문"}),
            ("document", "../../elsewhere"),
        ):
            data = copy.deepcopy(self.alts)
            data["gitduet"][key] = val
            with self.subTest(key=key), self.assertRaises(LabError):
                comparison.compile_rows(data, self.trials)

    def test_raw_hash_checked_before_parsing(self):
        name = "valkeyduet"
        path = "roles.json"
        self.alts[name]["records"][path] = "e" * 64
        for row in self.alts.values():
            if row["document"] != "controls.json":
                row["sha256"] = hashlib.sha256(b"ok").hexdigest()
            for key in row["records"]:
                if key != path:
                    row["records"][key] = hashlib.sha256(b"ok").hexdigest()
        with (
            mock.patch.object(comparison, "fetch", return_value=b"ok"),
            mock.patch.object(comparison, "check_record"),
            self.assertRaisesRegex(LabError, "valkeyduet.*roles.json"),
        ):
            comparison.verify(self.alts, self.trials)

    def test_refuses_the_right_path_in_the_wrong_project(self):
        for key in ("document", "sources"):
            data = copy.deepcopy(self.alts)
            data["etcdduet"][key] = self.alts["pgduet"][key]
            with self.subTest(field=key), self.assertRaises(LabError):
                comparison.compile_rows(data, self.trials)

    def test_uses_real_reference_runs_for_the_four_archive_comparisons(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for name, script in (
            ("s3duet", "rclone"),
            ("ociduet", "skopeo"),
            ("natsduet", "mirror"),
            ("couchduet", "replicator"),
        ):
            self.assertEqual(rows[name]["kind"], "paired")
            self.assertTrue(rows[name]["proof"].endswith("/tests/" + script + ".json"))

    def test_runtime_comparisons_require_every_raw_result(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for tool in catalog.LIVE:
            records = rows[tool]["records"]
            self.assertTrue(records)
            for name, digest in records.items():
                self.assertRegex(name, r"^[a-z-]+\.json$")
                self.assertRegex(digest, r"^[a-f0-9]{64}$")
            del self.alts[tool]["records"]
            with self.subTest(tool=tool), self.assertRaises(LabError):
                comparison.compile_rows(self.alts, self.trials)
            self.alts[tool]["records"] = records
        for key in ("../../../elsewhere", "t03.json", "keeper-votes.json"):
            data = copy.deepcopy(self.alts)
            data["weedduet"]["records"][key] = "1" * 64
            with self.subTest(file=key), self.assertRaises(LabError):
                comparison.compile_rows(data, self.trials)

    def test_shared_tables_must_describe_each_host(self):
        cases = [
            (
                "weedduet",
                "conflict-repair.json",
                {
                    "before": {"files": [4, 4], "different_paths": 5},
                    "after_repair": {"copied": 3, "different_paths": 2},
                    "after_manual_resolution": {"identical": True, "read_data": True},
                },
                ("before", "files"),
                [4, 5],
            ),
            (
                "mariaduet",
                "replication-modes.json",
                {
                    "continue_mode": {
                        "swapped_keys": [10, 20],
                        "later_rows_applied": True,
                        "verification_after_repair": "identical",
                    },
                    "stop_mode": {
                        "duplicate_key": 20,
                        "error": 1062,
                        "later_rows_applied": False,
                        "verification_after_repair": "identical",
                    },
                },
                ("stop_mode", "error"),
                1047,
            ),
            (
                "couchduet",
                "replicator.json",
                {
                    "results": {"native": {"live_revisions": 2}, "reviewed": {"live_revisions": 1}},
                },
                ("results", "reviewed"),
                {"live_revisions": 2},
            ),
            (
                "natsduet",
                "mirror.json",
                {
                    "source_last": 4,
                    "source_gap": 2,
                    "resumed_at": 3,
                    "mirror_verified": [1, 2, 3, 4],
                    "standby_verified": [1, 2, 3],
                },
                ("standby_verified", 1),
                4,
            ),
        ]
        for tool, filename, sample, (category, field), changed in cases:
            trial, row = self.trials[tool], self.alts[tool]
            second = copy.deepcopy(sample)
            record = {"schema": 1, "sha256": {"bin/" + tool: trial["source_sha256"]}}
            if tool in catalog.LIVE:
                record["observations"] = [sample, second]
            else:
                record["observed"] = {"first": sample, "second": second}
            with self.subTest(tool=tool):
                comparison.check_record(tool, trial, row, filename, json.dumps(record).encode())
                second[category][field] = changed
                with self.assertRaises(LabError):
                    comparison.check_record(tool, trial, row, filename, json.dumps(record).encode())

    def test_partial_tree_recovery_does_not_count_as_approved_reconciliation(self):
        tool = "weedduet"
        trial, row = self.trials[tool], self.alts[tool]
        complete = {
            "after_refusals": [73, 100],
            "rejected_other_directory": True,
            "rejected_limit": 26,
            "approved_limit": 27,
            "preview_missing": 27,
            "copies": 27,
            "reconnected_and_verified": [100, 100],
            "repeated_apply_copies": 0,
        }
        record = {
            "schema": 1,
            "sha256": {"bin/" + tool: trial["source_sha256"]},
            "observations": [{"t11": complete}, {"t11": complete.copy()}],
        }

        def check():
            comparison.check_record(tool, trial, row, "restore-missing.json", json.dumps(record).encode())

        check()
        for key, bad in (
            ("copies", 26),
            ("after_refusals", [74, 100]),
            ("reconnected_and_verified", [99, 99]),
            ("repeated_apply_copies", False),
            ("rejected_other_directory", False),
        ):
            record["observations"][-1]["t11"] = dict(complete, **{key: bad})
            with self.subTest(key=key), self.assertRaises(LabError):
                check()
        self.assertIn("restore-missing.json", row["records"])
        for lang in ("ko", "en"):
            self.assertIn("27", row[lang]["outcome"])
            self.assertIn("restore-missing", row[lang]["duet_step"])
            self.assertIn(
                "test/scenarios.sh t03 t11",
                comparison.markdown(comparison.compile_rows(self.alts, self.trials), lang),
            )

    def test_rejects_mismatched_cli_and_same_error_in_both_table_languages(self):
        tool = "etcdduet"
        trial, row = self.trials[tool], self.alts[tool]
        record = {
            "schema": 1,
            "sha256": {"bin/" + tool: trial["source_sha256"]},
            "observations": [
                {
                    "os": host,
                    "e02": {"successful_writes_after_stop": int(writes)},
                    "e04": {"acked": int(acked), "missing_on_learner": int(missing)},
                }
                for host, writes, acked, missing in row["en"]["results"][1:]
            ],
        }

        def check():
            comparison.check_record(tool, trial, row, "quorum.json", json.dumps(record).encode())

        check()
        record["observations"][0]["e04"]["missing_on_learner"] = True
        with self.assertRaises(LabError):
            check()
        record["observations"][0]["e04"]["missing_on_learner"] = int(row["ko"]["results"][1][-1])
        record["sha256"]["bin/" + tool] = "a" * 64
        with self.assertRaises(LabError):
            check()
        record["sha256"]["bin/" + tool] = trial["source_sha256"]
        for language in ("ko", "en"):
            row[language]["results"][1][-1] = "999"
        with self.assertRaises(LabError):
            check()

    def test_proof_hashes_are_bound_to_the_reviewed_commit_and_document(self):
        data = copy.deepcopy(self.alts)
        for row in data.values():
            if row["document"] != "controls.json":
                row["sha256"] = hashlib.sha256(b"reviewed").hexdigest()
            for key in row["records"]:
                row["records"][key] = hashlib.sha256(b"reviewed").hexdigest()
        with (
            mock.patch.object(comparison, "fetch", return_value=b"reviewed") as fetch,
            mock.patch.object(comparison, "check_record") as check,
        ):
            comparison.verify(data, self.trials)
            raw = sum(len(row["records"]) for row in data.values())
            self.assertEqual(fetch.call_count, len(self.trials) - 2 + raw)
            self.assertEqual(check.call_count, raw + 4)
            for name in catalog.LIVE:
                for key in data[name]["records"]:
                    fetch.assert_any_call(
                        f"https://raw.githubusercontent.com/fjvbn2003/{name}/"
                        + self.trials[name]["commit"]
                        + "/test/results/"
                        + key
                    )
            for name, trial in self.trials.items():
                if name not in ("gitduet", "sqliteduet"):
                    fetch.assert_any_call(
                        "https://raw.githubusercontent.com/fjvbn2003/"
                        + name
                        + "/"
                        + trial["commit"]
                        + "/"
                        + data[name]["document"]
                    )
        with mock.patch.object(comparison, "fetch", return_value=b"changed"), self.assertRaises(LabError):
            comparison.verify(data, self.trials)
        with mock.patch.object(comparison, "fetch") as fetch, self.assertRaises(LabError):
            data["ociduet"]["document"] = "/private"
            comparison.verify(data, self.trials)
        fetch.assert_not_called()

    def test_refuses_a_forged_digest_on_the_local_controls(self):
        self.alts["gitduet"]["sha256"] = "a" * 64
        with self.assertRaises(LabError):
            comparison.compile_rows(self.alts, self.trials)

    def test_rejects_changed_inventory_and_mismatched_sources(self):
        del self.alts["pgduet"]
        with self.assertRaises(LabError):
            comparison.compile_rows(self.alts, self.trials)
        self.trials["weedduet"]["source_sha256"] = "0" * 64
        with self.assertRaises(LabError):
            comparison.compile_rows(read_recording(comparison.SOURCE), self.trials)

    def test_both_offline_languages_include_the_same_evidence(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for lang in ("ko", "en"):
            text = comparison.markdown(rows, lang)
            for name, entry in rows.items():
                self.assertIn("## " + name, text)
                self.assertIn(entry["trial"], text)
                self.assertIn(entry["proof"], text)
                self.assertEqual(set(entry["logs"]), set(entry["records"]))
                for url in entry["logs"].values():
                    self.assertIn(url, text)
                    self.assertIn(self.trials[name]["commit"], url)
                self.assertIn(entry[lang]["cost"], text)
                self.assertIn(entry[lang]["native"], text)
                for _, href in entry["sources"]:
                    self.assertIn(href, text)

    def test_no_unescaped_script_in_published_data(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        rows["natsduet"]["ko"]["fit"] = "</script><script>unsafe()</script>"
        html = comparison.html(rows)
        self.assertNotIn("@@ROWS@@", html)
        self.assertNotIn("</script><script>unsafe()", html)
        record = html.split('id="rows">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(record), rows)

    def test_streaming_control_uses_both_pinned_records(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        self.assertNotIn("policies", rows["mariaduet"])
        pg = rows["pgduet"]
        for lang in ("en", "ko"):
            control = pg["policies"][lang]
            self.assertEqual(len(control), 7)
            self.assertEqual([x[2] for x in control[1:]], ["v1", "v2", "v1", "v1", "v1", "v2"])
            self.assertIn("경고" if lang == "ko" else "warning", control[-2][1])
            self.assertNotIn("성공" if lang == "ko" else "success", control[-2][1])
            self.assertIn("0", control[-2][1])
            self.assertIn("5", control[-1][0])
            self.assertEqual(control[-1][1], control[2][1])
            self.assertIn("재연결 후" if lang == "ko" else "After reconnect", control[-1][1])
            markdown = comparison.markdown(rows, lang)
            self.assertIn("./duet-lab compare-postgres", markdown)
            self.assertIn("orders.html?lang=" + lang, markdown)
            for row in control:
                self.assertIn("| " + " | ".join(row) + " |", markdown)
        bad = copy.deepcopy(self.trials)
        bad["pgduet"]["commit"] = "f" * 40
        with self.assertRaises(LabError):
            comparison.compile_rows(self.alts, bad)

    def test_uncertain_request_tables_keep_both_observed_hosts_and_response_types(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for lang in ("en", "ko"):
            guide = comparison.markdown(rows, lang)
            for name, response in (("valkeyduet", "WAIT 0"), ("clickduet", "319")):
                table = rows[name]["attempts"][lang]
                self.assertEqual(len(table), 5)
                for i in (1, 3):
                    self.assertIn(response, table[i][1])
                    self.assertEqual(table[i][2:], ["1, 2", "1"])
                    self.assertEqual(table[i + 1][2:], ["1, 2", "1, 2"])
                for row in table:
                    self.assertIn("| " + " | ".join(row) + " |", guide)
            self.assertIn("python3 -m duet_lab.attempts", guide)
            self.assertIn("attempts.ko.md" if lang == "ko" else "attempts.md", guide)
        wrong = copy.deepcopy(self.trials)
        wrong["clickduet"]["commit"] = "0" * 40
        with self.assertRaises(LabError):
            comparison.compile_rows(self.alts, wrong)

    def test_filer_control_compares_visible_names_and_body_reads_on_two_hosts(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for lang in ("ko", "en"):
            guide = comparison.markdown(rows, lang)
            table = rows["weedduet"]["log_reads"][lang]
            self.assertEqual(
                [r[1:] for r in table[1:]],
                [["2", "12", "0"], ["2", "2", "10"], ["7", "7", "5"], ["12", "12", "0"]],
            )
            for row in table:
                self.assertIn("| " + " | ".join(row) + " |", guide)
            self.assertIn("./duet-lab compare-seaweedfs", guide)
            self.assertIn("seaweed.ko.md" if lang == "ko" else "seaweed.md", guide)
        old = copy.deepcopy(self.trials)
        old["weedduet"]["commit"] = "d" * 40
        with self.assertRaises(LabError):
            comparison.compile_rows(self.alts, old)

    def test_same_connection_waits_and_applied_rows_are_in_both_guides(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for lang in ("ko", "en"):
            guide = comparison.markdown(rows, lang)
            piece = rows["mariaduet"]["confirmation"][lang]
            self.assertEqual(
                [r[1:] for r in piece["table"][1:]],
                [
                    ["ON", "0", "v1"],
                    ["ON", "-1", "v1"],
                    ["OFF", "-1", "v2"],
                    ["OFF", "-1", "v2"],
                    ["ON", "0", "v4"],
                ],
            )
            vk = rows["valkeyduet"]["confirmation"][lang]
            self.assertEqual(
                [r[1:3] for r in vk["table"][1:]],
                [["1", "1 / 1"], ["0", "1 / 0"], ["1", "1 / 1"], ["1", "1 / 0"]],
            )
            self.assertIn("python3 -m duet_lab.confirmations", guide)
            self.assertIn("confirmations.ko.md" if lang == "ko" else "confirmations.md", guide)
            for case in (piece, vk):
                self.assertIn(case["title"], guide)
                for r in case["table"]:
                    self.assertIn("| " + " | ".join(r) + " |", guide)
        for name in ("valkeyduet", "mariaduet"):
            old = copy.deepcopy(self.trials)
            old[name]["source_sha256"] = "f" * 64
            with self.assertRaises(LabError):
                comparison.compile_rows(self.alts, old)

    def test_mirror_lag_is_recorded_separately_from_retained_sequences(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for lang in ("ko", "en"):
            guide = comparison.markdown(rows, lang)
            table = rows["natsduet"]["mirrors"][lang]
            self.assertEqual(
                [r[1:] for r in table[1:]],
                [["—", "1, 3, 5, 6"], ["0", "1, 2, 3, 5, 6"], ["0", "1, 3, 5, 6"], ["—", "1, 2, 3"]],
            )
            self.assertIn("python3 -m duet_lab.nats_control", guide)
            self.assertIn("mirrors.ko.md" if lang == "ko" else "mirrors.md", guide)
            for row in table:
                self.assertIn("| " + " | ".join(row) + " |", guide)
        for field in ("commit", "source_sha256"):
            old = copy.deepcopy(self.trials)
            old["natsduet"][field] = "b" * len(old["natsduet"][field])
            with self.assertRaises(LabError):
                comparison.compile_rows(self.alts, old)

    def test_recovery_window_uses_sqlite_rows_from_both_hosts(self):
        rows = comparison.compile_rows(self.alts, self.trials)
        for lang in ("ko", "en"):
            guide = comparison.markdown(rows, lang)
            item = rows["sqliteduet"]
            table = item["history"][lang]
            self.assertEqual([r[2] for r in table[1:]], ["1", "1, 3", "1, 2", "1, 3"])
            self.assertIn("Litestream 0.5.20", item[lang]["outcome"])
            self.assertIn("./duet-lab compare-sqlite", guide)
            self.assertIn("sqlite.ko.md" if lang == "ko" else "sqlite.md", guide)
            for row in table:
                self.assertIn("| " + " | ".join(row) + " |", guide)
        old = copy.deepcopy(self.trials)
        old["sqliteduet"]["commit"] = "b" * 40
        with self.assertRaises(LabError):
            comparison.compile_rows(self.alts, old)
