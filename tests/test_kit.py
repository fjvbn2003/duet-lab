import hashlib
import io
import stat
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from duet_lab import kit as make
from duet_lab.portable import ICON_LINK


class Kit(unittest.TestCase):
    def test_invoice_exercise_matches_the_packaged_client_and_its_own_copy(self):
        example = "duet-lab/examples/s3-invoice.json"
        client = "s3duet/tests/ubuntu/invoice.json"
        tool = "s3duet/bin/s3duet"
        command = b"test executable"
        digest = hashlib.sha256(command).hexdigest().encode()
        record = b'{"source_sha256":"' + digest + b'"}'
        payload = {
            client: (0o644, record),
            example: (0o644, record),
            tool: (0o755, command),
        }
        make.check_invoice(payload)
        for key in payload:
            with self.subTest(key=key):
                changed = dict(payload)
                del changed[key]
                with self.assertRaisesRegex(ValueError, "invoice"):
                    make.check_invoice(changed)
                changed[key] = (payload[key][0], payload[key][1] + b"\\n")
                with self.assertRaisesRegex(ValueError, "invoice"):
                    make.check_invoice(changed)
        for invalid in (b"", b"[]", b"{}", b"\\xff", b'{"source_sha256":0,' + record[1:]):
            changed = {**payload, client: (0o644, invalid), example: (0o644, invalid)}
            with self.subTest(record=invalid), self.assertRaisesRegex(ValueError, "invoice"):
                make.check_invoice(changed)

    def test_routing_examples_are_reviewed_together(self):
        expected = {
            "duet-lab/examples/approved_route/approval.lua",
            "duet-lab/examples/approved_route/config.py",
            "pgduet/examples/routing/haproxy.cfg",
            "weedduet/examples/routing/haproxy.cfg",
        }
        self.assertEqual(set(make.REVIEWED_ROUTES), expected)
        for path in expected:
            self.assertRegex(make.REVIEWED_ROUTES[path], r"^[0-9a-f]{64}$")
            if path.startswith("duet-lab/"):
                real = Path(__file__).resolve().parents[1] / path.split("/", 1)[1]
                self.assertEqual(hashlib.sha256(real.read_bytes()).hexdigest(), make.REVIEWED_ROUTES[path])

    def test_routing_examples_cannot_be_missing_or_substituted(self):
        # Unlike an archive build, this offline test has no sibling checkouts.
        payload = {name: (0o644, name.encode()) for name in make.REVIEWED_ROUTES}
        pins = {path: hashlib.sha256(data).hexdigest() for path, (_, data) in payload.items()}
        with patch.dict(make.REVIEWED_ROUTES, pins, clear=True):
            make.check_routes(payload)
            for path in pins:
                with self.subTest(path=path):
                    shortened = dict(payload)
                    del shortened[path]
                    with self.assertRaisesRegex(ValueError, path):
                        make.check_routes(shortened)
                    shortened[path] = (0o644, b"server B 192.0.2.12:5432 backup\\n")
                    with self.assertRaisesRegex(ValueError, path):
                        make.check_routes(shortened)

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
        docs = {"index", "tools", "compare", "manual", "recovery", "orders", "guide", "pilot", "flow", "route", "xa", "reply", "receipts", "shift", "backup", "scans"}
        paths = [
            "duet_lab/comparison.html",
            "examples/approved-copies.json",
            "duet_lab/alternatives.json",
            "duet_lab/kit.html",
            "duet_lab/kit.json",
            "docs/deployment.md",
            "docs/deployment.ko.md",
            "docs/cases/index.html",
            "docs/cases/ko/index.html",
            "docs/cases/etcdduet.html",
            "docs/cases/ko/etcdduet.html",
            "docs/cases/valkeyduet.html",
            "docs/cases/ko/valkeyduet.html",
            "docs/cases/gitduet.html",
            "docs/cases/ko/gitduet.html",
            "docs/cases/s3duet.html",
            "docs/cases/ko/s3duet.html",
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
            self.assertIn('href="duet-lab/docs/xa.html?lang=' + lang + '"', page)
            self.assertIn('href="duet-lab/docs/reply.html?lang=' + lang + '"', page)
            self.assertIn('href="duet-lab/docs/receipts.html?lang=' + lang + '"', page)
            self.assertIn('href="duet-lab/docs/shift.html?lang=' + lang + '"', page)
            self.assertIn('href="duet-lab/docs/scans.html?lang=' + lang + '"', page)
            backup = f'href="duet-lab/docs/backup.html?lang={lang}"'
            self.assertIn(backup, page)
            self.assertLess(page.index(backup), page.index("python3 -B duet-lab/duet-lab doctor"))
            self.assertIn('href="duet-lab/docs/guide.html?lang=' + lang + '"', page)
            cases = "duet-lab/docs/cases/" + ("ko/" if suffix else "")
            for name in (
                "index.html", "etcdduet.html#etcd-space", "valkeyduet.html#replica-window", "gitduet.html#saved-refs",
                "s3duet.html#saved-invoice",
            ):
                self.assertIn('href="' + cases + name + '"', page)
                self.assertIn("<code>" + cases + name + "</code>", page)
                incomplete = dict(files)
                del incomplete[cases + name.split("#")[0]]
                with self.assertRaises(ValueError):
                    make.add_pages(incomplete, "b" * 40)
                if "#" in name:
                    path, fragment = name.split("#")
                    target = cases + path
                    marker = f'id="{fragment}"'.encode()
                    mode, content = files[target]
                    self.assertEqual(content.count(marker), 1)
                    for altered in [content.replace(marker, b""), content + b"<p " + marker + b"></p>"]:
                        with self.assertRaises(ValueError):
                            make.add_pages({**files, target: (mode, altered)}, "b" * 40)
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
        incomplete = dict(files)
        del incomplete["duet-lab/docs/backup.html"]
        with self.assertRaises(ValueError):
            make.add_pages(incomplete, "b" * 40)
        incomplete = dict(files)
        del incomplete["duet-lab/docs/xa.html"]
        with self.assertRaises(ValueError):
            make.add_pages(incomplete, "b" * 40)
        incomplete = dict(files)
        del incomplete["duet-lab/docs/reply.html"]
        with self.assertRaises(ValueError):
            make.add_pages(incomplete, "b" * 40)
        incomplete = dict(files)
        del incomplete["duet-lab/docs/scans.html"]
        with self.assertRaises(ValueError):
            make.add_pages(incomplete, "b" * 40)
        del files["duet-lab/docs/tools.html"]
        with self.assertRaises(ValueError):
            make.add_pages(files, "b" * 40)
