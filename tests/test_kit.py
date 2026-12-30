import hashlib
import io
import stat
import unittest
import zipfile
from unittest.mock import patch

from duet_lab import kit as make
from duet_lab.portable import ICON_LINK


class Kit(unittest.TestCase):
    def test_only_the_exact_embedded_icon_is_exempt_from_local_link_checks(self):
        for link in (
            "",
            ICON_LINK * 2,
            '<link rel="icon" href="https://example.org/favicon.ico">',
            '<link rel="icon" href="data:image/svg+xml,other">',
            ICON_LINK + '<a href="data:text/plain,surprise">note</a>',
            ICON_LINK + '<a href="//example.org/">site</a>',
        ):
            stub = patch.object(make, "render", return_value=link)
            with self.subTest(link=link), stub, self.assertRaises(ValueError):
                make.add_pages({}, "b" * 40)

    def test_directory_escape_unix_windows_and_dotfiles(self):
        for path in [
            "",
            ".",
            "../not-ours",
            "x/../item",
            "a//b",
            "a/./b",
            "b\\archive",
            "/outside",
            "C:/outside",
            ".git/HEAD",
            ".work/key",
            "x/.work/key",
            "line\na",
            "trailing./a",
            "NUL.txt",
            "a/foo ",
        ]:
            with self.subTest(name=path), self.assertRaises(ValueError):
                make.checked(path)
        for path in ["lab/.github/workflows/ci.yml", "pgduet/bin/pgduet", "duet-lab/.gitignore"]:
            self.assertEqual(make.checked(path), path)

    def test_pack_reproducibly_including_permissions_and_content_hashes(self):
        p = {"lab/usage.txt": (0o644, "안내문\n".encode()), "lab/cli": (0o755, b"#!/bin/sh\n")}
        a = make.encode(p)
        b = make.encode(dict(reversed(list(p.items()))))
        self.assertEqual(a, b)
        with zipfile.ZipFile(io.BytesIO(a)) as z:
            self.assertIsNone(z.testzip())
            self.assertTrue(
                all(
                    i.compress_type == zipfile.ZIP_STORED and i.date_time == (1980, 1, 1, 0, 0, 0)
                    for i in z.infolist()
                )
            )
            self.assertEqual(
                sorted(z.namelist()), ["Duet/SHA256SUMS", "Duet/lab/cli", "Duet/lab/usage.txt"]
            )
            txt = z.read("Duet/SHA256SUMS").decode()
            for filename, (mode, body) in p.items():
                self.assertIn(hashlib.sha256(body).hexdigest() + "  " + filename + "\n", txt)
                self.assertEqual(z.read("Duet/" + filename), body)
                attr = z.getinfo("Duet/" + filename).external_attr >> 16
                self.assertTrue(stat.S_ISREG(attr))
                self.assertEqual(attr & 0o7777, mode)

    def test_hostile_or_ambiguous_name_is_refused(self):
        for p in [
            {"a": (0o777, b"")},
            {"checksum": (0o644, b""), "CHECKsum": (0o644, b"")},
            {"SHA256SUMS": (0o644, b"")},
            {"../path": (0o644, b"")},
            {"Dir": (0o644, b""), "dir/foo": (0o644, b"")},
        ]:
            with self.assertRaises(ValueError):
                make.encode(p)

    def test_shortcuts_and_git_links_never_supply_executable_data(self):
        for row in (
            b"120000 blob " + b"a" * 40 + b"      6\tlink\0",
            b"160000 commit " + b"b" * 40 + b"      -\tmodule\0",
            b"100755 blob " + b"c" * 40 + b" 9000000\tfile\0",
            b"100644 blob " + b"d" * 40 + b"      2\t../path\0",
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                make.tree(row, "pgduet")

    def test_case_folded_aliases_including_directories_are_ambiguous(self):
        for names in (("a/foo", "A/bar"), ("café/a", "cafe\u0301/b"), ("abc/x", "Abc")):
            with self.subTest(names=names), self.assertRaises(ValueError):
                make.encode({key: (0o644, b"xx") for key in names})

    def test_index_for_each_language_only_uses_present_local_files(self):
        docs = {"index", "tools", "compare", "manual", "recovery", "orders", "guide", "pilot", "flow", "route"}
        paths = [
            "duet_lab/comparison.html",
            "examples/approved-copies.json",
            "duet_lab/alternatives.json",
            "duet_lab/kit.html",
            "duet_lab/kit.json",
            "docs/deployment.md",
            "docs/deployment.ko.md",
            *["docs/" + page + ".html" for page in docs],
        ]
        files = {"duet-lab/" + path: (0o644, (make.ROOT / path).read_bytes()) for path in paths}
        for path in ("SOURCES.txt", "duet-lab/README.md", "duet-lab/README.ko.md"):
            files[path] = (0o644, b"sample")
        make.add_pages(files, "b" * 40)
        for field, suffix in (("START.html", ".ko"), ("START.en.html", "")):
            page = files[field][1].decode()
            self.assertIn("duet-lab/docs/deployment" + suffix + ".md", page)
            lang = "ko" if suffix else "en"
            self.assertIn('href="duet-lab/docs/flow.html?lang=' + lang + '"', page)
            self.assertIn('href="duet-lab/docs/route.html?lang=' + lang + '"', page)
            self.assertIn('href="duet-lab/docs/guide.html?lang=' + lang + '"', page)
            rollout = "#Client-rollout-KO" if suffix else "#Client-rollout"
            self.assertIn(f'href="duet-lab/docs/guide.html?lang={lang}{rollout}"', page)
            self.assertIn('href="duet-lab/docs/pilot.html?lang=' + lang + '"', page)
            self.assertNotIn("<script", page)
            self.assertNotIn("unsafe-inline", page)
            self.assertNotRegex(page, r"(?i)\s(?:style|on\w+)\s*=")
            self.assertEqual(page.count('class="arrow"'), 12)
            self.assertIn("script-src 'none'", page)
            self.assertIn("style-src 'sha256-", page)
            self.assertIn('rel="icon" href="data:image/svg+xml,', page)
            self.assertIn("python3 -B duet-lab/duet-lab demo", page)
        incomplete = dict(files)
        del incomplete["duet-lab/docs/guide.html"]
        with self.assertRaises(ValueError):
            make.add_pages(incomplete, "b" * 40)
        incomplete = dict(files)
        del incomplete["duet-lab/docs/pilot.html"]
        with self.assertRaises(ValueError):
            make.add_pages(incomplete, "b" * 40)
        del files["duet-lab/docs/tools.html"]
        with self.assertRaises(ValueError):
            make.add_pages(files, "b" * 40)
