"""The cartoon must retain the two real outcomes, including the ambiguous first read."""
import copy
import json
import unittest

from handbook import route


class PreparedNotes(unittest.TestCase):
    def setUp(self):
        from handbook import prepared

        self.module = prepared
        self.proxy = json.loads((route.EXAMPLE / "observed.json").read_bytes())
        self.stored = json.loads((route.EXAMPLE / "prepared.json").read_bytes())

    def test_the_two_versions_can_share_a_layout_only_if_their_observations_agree(self):
        before = self.module.validate(self.proxy, self.stored)
        self.assertEqual(before, self.stored["runs"][0]["decisions"])
        changes = {
            "sessions": {"A": 1, "B": 0}, "prepared": {"A": 0, "B": 1},
            "drain_reasons": ["b_prepared_transactions"], "orders": {"A": [1], "B": [1, 2]},
            "order_3_sqlstate": {"A": "42501", "B": ""}, "writer_none_healthy": 1,
        }
        for branch in ("commit", "rollback"):
            for when in ("before", "after"):
                for field, value in changes.items():
                    broken = copy.deepcopy(self.stored)
                    broken["runs"][1]["decisions"][branch][when][field] = value
                    with self.subTest(branch=branch, when=when, field=field), self.assertRaises(ValueError):
                        self.module.validate(self.proxy, broken)
        for field in ("sources", "runs"):
            with self.assertRaises(ValueError):
                self.module.validate(self.proxy, dict(self.stored, **{field: None}))

    def test_compare_two_replays_even_when_the_local_platform_differs(self):
        reports = copy.deepcopy(self.stored["runs"])
        reports[0]["image"] = "sha256:" + "c" * 64
        self.module.compare(self.proxy, self.stored, reports)
        for alternative in ([], reports[:1], list(reversed(reports)), reports + reports[:1],
                            [dict(reports[0], image=reports[1]["image"]), reports[1]],
                            [dict(reports[0], image="unknown"), reports[1]], [None, None]):
            with self.assertRaises(ValueError):
                self.module.compare(self.proxy, self.stored, alternative)
        reports[1]["decisions"]["rollback"]["after"]["orders"] = {"A": [1, 2], "B": [1, 2]}
        with self.assertRaises(ValueError):
            self.module.compare(self.proxy, self.stored, reports)

    def test_link_the_replay_and_the_example_in_both_languages(self):
        page = route.render()
        for lang, name in (("ko", "README.ko.md"), ("en", "README.md")):
            self.assertIn(f'id="prepared-{lang}"', page)
            self.assertIn(f"route.html?lang={lang}#prepared-{lang}",
                          (route.EXAMPLE / name).read_text())
            self.assertIn("examples/approved_route/prepared.json", page)
        approved = (route.ROOT / ".github/workflows/ci.yml").read_text().split("  approved_route:\n")[1]
        self.assertIn("examples/approved_route/check_prepared.py", approved)
        self.assertIn('-B -m handbook.prepared "$EXERCISE/prepared-16.json" "$EXERCISE/prepared-19.json"',
                      approved)

    def test_the_zip_recipe_uses_only_the_bundled_project_and_the_reviewed_image(self):
        import re

        blocks = []
        for doc in ("README.md", "README.ko.md"):
            commands = re.findall(r"```sh\n(.*?)\n```", (route.EXAMPLE / doc).read_text(), re.S)
            recipe, = (cmd for cmd in commands if "--pgduet ../pgduet" in cmd)
            blocks.append(recipe)
        self.assertEqual(blocks[0], blocks[1])
        cmd = blocks[0]
        self.assertIn('image=postgres@' + self.proxy["images"][0] + '\n', cmd)
        self.assertIn("--only-binary=:all: --require-hashes --no-deps", cmd)
        self.assertIn("check_prepared.py --pgduet ../pgduet", cmd)
        self.assertIn('--major 16 --report "$work/prepared-16.json"', cmd)
        self.assertNotIn("prepare.sh", cmd)
