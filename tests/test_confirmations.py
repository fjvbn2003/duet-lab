"""Keep relay acknowledgements, visibility and local disk confirmations separate."""

import copy
import unittest

from duet_lab import confirmations as lab
from duet_lab.arena import LabError
from duet_lab.report import read_recording


class Acknowledgements(unittest.TestCase):
    def test_same_session_for_writes_and_both_waits(self):
        class Runtime:
            def __init__(self):
                self.calls = []

            def name(self, side):
                return side

            def docker(self, *argv, stdin, timeout):
                self.calls.append((argv, stdin))
                return "OK\n1\n1\n0"

        pair = type("Pair", (), {"a": Runtime()})()
        self.assertEqual(lab.pipeline(pair, 1), (1, [1, 0]))
        self.assertEqual(len(pair.a.calls), 1)
        args, text = pair.a.calls[0]
        self.assertEqual(args[:3], ("exec", "-i", "a"))
        self.assertEqual(text.splitlines(), ["SET job:1 v1", "WAIT 1 5000", "WAITAOF 1 1 5000"])

    def test_truncated_replies_and_missing_or_malformed_transaction_ids_stop_the_test(self):
        for msg in ("OK\n1", "OK\n1\n1", "ERR\n1\n1\n0", "OK\n1\n1\n2", "OK\n0\n1\n0\nOK"):
            with self.subTest(msg=msg), self.assertRaises(LabError):
                lab.valkey_reply(msg)
        for gtid in ("", "1-2-3", "0-1-3", "1-1-0", "1-1--5", "1-1-3,1-1-4", "1-1-3\n"):
            with self.subTest(gtid=gtid), self.assertRaises(LabError):
                lab.sequence(gtid)

    def test_valid_records_pin_the_distinct_controls_in_each_environment(self):
        for path in lab.FILES:
            data = read_recording(path)
            lab.validate(data)
            self.assertEqual(data["mariadb"]["steps"][1]["wait"], -1)
            self.assertEqual(data["mariadb"]["steps"][1]["yes"], 2)
            self.assertEqual(data["mariadb"]["steps"][1]["b"], ["v1"])
            self.assertEqual(data["mariadb"]["steps"][2]["wait"], 0)
            self.assertEqual(data["mariadb"]["steps"][3]["status"], "OFF")
            self.assertEqual(data["mariadb"]["steps"][4]["no"], 2)
            self.assertEqual(data["mariadb"]["steps"][5]["b"], ["v1", "v2", "v3", "v4"])
            self.assertEqual(data["valkey"]["aof"][1]["fsync"], [1, 0])
            self.assertEqual(data["valkey"]["rdb"]["wait"], 1)
            self.assertEqual(data["valkey"]["rdb"]["fsync"], [1, 0])

    def test_replay_does_not_infer_a_read_from_a_counter_or_durability_from_a_read(self):
        good = read_recording(lab.FILES[0])
        for path, value in [
            (("hosts",), True),
            (("valkey", "image"), "latest"),
            (("mariadb", "commit"), "f" * 40),
            (("mariadb", "sync_relay_log"), 0),
            (("mariadb", "steps", 1, "yes"), 1),
            (("mariadb", "steps", 1, "b"), ["v1", "v2"]),
            (("mariadb", "steps", 1, "gtid"), "1-2-4"),
            (("mariadb", "steps", 2, "gtid"), "1-1-8100"),
            (("mariadb", "steps", 3, "wait"), 0),
            (("mariadb", "steps", 3, "elapsed_ms"), 2),
            (("mariadb", "steps", 3, "status"), "ON"),
            (("mariadb", "steps", 4, "no"), 1),
            (("mariadb", "steps", 5, "a"), ["v4"]),
            (("valkey", "aof", 1, "b"), "v2"),
            (("valkey", "rdb", "fsync"), [1, 1]),
            (("valkey", "rdb", "wait"), True),
            (("valkey", "rdb", "b"), ""),
            (("valkey", "first_healthy", "b"), "unrelated"),
            (("valkey", "caught_up"), False),
            (("valkey", "raw"), "extra"),
        ]:
            bad = copy.deepcopy(good)
            target = bad
            for name in path[:-1]:
                target = target[name]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(LabError):
                lab.validate(bad)
