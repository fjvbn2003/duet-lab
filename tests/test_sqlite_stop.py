"""Keep the interruption drill reproducible and each version tied to its results."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from examples.sqlite_stop import CLIENTS, CLEANUP, KNOWN
from handbook import sources

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "examples/sqlite_stop.py"


class StopExample(unittest.TestCase):
    def test_unknown_client_is_never_run(self):
        with tempfile.TemporaryDirectory() as work:
            file = Path(work) / "sqliteduet"
            file.write_text("raise SystemExit(97)\n", encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-I", "-B", PROBE, file], capture_output=True, timeout=10
            )
            self.assertNotEqual(run.returncode, 0)
            self.assertIn(b"unrecognized sqliteduet", run.stderr)
            self.assertEqual(run.stdout, b"")

    def test_same_result_after_either_signal(self):
        data = json.loads((ROOT / "examples/sqlite-stop.json").read_bytes())
        self.assertEqual(data["script_sha256"], hashlib.sha256(PROBE.read_bytes()).hexdigest())
        self.assertEqual(data["schema"], 2)
        self.assertEqual(len(data["clients"]), 3)
        self.assertEqual({c["sha256"]: c["commit"] for c in data["clients"]}, KNOWN)
        self.assertEqual(len(data["systems"]), 5)
        self.assertEqual(data["runs"], 180)
        self.assertEqual(data["commands"], ["snapshot", "receive"])
        self.assertEqual(data["signals"], ["SIGTERM", "SIGHUP"])
        stages = data["stops"]
        self.assertEqual(
            data["runs"],
            len(data["systems"]) * len(KNOWN) * len(stages) * len(data["commands"]) * len(data["signals"]),
        )
        self.assertEqual([x["orders"] for x in stages], [None, [42, 43], [42, 43]])
        self.assertEqual([x["receipt"] for x in stages], [False, False, True])
        self.assertEqual([x["check"] for x in stages], ["receipt_invalid", "receipt_invalid", "healthy"])
        self.assertEqual([x["restored"] for x in stages], [None, None, [42, 43]])
        for stage in stages:
            self.assertEqual(stage["work_image"], [42, 43])
            self.assertEqual(stage["same_file"], stage["orders"] is not None)
            self.assertEqual(stage["verify"], stage["restore"])
            self.assertEqual(stage["restore"], int(not stage["receipt"]))

    def test_cleanup_leaves_the_published_files_and_restore_rules_alone(self):
        data = json.loads((ROOT / "examples/sqlite-stop.json").read_bytes())
        groups = {name: {c["sha256"]: c["commit"] for c in data["clients"] if c["result"] == name}
                  for name in ("stops", "cleaned")}
        self.assertEqual(groups, {"stops": CLIENTS, "cleaned": CLEANUP})
        self.assertEqual(len(CLIENTS), 2)
        self.assertEqual(len(CLEANUP), 1)
        recorded = json.loads((ROOT / "clients.lock.json").read_bytes())["sqliteduet"]
        self.assertEqual(CLIENTS[recorded["files"]["bin/sqliteduet"]], recorded["commit"])
        self.assertEqual(
            [dict(stage, work_image=None, same_file=False) for stage in data["stops"]],
            data["cleaned"],
        )
        for lang, suffix in (("ko", "-KO"), ("en", "")):
            source = (ROOT / f"wiki/SQLite-transfer{suffix}.md").read_text(encoding="utf-8")
            self.assertIn("775bdcea", source)
            self.assertIn(f"backup.html?lang={lang}", source)
            self.assertIn("SIGKILL", source)

    def test_wiki_picture_and_offline_controls_match_the_three_stops(self):
        pages = sources.read(ROOT / "wiki")
        guide = (ROOT / "docs/guide.html").read_text(encoding="utf-8")
        for lang, suffix in (("ko", "-KO"), ("en", "")):
            name = "SQLite-transfer" + suffix
            file = f"interrupted.{lang}.svg"
            url = sources.SITE + file
            target = sources.SITE + "guide.html?lang=" + lang + "#SQLite-stop" + suffix
            self.assertEqual(pages[name].count(f"]({url})]({target})"), 1)
            self.assertNotIn(url, guide)
            article = guide.split(f'id="{name}"', 1)[1].split("</article>", 1)[0]
            sheets = article.split('<h2 class="sheet"')
            self.assertEqual(len(sheets), 4)
            self.assertTrue(sheets[1].startswith(">2. "))
            self.assertTrue(sheets[2].startswith(">3. "))
            self.assertIn(f'id="SQLite-stop{suffix}"', sheets[3])
            self.assertIn(f'href="#SQLite-stop{suffix}"', sheets[0])
            self.assertIn('class="interruption"', sheets[3])
            self.assertEqual(article.count("data-stop="), 3)
            self.assertEqual(article.count('type="radio"'), 3)
            self.assertIn("receipt_invalid", article)
            self.assertIn(".sqliteduet-*", article)
            self.assertIn("python3 -I -B examples/sqlite_stop.py ../Duet/sqliteduet/bin/sqliteduet", article)
            self.assertIn("RC2", article)
            readme = ROOT / ("README.ko.md" if lang == "ko" else "README.md")
            self.assertIn(f"]({target})", readme.read_text(encoding="utf-8"))
            self.assertIn("B.db.duet.json", article)
            image = ElementTree.parse(ROOT / "docs" / file).getroot()
            self.assertEqual([node.get("data-exit") for node in image.iter() if "data-exit" in node.attrib], ["1", "1", "0"])
            for el in image.iter():
                self.assertNotIn(el.tag.split("}")[-1], ("script", "image", "foreignObject"))
            for other in (url + "?extra", url.replace("interrupted", "rollout"), "https://example.org/picture"):
                with self.assertRaises(ValueError):
                    sources.validate(dict(pages, **{name: pages[name].replace(url, other)}))

    def test_reviewed_clips_and_captions(self):
        info = json.loads((ROOT / "handbook/interrupted.json").read_bytes())
        evidence = (ROOT / "examples/sqlite-stop.json").read_bytes()
        self.assertEqual(info["source"], hashlib.sha256(evidence).hexdigest())
        pages = sources.read(ROOT / "wiki")
        stamps = ["00:00", "00:06", "00:12", "00:19", "00:27", "00:36"]
        for lang, suffix in (("ko", "-KO"), ("en", "")):
            stub = f"clips/backup.{lang}"
            page = pages["SQLite-transfer" + suffix]
            for ext in ("mp4", "vtt", "md"):
                filename = stub + "." + ext
                data = (ROOT / "docs" / filename).read_bytes()
                self.assertEqual(info[lang][ext], hashlib.sha256(data).hexdigest())
            self.assertIn(sources.SITE + stub + ".mp4", page)
            self.assertIn(sources.SITE + stub + ".vtt", page)
            self.assertIn("blob/main/docs/" + stub + ".md", page)
            transcript = (ROOT / "docs" / (stub + ".md")).read_text(encoding="utf-8")
            cues = (ROOT / "docs" / (stub + ".vtt")).read_text(encoding="utf-8").strip().split("\n\n")
            self.assertEqual(cues[0], "WEBVTT")
            self.assertEqual(len(cues), len(stamps))
            for cue, start, end in zip(cues[1:], stamps, stamps[1:]):
                timing, line = cue.split("\n", 1)
                self.assertEqual(timing, f"00:{start}.000 --> 00:{end}.000")
                self.assertIn(f"## {start}", transcript)
                self.assertIn(line, transcript)
