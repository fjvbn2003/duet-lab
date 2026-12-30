"""Keep the follow-up about a late commit separate from the eight proxy steps."""
import copy
import json
import unittest

from handbook import drain, route


class OrderAfterRevoke(unittest.TestCase):
    def test_reports_agree_with_the_caption_and_one_another(self):
        data = json.loads((route.EXAMPLE / "observed.json").read_bytes())
        reports = json.loads((route.EXAMPLE / "drain.json").read_bytes())
        stages = drain.validate(data, reports)
        self.assertEqual(len(stages), 5)
        self.assertEqual([s["login_sessions"]["A"] for s in stages], [1, 1, 0, 1, 0])
        for index, key, value in [
            (0, "visible_orders", {"A": [1, 2], "B": [1]}),
            (1, "login_sessions", {"A": 0, "B": 0}),
            (2, "drain_healthy", 1),
            (3, "drain_reasons", []),
            (4, "order_3_insert_sqlstate", {"A": "42501", "B": "08006"}),
        ]:
            for number in range(2):
                changed = copy.deepcopy(reports)
                changed["runs"][number]["stages"][index][key] = value
                with self.subTest(key=key, number=number), self.assertRaises(ValueError):
                    drain.validate(data, changed)
        for key, value in [("script_sha256", "0" * 64), ("runs", reports["runs"][:1]),
                           ("runs", reports["runs"][::-1])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                drain.validate(data, dict(reports, **{key: value}))

    def test_the_english_and_korean_examples_link_both_ways(self):
        page = route.render()
        for lang, md in [("en", "README.md"), ("ko", "README.ko.md")]:
            self.assertIn(f'id="drain-{lang}"', page)
            self.assertIn(f"route.html?lang={lang}#drain-{lang}", (route.EXAMPLE / md).read_text())
            folder = "cases/ko" if lang == "ko" else "cases"
            case = route.ROOT / "docs" / folder / "pgduet.html"
            path = "../../" if lang == "ko" else "../"
            self.assertIn(f'href="{path}route.html?lang={lang}#drain-{lang}"', case.read_text())
        self.assertEqual(page.count('<details class="after-revoke">'), 2)

    def test_fresh_reports_can_differ_in_platform_id_but_never_in_order_ids(self):
        data = json.loads((route.EXAMPLE / "observed.json").read_bytes())
        stored = json.loads((route.EXAMPLE / "drain.json").read_bytes())
        reports = copy.deepcopy(stored["runs"])
        reports[0]["image"] = "sha256:" + "2" * 64
        drain.compare(data, stored, reports)
        for field, value in (("image", reports[1]["image"]), ("image", "unknown"),
                             ("foreign_keys", 1), ("extra", 0), ("stages", [])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                drain.compare(data, stored, [dict(reports[0], **{field: value}), reports[1]])
        with self.assertRaises(ValueError):
            drain.compare(data, stored, reports[:1])
        reports[0]["stages"][1]["visible_orders"]["B"] = [1]
        with self.assertRaises(ValueError):
            drain.compare(data, stored, reports)

    def test_main_repeats_the_experiment_before_packaging(self):
        contents = (route.ROOT / ".github/workflows/ci.yml").read_text()
        approved = contents.split("  approved_route:\n")[1].split("  bundle:\n")[0]
        self.assertIn("examples/approved_route/check_drain.py", approved)
        self.assertIn('-B -m handbook.drain "$EXERCISE/drain-16.json" "$EXERCISE/drain-19.json"', approved)
