"""Check that the diagram, transcript, collector and role rules use the same signals."""

import copy
import hashlib
import json
import unittest
from xml.etree import ElementTree

from duet_lab.collect import values
from duet_lab.recovery_view import exact
from handbook import role_flags
from handbook.metric_gap import seconds
from handbook.sources import ROOT


class PairRoles(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/role-flags.json").read_bytes())

    def test_six_diagrams_and_two_recovery_checks(self):
        rows = role_flags.readings(self.data)
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows["a_twice"]["flags"], [1, 1])
        self.assertEqual(rows["b_twice"]["flags"], [0, 0])
        self.assertEqual(rows["swapped"]["flags"], [0, 1])
        self.assertEqual(rows["missing"]["flags"], [1, None])
        self.assertEqual(rows["outage"]["flags"], [None, None])
        self.assertEqual(rows["restart"]["flags"], [1, 0])

    def test_refuse_a_changed_or_incomplete_story(self):
        for index, field, replacement in [
            (0, "flags", [True, 0]),
            (1, "targets", ["A", "B"]),
            (2, "flags", [1, 1]),
            (3, "flags", [1, 0]),
            (4, "after", []),
            (5, "before", ["DuetReplicationDegraded"]),
            (6, "healthy", [1, 1]),
            (7, "scenario", "normal"),
        ]:
            with self.subTest(field=field, index=index):
                evidence = copy.deepcopy(self.data)
                evidence["samples"][index][field] = replacement
                with self.assertRaises(ValueError):
                    role_flags.readings(evidence)

    def test_the_valkey_program_matches_the_client_list_in_the_rc2_zip(self):
        manifest = json.loads((ROOT / "examples/rc2/clients.lock.json").read_bytes())
        self.assertEqual(self.data["valkeyduet"], manifest["valkeyduet"]["commit"])
        self.assertEqual(self.data["kit_sha256"], "f5b8e68e8b069fb6ad26aea69864a7309596a5ae66c68e449dbf6436ba6be5a1")
        self.assertEqual(set(self.data["rules_sha256"]), {"rules.yml", "pair.example.yml", "roles.example.yml"})

    def test_check_times_and_the_replica_after_stopping_a(self):
        for field, value in [
            ("b_role", ["replica", "primary"]),
            ("during", ["A", "B"]),
            ("after", ["B"]),
        ]:
            evidence = copy.deepcopy(self.data)
            evidence["order_43"][field] = value
            with self.assertRaises(ValueError):
                role_flags.readings(evidence)
        for value in ("", None, "2020-01-01T00:00:00+00:00", "2026-12-31T15:00:00"):
            evidence = copy.deepcopy(self.data)
            evidence["samples"][6]["confirmed_utc"] = value
            with self.assertRaises(ValueError):
                role_flags.readings(evidence)

    def test_voting_member_trials_match_the_six_scrape_changes(self):
        evidence = json.loads((ROOT / "examples/voting-roles.json").read_bytes())
        self.assertEqual(evidence["lab"], "1fdcc256b02d841dd969f83429944aaec9bb6d17")
        self.assertEqual(evidence["kit_sha256"], "66853c3f746cb1226489a014c407a88d9218d023c63a5cdf639efd3a6f3f821d")
        for key in ("prometheus", "node_exporter", "scrape_seconds", "evaluation_seconds"):
            self.assertEqual(evidence[key], self.data[key])
        trials = evidence["trials"]
        self.assertEqual([row["tool"] for row in trials], ["etcdduet", "clickduet"])
        # These historical runs keep their image and client even when the current kit changes.
        tested = {
            "etcdduet": (
                "3.7.4", "a309e3eb4487e40358a6f93e44db85520b344d37",
                "gcr.io/etcd-development/etcd@sha256:47d217be8ec4ca943954b5f4bf8029ee9bc0ffb05fbe2a44d579a1f640e03ed4",
            ),
            "clickduet": (
                "26.8.61.11", "d377e6fe7bc7bea9a2e6d7aa778a2f450437dd1b",
                "clickhouse/clickhouse-server@sha256:3ae7c5fd68795510bed0e6dc38d6aeb7d54e60cea1732b16fc3ad787ab5036d6",
            ),
        }
        baseline = list(role_flags.readings(self.data).values())[:6]
        for run in trials:
            tool = run["tool"]
            self.assertEqual((run["server_version"], run["client"], run["image"]), tested[tool])
            self.assertEqual(run["role_metric"], f"duet_{tool}_local_lead")
            self.assertGreater(run["polls"], len(baseline))
            self.assertEqual(run["checks_per_host"], run["polls"] + 1)
            self.assertEqual(run["order_43"], {"before": ["A", "B"], "after": ["A", "B"]})
            self.assertEqual(len(run["samples"]), len(baseline))
            end = 0
            for row, expected in zip(run["samples"], baseline):
                start = seconds(row["changed_utc"])
                self.assertLessEqual(end, start)
                end = seconds(row["confirmed_utc"])
                self.assertGreater(end, start)
                for key in ("scenario", "targets", "flags", "healthy", "before", "after"):
                    self.assertTrue(exact(row[key], expected[key]), (tool, key, row["scenario"]))
            self.assertEqual(run["rules_sha256"].keys(), self.data["rules_sha256"].keys())
            for name, digest in run["rules_sha256"].items():
                rule = (ROOT / "monitoring" / name).read_bytes()
                if name == "rules.yml":
                    # The two roles trials used the earlier signed-window section.
                    self.assertEqual(digest, self.data["rules_sha256"][name])
                    continue
                self.assertEqual(hashlib.sha256(rule).hexdigest(), self.data["rules_sha256"][name])
                configured = rule.replace(b"tool: valkeyduet", f"tool: {tool}".encode())
                self.assertEqual(hashlib.sha256(configured).hexdigest(), digest)
            for suffix in ("", ".ko"):
                notes = (ROOT / f"monitoring/roles{suffix}.md").read_text(encoding="utf-8")
                self.assertIn(run["server_version"], notes)
                self.assertIn("examples/voting-roles.json", notes)

    def test_signals_are_generated_by_the_actual_collector(self):
        rules = (ROOT / "monitoring/roles.example.yml").read_text(encoding="utf-8")
        for tool, key in [
            ("valkeyduet", "local_primary"),
            ("clickduet", "local_lead"),
            ("etcdduet", "local_lead"),
        ]:
            report = {"healthy": True, "metrics": {key: 1}, "nodes": {"local": True, "peer": True}, "reasons": []}
            data = list(values(tool, "west", report))
            prefix = f"duet_{tool}_{key}"
            self.assertIn(f'{prefix}{{tool="{tool}",pair="west"}} 1', data)
            self.assertIn(f'{prefix}{{tool="{tool}"}}', rules)
        self.assertIn('duet_node_up{tool="etcdduet",node="other"}', rules)
        self.assertIn("roles.example.yml", (ROOT / "monitoring/rules.test.yml").read_text(encoding="utf-8"))

    def test_same_exercise_in_the_wiki_and_the_local_guide(self):
        guide = (ROOT / "docs/guide.html").read_text(encoding="utf-8")
        for lang, suffix, wiki in [("ko", ".ko", "-KO"), ("en", "", "")]:
            picture = f"role-flags.{lang}.svg"
            svg = (ROOT / "docs" / picture).read_bytes()
            self.assertEqual(svg, role_flags.poster(lang).encode())
            image = ElementTree.fromstring(svg)
            self.assertEqual(image.get("role"), "img")
            self.assertEqual(image.get("{http://www.w3.org/XML/1998/namespace}lang"), lang)
            article = (ROOT / f"wiki/Operations{wiki}.md").read_text(encoding="utf-8")
            start = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
            self.assertIn(picture, article)
            self.assertIn(f"#Pair-roles{wiki}", start)
            self.assertIn(f'id="Pair-roles{wiki}"', guide)
            for alert in ("DuetPairRoleMismatch", "DuetPairRoleReversed", "DuetPairRoleUnverified"):
                self.assertIn(alert, guide)
                self.assertIn(alert, (ROOT / f"monitoring/roles{suffix}.md").read_text(encoding="utf-8"))
            install = (ROOT / f"docs/deployment{suffix}.md").read_text(encoding="utf-8")
            self.assertIn("clients.lock.json", install)
            self.assertIn("engines.lock.json", install)
