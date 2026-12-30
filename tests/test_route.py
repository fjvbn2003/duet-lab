"""The illustrated handoff must agree with what the operator and the app saw."""
import copy
import json
import re
import unittest
from pathlib import Path

from handbook import route, sources

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EXAMPLE = ROOT / "examples/approved_route"


class OrderHandoff(unittest.TestCase):
    def test_rejects_an_invented_order_a_missing_trial_and_early_approval(self):
        example = json.loads((EXAMPLE / "observed.json").read_bytes())
        route.validate(example)
        for field, value in (
            ("orders_b", [1, 2]), ("orders_a", [1, 2, 3, 4]), ("moves_b", 1),
            ("closed", [35] * 4), ("closed", [35, 35, 35, 35, 34]),
            ("writers", ["B", "B"]), ("foreign_keys_ok", False),
            ("direct_rollbacks", ["B"]), ("direct_rejections", ["42501"]), ("version", "19.0"),
            ("states", ["OPEN"] * 8), ("orders_a", [True, 2, 3]),
        ):
            changed = copy.deepcopy(example)
            changed["runs"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                route.validate(changed)

    def test_fresh_report_may_have_other_image_ids_but_must_match_the_exercise(self):
        doc = json.loads((EXAMPLE / "observed.json").read_bytes())
        reports = [
            {**{k: doc[k] for k in ("lua", "driver", "haproxy", "sources", "pgduet")},
             "image_id": "sha256:" + letter * 64, "result": run}
            for letter, run in zip("ab", doc["runs"])
        ]
        route.compare(doc, reports)
        for field, value in (("image_id", "not a digest"), ("driver", "3.0"), ("extra", 2),
                             ("result", doc["runs"][1]), ("sources", {})):
            wrong = [{**reports[0], field: value}, reports[1]]
            with self.subTest(field=field), self.assertRaises(ValueError):
                route.compare(doc, wrong)
        with self.assertRaises(ValueError):
            route.compare(doc, reports[:1])
        with self.assertRaises(ValueError):
            route.compare(doc, reports[::-1])

    def test_invalid_environment_or_changed_rehearsal_rejects_the_page(self):
        doc = json.loads((EXAMPLE / "observed.json").read_bytes())
        for field, value in (("driver", "0.0"), ("images", doc["images"][:1]),
                             ("images", doc["images"][:1] * 2), ("images", ["n/a", "n/a"]),
                             ("sources", dict(doc["sources"], **{"approval.lua": "0" * 64}))):
            with self.subTest(field=field), self.assertRaises(ValueError):
                route.validate({**doc, field: value})

    def test_every_recipe_uses_the_same_images_and_the_same_trial(self):
        observed = json.loads((EXAMPLE / "observed.json").read_bytes())
        script = (EXAMPLE / "postgres.py").read_text()
        stored = re.findall(r'^    (?:16|19): "([0-9a-f]{64})",', script, re.MULTILINE)
        self.assertEqual(len(stored), 2)
        build = (EXAMPLE / "prepare.sh").read_text()
        self.assertIn(observed["pgduet"], build)
        self.assertIn(observed["pgduet"], script)
        flow = (ROOT / ".github/workflows/ci.yml").read_text()
        section = flow.split("  approved_route:\n", 1)[1].split("  bundle:\n", 1)[0]
        self.assertIn("github.event_name != 'pull_request'", section)
        self.assertIn("persist-credentials: false", section)
        self.assertIn("runs-on: ubuntu-24.04", section)
        self.assertIn("python3.12 -B tests/check_route.py", section)
        self.assertIn("-B -m handbook.route ", section)
        self.assertIn("needs: [offline, browser, partition, approved_route]", flow)
        for path in ("README.md", "README.ko.md"):
            doc = (EXAMPLE / path).read_text()
            self.assertEqual(re.findall(r"docker pull postgres@sha256:([a-f0-9]{64})", doc), stored)
            for major, digest in zip((16, 19), stored):
                self.assertIn(f'{major}: "{digest}"', script)
                self.assertIn("docker pull postgres@sha256:" + digest, section)
            self.assertIn(observed["pgduet"], doc)
            self.assertIn("observed.json", doc)
            self.assertIn("PASS · cleaned", doc)
            self.assertIn("42501", doc)
            for port in (8432, 8306, 8009, 8124, 8889):
                self.assertIn(str(port), doc)

    def test_static_previews_are_bounded_by_the_same_viewport(self):
        for lang in ("en", "ko"):
            filename = f"route-postgres.{lang}.png"
            thumb = (DOCS / filename).read_bytes()
            self.assertLess(len(thumb), 350000)
            self.assertEqual(thumb[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual([int.from_bytes(thumb[i:i + 4], "big") for i in [16, 20]], [1200, 630])
            doc = EXAMPLE / ("README.ko.md" if lang == "ko" else "README.md")
            self.assertIn("../../docs/" + filename, doc.read_text())
            self.assertIn(f"route.html?lang={lang}&step=4", doc.read_text())

    def test_route_and_all_eight_stages_can_be_read_without_a_connection(self):
        src = (DOCS / "route.html").read_text()
        self.assertEqual(route.render(), src)
        self.assertIn("route.html", (DOCS / "sitemap.xml").read_text())
        self.assertNotRegex(src, r'\b(?:src|srcset|style|onclick)=|@import|<iframe|<form')
        js, = re.findall(r"<script>(.*?)</script>", src, re.DOTALL)
        css, = re.findall(r"<style>(.*?)</style>", src, re.DOTALL)
        self.assertIn(sources.policy(js, css), src)
        self.assertNotRegex(js, r"fetch\s*\(|XMLHttpRequest|WebSocket|innerHTML|localStorage|eval\(")
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("@media print", css)
        for lang, suffix in (("ko", "-KO"), ("en", "")):
            self.assertIn(f'id="story-{lang}"', src)
            for name in (f"Operations{suffix}.md", f"Visual-drills{suffix}.md"):
                self.assertIn(f"route.html?lang={lang}", (ROOT / "wiki" / name).read_text())
            readme = "README.ko.md" if lang == "ko" else "README.md"
            self.assertIn(f"route.html?lang={lang}", (ROOT / readme).read_text())
            self.assertTrue((EXAMPLE / readme).is_file())
            for n in range(1, 9):
                self.assertIn(f'id="step-{lang}-{n}"', src)
        identifiers = re.findall(r'\sid="([^"]+)"', src)
        self.assertEqual(len(identifiers), len(set(identifiers)))


if __name__ == "__main__":
    unittest.main()
