"""Keep download instructions tied to an existing, separately verified release."""

import hashlib
import re
import shlex
import tempfile
import unittest
from pathlib import Path

from handbook import download, sources

ROOT = Path(__file__).resolve().parents[1]
SITE = sources.SITE
CURRENT = {
    "tag": "v0.1.0-rc.2",
    "commit": "a9ebd019edb9437c608f5c020348ce8ecbb5b483",
    "bytes": 10850020,
    "sha256": "f5b8e68e8b069fb6ad26aea69864a7309596a5ae66c68e449dbf6436ba6be5a1",
}


class DownloadPage(unittest.TestCase):
    def test_archive_is_pinned_independently_of_main(self):
        records = download.records()
        self.assertEqual(records["current"], CURRENT)
        self.assertEqual(records["previous"]["tag"], "v0.1.0-rc.1")
        html = (ROOT / "docs/download.html").read_text(encoding="utf-8")
        self.assertEqual(html, download.render())
        self.assertIn('rel="canonical" href="' + SITE + 'download.html"', html)
        self.assertIn(
            'href="https://github.com/fjvbn2003/duet-lab/releases/download/'
            + CURRENT["tag"]
            + '/Duet-offline.zip"',
            html,
        )
        self.assertIn(CURRENT["sha256"], html)
        self.assertIn(CURRENT["commit"], html)
        self.assertNotIn("@@", html)

    def test_s3_checkpoint_advice_precedes_the_release_links(self):
        html = download.render()
        warning = html.split('id="s3-notice"', 1)
        self.assertEqual(len(warning), 2)
        self.assertNotIn('id="get"', warning[0])
        note, _ = warning[1].split('id="get"', 1)
        base = "https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints"
        for ext, lang in (("", ""), (".ko", "-KO")):
            target = base + lang
            self.assertIn('href="' + target + '"', note)
            for path in (
                f"README{ext}.md",
                f"docs/deployment{ext}.md",
                f"docs/release{ext}.md",
                f"wiki/First-restore{lang}.md",
            ):
                text = (ROOT / path).read_text(encoding="utf-8")
                stop = "download.html?lang=" if path.startswith("README") else "```sh"
                first = text.split(stop, 1)[0]
                self.assertIn(target, first, path)
                self.assertIn("RC1", first)
                self.assertIn("RC2", first)
                if path.startswith("docs/release"):
                    self.assertIn("`x-amz-missing-meta`", first)
                    self.assertIn("`verified=true`", first)
                    self.assertIn("`verified=false`", first)
                    self.assertIn("`standby_sha256`", first)

    def test_release_and_source_checkout_have_different_routing_examples(self):
        page = download.render()
        self.assertIn("RC2에는 HAProxy 설정이 없습니다", page)
        self.assertIn("RC2 has no HAProxy configuration", page)
        self.assertIn('href="route.html" data-local', page)
        for language in ("", ".ko"):
            for name in ("release", "deployment"):
                guide = ROOT / "docs" / (name + language + ".md")
                text = guide.read_text(encoding="utf-8")
                self.assertIn("test/routing-automatic.cfg", text)
                self.assertIn("examples/routing/haproxy.cfg", text)
                self.assertIn("approval.lua", text)

    def test_verify_without_a_github_login(self):
        page = download.render()
        file = "duet-build.sigstore.json"
        url = (
            "https://github.com/fjvbn2003/duet-lab/releases/download/"
            + CURRENT["tag"]
            + "/"
            + file
        )
        self.assertIn('href="' + url + '"', page)
        (command,) = re.findall(
            r"<pre><code>(gh attestation verify .+?)</code></pre>", page, re.DOTALL
        )
        recipe = command.replace("&amp;", "&")
        self.assertEqual(
            shlex.split(recipe.replace("\\\n", "")),
            [
                "gh",
                "attestation",
                "verify",
                "Duet-offline.zip",
                "--bundle",
                file,
                "--repo",
                "fjvbn2003/duet-lab",
                "--signer-workflow",
                "fjvbn2003/duet-lab/.github/workflows/ci.yml",
                "--source-ref",
                "refs/heads/main",
                "--source-digest",
                CURRENT["commit"],
                "--deny-self-hosted-runners",
                "&&",
                "echo",
                "Verified Duet-offline.zip",
            ],
        )
        for suffix in ("", ".ko"):
            guide = (ROOT / "docs" / ("release" + suffix + ".md")).read_text(
                encoding="utf-8"
            )
            self.assertIn("(" + url + ")", guide)
            self.assertIn("```sh\n" + recipe + "\n```", guide)
            self.assertIn("https://cli.github.com/manual/gh_attestation_verify", guide)
            self.assertIn("gh release download", guide)

    def test_reject_ambiguous_or_unbounded_records(self):
        good = download.records()
        for field, value in (
            ("tag", "latest"),
            ("tag", "v0.1.0-rc.2/other"),
            ("commit", "abc"),
            ("bytes", True),
            ("bytes", -1),
            ("bytes", 10**10),
            ("bytes", 1.5),
            ("sha256", "f" * 63),
            ("sha256", "0" * 64 + "\n"),
            ("url", "https://example.org"),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                download.validate({**good, "current": {**CURRENT, field: value}})
        with self.assertRaises(ValueError):
            download.validate({"current": CURRENT, "previous": CURRENT})
        with self.assertRaises(ValueError):
            download.validate({"current": CURRENT})
        with self.assertRaises(ValueError):
            download.validate(
                {**good, "current": {**CURRENT, "sha256": good["previous"]["sha256"]}}
            )

    def test_local_comparison_binds_size_and_full_hash(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            path = folder / "Duet-offline.zip"
            original = b"ZIP example"
            metadata = {
                **CURRENT,
                "bytes": len(original),
                "sha256": hashlib.sha256(original).hexdigest(),
            }
            path.write_bytes(original)
            download.compare(path, metadata)
            for bad in (b"", original + b"\n", original[:-1] + b"a"):
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    download.compare(path, metadata)
            with self.assertRaises(ValueError):
                download.compare(folder, metadata)
            path.write_bytes(original)
            link = folder / "linked"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                download.compare(link, metadata)

    def test_network_and_persistence_are_absent(self):
        html = download.render()
        (script,) = re.findall("<script>(.*?)</script>", html, re.DOTALL)
        (style,) = re.findall("<style>(.*?)</style>", html, re.DOTALL)
        self.assertIn(sources.policy(script, style), html)
        self.assertNotRegex(
            html, r"<(?:form|iframe|img|base)\b|<(?:script|link)[^>]+src="
        )
        self.assertNotRegex(
            script,
            r"fetch\(|sendBeacon|XMLHttpRequest|WebSocket|sessionStorage|localStorage|indexedDB|"
            r"document\.cookie|\.innerHTML|\.name\b|\.webkitRelativePath",
        )
        self.assertIn("SHA-256", script)

    def test_first_restore_paths_choose_the_same_release(self):
        for prefix, locale in (("", "en"), (".ko", "ko")):
            readme = (ROOT / ("README" + prefix + ".md")).read_text(encoding="utf-8")
            wiki = (
                ROOT / "wiki" / ("First-restore" + ("-KO" if prefix else "") + ".md")
            ).read_text(encoding="utf-8")
            verify = (ROOT / "docs" / ("release" + prefix + ".md")).read_text(
                encoding="utf-8"
            )
            for text in (readme, wiki):
                self.assertIn(SITE + "download.html?lang=" + locale, text)
                self.assertIn("/releases/tag/" + CURRENT["tag"], text)
            self.assertIn("tag=" + CURRENT["tag"], verify)
            self.assertIn(CURRENT["commit"], verify)
            self.assertIn(CURRENT["sha256"], verify)

    def test_checkout_example_matches_the_verified_restore(self):
        # tests/verify_bundle.py runs both languages and checks the full Wiki transcript.
        for suffix, chapter, switch in (("", "", ""), (".ko", "-KO", " --lang ko")):
            with self.subTest(edition=chapter or "en"):
                readme = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
                wiki = (ROOT / "wiki" / f"First-restore{chapter}.md").read_text(encoding="utf-8")
                steps = re.findall(r"^> `([234]\. [^`]+)`$", wiki, re.MULTILINE)
                self.assertEqual(len(steps), 3)
                commands = (
                    "git clone https://github.com/fjvbn2003/duet-lab.git\n"
                    "cd duet-lab\n"
                    "python3 -B duet-lab demo --fetch" + switch
                )
                self.assertIn("```sh\n" + commands + "\n```", readme)
                self.assertIn("```text\n" + "\n".join(steps) + "\n```", readme)

    def test_same_folder_and_first_commands_across_the_kit_guides(self):
        html = download.render()
        for suffix, locale in (("", "en"), (".ko", "ko")):
            switch = " --lang ko" if suffix else ""
            recipe = (
                "python3 -B duet-lab/duet-lab doctor --evidence ." + switch + " &&\n"
                "python3 -B duet-lab/duet-lab demo" + switch
            )
            self.assertIn(recipe.replace("&&", "&amp;&amp;"), html)
            for file in (
                "README" + suffix + ".md",
                "wiki/First-restore" + ("-KO" if suffix else "") + ".md",
                "docs/deployment" + suffix + ".md",
            ):
                text = (ROOT / file).read_text(encoding="utf-8")
                self.assertIn("```sh\n" + recipe + "\n```", text, (file, locale))

    def test_a_copied_install_or_rollback_plan_never_applies_it(self):
        commands = []
        for suffix in ("", ".ko"):
            doc = (ROOT / "docs" / ("deployment" + suffix + ".md")).read_text(encoding="utf-8")
            blocks = re.findall(r"```sh\n(.+?)\n```", doc, re.DOTALL)
            plans = []
            for block in blocks:
                switches = [line.strip() for line in block.splitlines() if "deploy switch " in line]
                if not switches:
                    continue
                self.assertEqual(len(switches), 1, "Keep preview and approval in different copy blocks")
                if "--apply" in switches[0]:
                    self.assertIn(switches[0].removesuffix(" --apply"), plans)
                else:
                    plans.append(switches[0])
            self.assertEqual(len(plans), 3)  # new install, update, rollback
            commands.append([block for block in blocks if "deploy switch " in block])
        self.assertEqual(*commands)

    def test_reproduction_guide_covers_the_same_commands_in_both_languages(self):
        docs = ROOT / "docs"
        english = (docs / "validation.md").read_text(encoding="utf-8")
        korean = (docs / "validation.ko.md").read_text(encoding="utf-8")
        self.assertIn("[한국어](validation.ko.md)", english)
        self.assertIn("[English](validation.md)", korean)
        self.assertIn(
            "docs/validation.ko.md", (ROOT / "README.ko.md").read_text(encoding="utf-8")
        )
        expected = re.findall(r"```sh\n(.+?)\n```", english, re.DOTALL)
        self.assertGreaterEqual(len(expected), 3)
        self.assertEqual(expected, re.findall(r"```sh\n(.+?)\n```", korean, re.DOTALL))
        self.assertEqual(
            sorted(re.findall(r"`((?:python3 |[.]/duet-lab )[^`]+)`", english)),
            sorted(re.findall(r"`((?:python3 |[.]/duet-lab )[^`]+)`", korean)),
        )
