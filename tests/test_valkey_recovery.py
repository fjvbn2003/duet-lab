"""Replay the observed outcomes with synthetic IDs. The VM clocks are observations, not deadlines."""

import hashlib
import unittest

from duet_lab import bundle, ledger
from duet_lab.report import ROOT, read_recording


class ValkeyRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = read_recording(ROOT / "examples/valkey-recovery.json")

    def test_two_hosts_no_promotion_and_same_approved_client(self):
        data = self.report
        self.assertEqual(data["schema"], 1)
        self.assertEqual(data["guests"], 2)
        self.assertEqual(data["tool"], bundle.recorded_inventory(["valkeyduet"])["valkeyduet"]["commit"])
        self.assertEqual(data["engine"], read_recording(ROOT / "engines.lock.json")["valkey"]["image"])
        self.assertEqual(data["archive"], (ROOT / "examples/fieldwork.sha256").read_text().split()[0])
        for suffix in ("", ".ko"):
            doc = (ROOT / "docs" / ("confirmations" + suffix + ".md")).read_text(encoding="utf-8")
            paragraph, = (p for p in doc.split("\n\n") if "../examples/valkey-recovery.json" in p)
            self.assertIn("(../examples/fieldwork.sha256)", paragraph)
        self.assertEqual(data["changed_roles"], 0)
        self.assertEqual(data["retries"], 0)
        self.assertEqual(data["saved_volumes"], 2)
        self.assertEqual(data["offline_copy"], "network-none")
        for flag in ("readonly_b", "operator_restart", "unreachable_peer_refused", "clean"):
            self.assertIs(data[flag], True)
        self.assertEqual(data["connected"], dict(SET_OK=64, WAIT=1, WAITAOF=[1, 1]))
        self.assertEqual(data["partition"], dict(SET_OK=64, WAIT=0, WAITAOF=[1, 0]))

    def test_restoring_all_keys_does_not_change_client_confirmation(self):
        rows = [("req-%04d" % i).encode() for i in range(1, 129)]
        all_events = [(key, hashlib.sha256(key).hexdigest().encode()) for key in rows]
        for phase in ("offline", "isolated", "healed"):
            record = self.report[phase]
            nodes = ("b",) if phase == "offline" else ("a", "b")
            if phase == "offline":
                self.assertIs(record["wrong_hash_blocked"], True)
            for policy in ("set_only", "dual"):
                with self.subTest(phase=phase, policy=policy):
                    summary = record[policy]
                    strict = policy == "dual"
                    inputs = {"b": iter(all_events if phase == "healed" else all_events[:64])}
                    if "a" in nodes:
                        inputs["a"] = iter(all_events)
                    inputs["client"] = iter(all_events[:64] if strict else all_events)
                    if strict:
                        inputs["uncertain"] = iter(all_events[64:])
                    computed = ledger.merge(inputs, None, nodes, include_uncertain=strict)
                    for key, value in computed.items():
                        self.assertEqual(summary[key], value)
                    success = phase == "healed" and not strict
                    self.assertIs(summary["matches_client" if phase == "offline" else "matched"], success)
                    self.assertEqual(summary["exit_code"], 0 if success else 1)

    def test_all_nine_refusal_sequences_and_payloads(self):
        runs = self.report["limits"]
        self.assertEqual(sorted(r["lag"] for r in runs), [1, 1, 1, 2, 2, 2, 10, 10, 10])
        for r in runs:
            self.assertGreater(len(r["accepted_ms"]), 0)
            self.assertEqual(len(r["refused_ms"]), 5)
            clock = r["accepted_ms"] + r["refused_ms"]
            self.assertTrue(all(type(t) is int and t > 0 for t in clock))
            self.assertEqual(clock, sorted(clock))
            self.assertEqual(r["payloads_both"], len(r["accepted_ms"]) + 2)
            for flag in ("replica_readonly", "unchanged_processes", "no_replay", "clean"):
                self.assertIs(r[flag], True)
