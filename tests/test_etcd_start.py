"""The isolated etcd bootstrap has no run network. A name alone cannot prove ownership."""
import copy
import json
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import Mock, call, patch

from duet_lab.arena import Arena, LabError
from duet_lab.trials import Trial


class EtcdStart(unittest.TestCase):
    def setUp(self):
        self.arena = a = Arena(Path("/tmp/test-run"), "etcd")
        self.image = "gcr.io/etcd-development/etcd@sha256:" + "d" * 64
        self.trial = Trial(a, Path("etcdduet"), self.image)
        self.name = a.name("a-init")
        self.volume = a.name("a-data")
        self.mount = "/tmp/test-run/conf-a/mount"
        self.labels = json.dumps(dict([a.label.split("=", 1)]))
        self.info = {
            "Name": "/" + self.name, "Id": "a" * 64,
            "Path": "etcd", "Args": ["--config-file", "/etc/etcdduet/init.json"],
            "Config": {"Image": self.image},
            "HostConfig": {"NetworkMode": "none", "Privileged": False, "PortBindings": {}},
            "Mounts": [
                {"Type": "volume", "Destination": "/etcd-data", "Name": self.volume, "RW": True},
                {"Type": "bind", "Destination": "/etc/etcdduet", "Source": self.mount, "RW": False},
            ],
        }
        a.base = "10.2.12."
        a.docker = Mock(return_value=self.labels)

    def start_fails(self, message, node, wanted):
        secret = "do-not-print"
        self.arena.identify = Mock()
        success = CompletedProcess([], 0, "", "")
        progress = message.startswith("the learner")
        failed = CompletedProcess([], 1, message + secret if progress else "", "" if progress else message + secret)
        runs = [success] * (1 if node == "A" else 2) + [failed]
        with patch("duet_lab.trials.run", side_effect=runs) as run:
            with self.assertRaises(LabError) as caught:
                self.trial.start()
            self.assertEqual(run.call_count, len(runs))
        text = str(caught.exception)
        self.assertIn("etcdduet up on " + node, text)
        self.assertIn("exit 1", text)
        self.assertIn(wanted, text)
        self.assertNotIn(secret, text)
        del self.arena.identify

    def test_launch_and_join_failures_do_not_print_child_output(self):
        for message, node, wanted in [
            ("etcdduet: could not start the container: ", "A", "launch"),
            ("etcdduet: could not prepare the new cluster: ", "A", "bootstrap"),
            ("etcdduet: could not join the peer's cluster: ", "B", "join"),
            ("the learner was started but has not caught up after ", "B", "catch-up"),
            ("unclassified\netcdduet: could not start the container: ", "B", "exit 1)"),
        ]:
            with self.subTest(message=message):
                self.start_fails(message, node, wanted)

    def test_remove_the_isolated_initializer_by_id_when_its_start_reply_is_lost(self):
        self.start_fails("etcdduet: could not start the container: ", "A", "launch")
        a = self.arena
        a.docker.reset_mock()
        a.docker.side_effect = [self.name, json.dumps([self.info]), self.labels, "", self.labels, ""]
        a.cleanup()
        self.assertIn(call("rm", "-fv", self.info["Id"]), a.docker.call_args_list)
        self.assertIn(call("volume", "rm", self.volume), a.docker.call_args_list)

    def test_do_not_claim_an_initializer_from_a_different_run(self):
        a = self.arena
        self.assertFalse(a.owns(self.info))
        self.start_fails("etcdduet: could not start the container: ", "A", "launch")
        self.assertTrue(a.owns(self.info))
        for field, value in [
            (("Id",), "short"), (("Path",), "something-else"),
            (("Args",), ["--config-file", "/etc/etcdduet/etcd.json"]),
            (("HostConfig", "NetworkMode"), "bridge"), (("HostConfig", "Privileged"), True),
            (("HostConfig", "PortBindings"), {"2379/tcp": [{}]}),
            (("Config", "Image"), "other"), (("Mounts",), []), (("Mounts",), [None, None]),
            (("Mounts", 0, "Name"), "foreign"), (("Mounts", 0, "Type"), "bind"),
            (("Mounts", 1, "Source"), "/tmp/unrelated"), (("Mounts", 1, "RW"), True),
            (("Mounts", 1, "Destination"), "/elsewhere"), (("Mounts", 0, "RW"), False),
            (("HostConfig",), None), (("Config",), None), (("Id",), None),
        ]:
            with self.subTest(field=field):
                info = copy.deepcopy(self.info)
                parent = info
                for name in field[:-1]:
                    parent = parent[name]
                parent[field[-1]] = value
                self.assertFalse(a.owns(info))
        a.docker.side_effect = [self.name, json.dumps([self.info]), "{}", "{}"]
        with self.assertRaisesRegex(LabError, "Cleanup incomplete"):
            a.cleanup()
        self.assertFalse(any("rm" in args.args for args in a.docker.call_args_list))

    def test_unreadable_inspection_cannot_supply_a_container_id(self):
        for reply in ("not-json", "[]", "[null]", "[{}, {}]", '{"Id": "anything"}',
                      json.dumps([dict(self.info, Name="/some-other-container")])):
            self.arena.docker.return_value = reply
            with self.subTest(reply=reply), self.assertRaises(LabError):
                self.arena.identify(self.name)
            self.assertFalse(self.arena.ids)

    def test_keep_both_reasons_when_a_launch_and_cleanup_fail(self):
        a = self.arena
        a.prepare = Mock()
        a.cleanup = Mock(side_effect=LabError("Cleanup incomplete"))
        with self.assertRaisesRegex(LabError, "etcdduet up on A.*Cleanup incomplete"):
            with a:
                raise LabError("etcdduet up on A failed")
