"""Compare two JetStream mirrors with the previously approved replay on one second server."""

import base64
import copy
import unittest

from duet_lab import nats_control as trial
from duet_lab.arena import LabError
from duet_lab.report import read_recording


class CrossDomainTrial(unittest.TestCase):
    def test_only_the_matching_domain_source_and_separate_account_are_used(self):
        secrets = trial.credentials()
        a = trial.config("a", "10.9.0.2:7422", secrets)
        b = trial.config("b", "10.9.0.2:7422", secrets)
        self.assertIn('domain: "WEST"', a)
        self.assertIn('domain: "EAST"', b)
        self.assertIn('account: "MIRRORS"', b)
        self.assertIn("REVIEWED", b)
        self.assertNotIn(secrets["manual"], a)
        self.assertNotIn(secrets["primary"], b)
        self.assertNotIn(secrets["replica"], a)
        for conf in (a, b):
            self.assertIn(secrets["leaf"], conf)
        for address in (
            "example.com:7422",
            "127.0.0.1:abc",
            "10.1.2.3:443/other",
            "10.0.1.2:7422\nport: 22",
        ):
            with self.subTest(address=address), self.assertRaises(LabError):
                trial.config("b", address, secrets)
        with self.assertRaises(LabError):
            trial.config("a", "10.1.2.3:7422", dict(secrets, leaf='abc"'))

    def test_verify_payload_and_sequence_before_reporting_a_hit(self):
        row = dict(seq=2, subject="orders.done", data=base64.b64encode(b"order-2").decode())
        trial.verify_message(row, 2)
        for k, v in (
            ("seq", True),
            ("seq", 4),
            ("subject", "orders.other"),
            ("data", "%%%"),
            ("data", "dGVzdA=="),
        ):
            with self.assertRaises(LabError):
                trial.verify_message(dict(row, **{k: v}), 2)

    def test_read_back_all_available_messages_and_check_the_count(self):
        class Stream:
            def __init__(self):
                self.rows = {
                    k: dict(
                        seq=k,
                        subject="orders.done",
                        data=base64.b64encode(f"order-{k}".encode()).decode(),
                    )
                    for k in (1, 2, 3, 5, 6)
                }
                self.count = 5

            def api(self, op, params=None):
                if op == "INFO":
                    return dict(state=dict(last_seq=6, messages=self.count))
                if params["seq"] not in self.rows:
                    raise Missing()
                return dict(message=self.rows[params["seq"]])

        class Missing(Exception):
            pass

        stream = Stream()
        self.assertEqual(trial.readback(stream, 6, Missing), [1, 2, 3, 5, 6])
        del stream.rows[5]
        with self.assertRaises(LabError):
            trial.readback(stream, 6, Missing)

        stream.rows.clear()
        stream.count = False
        with self.assertRaises(LabError):
            trial.readback(stream, 6, Missing)

    def test_lag_zero_requires_the_expected_source_and_no_error(self):
        class Stream:
            def __init__(self, *observations):
                self.obs = iter(observations)

            def api(self, op):
                return {"mirror": next(self.obs)}

        good = {"lag": 0, "name": "ORDERS"}
        self.assertEqual(trial.wait_for_mirror(Stream(dict(good, lag=2), good)), 0)
        for bad in (
            dict(good, lag=False),
            dict(good, name="X"),
            dict(good, error={"code": 503}),
            dict(good, lag=-1),
            {"name": "ORDERS"},
        ):
            with self.assertRaises(LabError):
                trial.wait_for_mirror(Stream(bad))

    def test_the_three_recordings_keep_deletion_order_and_identity_separate(self):
        for path in trial.RECORDINGS:
            data = read_recording(path)
            trial.validate(data)
            for key, value in [
                ("source", [1, 2, 3, 4, 5, 6]),
                ("existing", [1, 3, 5, 6]),
                ("new", [1, 2, 3, 5, 6]),
                ("reviewed", [1, 2, 3, 5]),
                ("before_approval", [True]),
                ("deletions", [4]),
                ("separate_servers", 1),
                ("audit_messages", 6),
                ("offline_at_a", False),
                ("refused", []),
                ("mirror_lag", {"existing": 0, "new": False}),
                ("mirror_lag", {"existing": 1, "new": 0}),
                ("version", "2.0"),
                ("image", "latest"),
                ("commit", "main"),
                ("token", "exposed"),
            ]:
                invalid = copy.deepcopy(data)
                invalid[key] = value
                with self.subTest(key=key), self.assertRaises(LabError):
                    trial.validate(invalid)
