"""One marker reached both copies, but the next three orders failed."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from handbook import sources


class SpaceTrial(unittest.TestCase):
    def test_the_replay_is_only_on_etcd_and_works_in_both_languages(self):
        root = Path(__file__).resolve().parents[1]
        for lang, prefix, suffix in (("en", "", ""), ("ko", "ko/", "-KO")):
            with self.subTest(lang=lang):
                page = root / "docs/cases" / prefix / "etcdduet.html"
                html = page.read_text(encoding="utf-8")
                self.assertIn('href="#etcd-space"', html)
                block = html.split('id="etcd-space"', 1)[1].split("</section>", 1)[0]
                self.assertEqual(block.count('name="space-step"'), 3)
                self.assertEqual(block.count('id="space-scene-'), 3)
                self.assertEqual(block.count('id="space-chart-'), 3)
                for word in ("15,120", "16,384", "17,296", "15,488", "912 KiB",
                             "NOSPACE", "endpoint_error", "RC2", "3.7.4"):
                    self.assertIn(word, block)
                self.assertNotIn("alarm disarm", block)
                self.assertNotIn('id="etcd-space"', (page.parent / "pgduet.html").read_text(encoding="utf-8"))
                slug = "cases/" + prefix + "etcdduet.html#etcd-space"
                self.assertIn(sources.SITE + slug, (root / "wiki" / ("Operations" + suffix + ".md")).read_text(encoding="utf-8"))
                # A single saved guide keeps its public URLs. Test the ZIP rewrite in a browser.
                guide = (root / "docs/guide.html").read_text(encoding="utf-8")
                self.assertIn('href="' + sources.SITE + slug + '"', guide)
                self.assertIn("docs/cases/" + prefix + "index.html", guide)
                instructions = (root / "docs" / ("deployment" + (".ko" if suffix else "") + ".md"))
                self.assertIn("(" + slug + ")", instructions.read_text(encoding="utf-8"))

    def test_replay_uses_the_rc2_client(self):
        from handbook import etcd_space

        root = Path(__file__).resolve().parents[1]
        trial = etcd_space.checked(json.loads(etcd_space.SOURCE.read_bytes()))
        lock = json.loads((root / "examples/rc2/clients.lock.json").read_bytes())
        self.assertEqual(trial["client_sha256"], lock["etcdduet"]["files"]["bin/etcdduet"])
        for suffix in ("", ".ko"):
            notes = (root / "docs" / ("validation" + suffix + ".md")).read_text(encoding="utf-8")
            self.assertIn('<a id="etcd-space"></a>', notes)
            for when in ("before", "after"):
                point = trial[when]
                line = " | ".join(etcd_space.kib(point[k]) + " KiB" for k in ("in_use", "a_file", "b_file"))
                self.assertIn(f'| {point["revision"]} | {line} |', notes)

    def test_rc2_on_two_vms_preserves_the_three_refusals(self):
        root = Path(__file__).resolve().parents[1]
        vm = json.loads((root / "examples/etcd-quota-vms.json").read_bytes())
        rc2 = json.loads((root / "examples/rc2/clients.lock.json").read_bytes())
        self.assertEqual(vm["client_sha256"], rc2["etcdduet"]["files"]["bin/etcdduet"])
        self.assertEqual(vm["bundle_sha256"], (root / "examples/rc2/duet-tools.sha256").read_text().split()[0])
        self.assertEqual((vm["members"], vm["voters"], vm["engine"]), (2, 1, "3.7.4"))
        self.assertEqual(vm["tls"], {"client": "TLSv1.3", "peer": "TLSv1.3"})
        self.assertEqual(vm["quota"], 16 * 1024**2)
        self.assertEqual(vm["check_exits"], {"a": 0, "b": 0})
        self.assertEqual(vm["status_on_a"], {"exit": 0, "healthy": True, "marker_arrived": True})
        self.assertEqual(vm["check_after"], {"exit": 1, "reasons": ["endpoint_error"]})
        self.assertEqual(vm["refused"], [43, 44, 45])
        for name, revision, alarm in (("before", 131, False), ("after", 132, True)):
            pair = vm[name]
            self.assertEqual(pair["revision"], revision)
            self.assertIs(pair["nospace"], alarm)
            self.assertEqual(pair["orders"], {"a": [42], "b": [42]})
            self.assertLessEqual(pair["in_use"], pair["a_file"])
            self.assertLess(pair["a_file"], vm["quota"])
            self.assertEqual(pair["b_file"] - vm["quota"], 228 * 1024)

    def test_vm_readings_are_separate_from_the_local_replay(self):
        from handbook import etcd_space

        root = Path(__file__).resolve().parents[1]
        vm = json.loads((root / "examples/etcd-quota-vms.json").read_bytes())
        for suffix in ("", ".ko"):
            notes = (root / "docs" / ("validation" + suffix + ".md")).read_text(encoding="utf-8")
            local, separate = notes.split('<a id="etcd-space-vms"></a>')
            self.assertIn("912 KiB", local)
            self.assertIn("228 KiB", separate)
            self.assertIn("(../examples/etcd-quota-vms.json)", separate)
            for when in ("before", "after"):
                point = vm[when]
                line = " | ".join(etcd_space.kib(point[k]) + " KiB" for k in ("in_use", "a_file", "b_file"))
                self.assertIn(f'| {point["revision"]} | {line} |', separate)
                self.assertNotIn(f'| {point["revision"]} | {line} |', local)

    def test_a_green_status_does_not_permit_an_invented_receipt(self):
        from handbook import etcd_space

        raw = json.loads(etcd_space.SOURCE.read_bytes())
        data = etcd_space.checked(raw)
        self.assertEqual(data["before"]["b_file"] - data["quota"], 912 * 1024)
        self.assertEqual(data["after"]["revision"], data["before"]["revision"] + 1)
        self.assertEqual(data["check_after"]["reasons"], ["endpoint_error"])
        for path, changed in (
            (("orders", 0, "values", 1), "receipt-43"), (("orders", 1, "order"), 43),
            (("orders", 2, "response"), "accepted"), (("members",), 3),
            (("order_42_on_both",), 1), (("order_42_still_on_both",), False),
            (("status", "exit"), False), (("status", "canary"), False), (("status", "writes"), 0),
            (("after", "revision"), 129), (("before", "in_use"), raw["quota"]),
            (("before", "b_file"), raw["quota"] - 1), (("alarm_after",), ["a"]),
            (("alarm_cleared",), ["b"]), (("check_after", "exit"), 0),
            (("client_sha256",), "f" * 64), (("engine",), "3.7.5"),
        ):
            with self.subTest(path=path):
                other = deepcopy(raw)
                dst = other
                for k in path[:-1]:
                    dst = dst[k]
                dst[path[-1]] = changed
                with self.assertRaises(ValueError):
                    etcd_space.checked(other)
