"""End-to-end checks of the inventory against the actual files with independent archive readers."""

import hashlib
import io
import json
import os
import stat
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from duet_lab import bundle, kit, sbom
from duet_lab.arena import LabError

REV = "a" * 40
NAMES = ["duet-tools.tar", "Duet-offline.zip", "duet-tools.cdx.json", "Duet-offline.cdx.json"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def walk(entries):
    for item in entries:
        yield item
        yield from walk(item.get("components", []))


class Release(unittest.TestCase):
    def setUp(self):
        self.tools = bundle.inventory(None)
        self.clients = {}
        self.src = {}
        license_bytes = (kit.ROOT / "LICENSE").read_bytes()
        for name in ["duet-lab", *self.tools]:
            self.src[name + "/LICENSE"] = (0o644, license_bytes)
        for name, tool in self.tools.items():
            for path in tool["files"]:
                body = ("test fixture " + path + "\n").encode()
                self.clients[path] = body
                self.src[name + "/" + path] = (0o755, body)
                tool["files"][path] = digest(body)
        self.clients.update(bundle.layout(self.tools)[1])
        self.src["duet-tools.tar"] = (0o644, bundle.encode(self.clients))
        self.src["duet-lab/실습.md"] = (0o644, b"example")
        self.src["START.html"] = (0o644, b"offline")
        self.src["START.en.html"] = (0o644, b"offline")
        self.src["SOURCES.txt"] = (0o644, sbom.sources(REV, self.tools))

    def build(self):
        return sbom.assets(kit.encode(self.src), self.tools, REV)

    def test_deterministic_and_all_archives_covered_by_checksums(self):
        outputs = self.build()
        self.src = dict(reversed(list(self.src.items())))
        self.tools = dict(reversed(list(self.tools.items())))
        self.assertEqual(outputs, self.build())
        self.assertEqual(set(outputs), {*NAMES, "SHA256SUMS"})
        expected = "".join(f"{digest(outputs[name])}  {name}\n" for name in NAMES)
        self.assertEqual(outputs["SHA256SUMS"].decode(), expected)

    def test_walk_both_inventories_and_compare_every_file_and_hash(self):
        outputs = self.build()
        with zipfile.ZipFile(io.BytesIO(outputs[NAMES[1]])) as archive:
            members = {(NAMES[1], k): archive.read(k) for k in archive.namelist()}
        self.assertEqual(members[NAMES[1], "Duet/duet-tools.tar"], outputs[NAMES[0]])
        with tarfile.open(fileobj=io.BytesIO(outputs[NAMES[0]]), mode="r:") as archive:
            clients = {(NAMES[0], m.name): archive.extractfile(m).read() for m in archive}
        for subject, report in zip(NAMES[:2], NAMES[2:]):
            with self.subTest(subject=subject):
                full = subject == NAMES[1]
                expected = {**clients, **members} if full else clients
                bom = json.loads(outputs[report])
                self.assertEqual((bom["bomFormat"], bom["specVersion"]), ("CycloneDX", "1.6"))
                root = bom["metadata"]["component"]
                self.assertEqual(root["name"], subject)
                self.assertEqual(root["version"], REV)
                self.assertEqual(
                    root["hashes"], [{"alg": "SHA-256", "content": digest(outputs[subject])}]
                )
                components = list(walk(bom["components"]))
                refs = [item["bom-ref"] for item in [root, *components]]
                self.assertEqual(len(refs), len(set(refs)))
                self.assertEqual(bom["compositions"][0]["aggregate"], "incomplete_first_party_only")
                self.assertTrue(set(bom["compositions"][0]["assemblies"]) <= set(refs))
                found = {}
                projects = {k: v["commit"] for k, v in self.tools.items()}
                if full:
                    projects["duet-lab"] = REV
                for item in components:
                    if item["type"] == "application":
                        rev = projects.pop(item["name"])
                        self.assertEqual(item["version"], rev)
                        self.assertEqual(item["purl"], f"pkg:github/fjvbn2003/{item['name']}@{rev}")
                        self.assertEqual(
                            item["licenses"][0]["license"], dict(id="MIT-0", acknowledgement="declared")
                        )
                        for f in item["components"]:
                            data = {p["name"]: p["value"] for p in f["properties"]}
                            if full:
                                self.assertTrue(
                                    data["duet:path"].startswith("Duet/" + item["name"] + "/")
                                )
                            else:
                                self.assertIn(data["duet:path"], self.tools[item["name"]]["files"])
                        continue
                    self.assertEqual(item["type"], "file")
                    attrs = {p["name"]: p["value"] for p in item["properties"]}
                    key = attrs["duet:archive"], attrs["duet:path"]
                    self.assertNotIn(key, found)
                    self.assertEqual(
                        item["hashes"], [{"alg": "SHA-256", "content": digest(expected[key])}]
                    )
                    self.assertEqual(int(attrs["duet:bytes"]), len(expected[key]))
                    found[key] = True
                self.assertFalse(projects)
                self.assertEqual(set(expected), set(found))

    def test_license_and_client_disagreement_are_fatal(self):
        for name in (
            "pgduet/LICENSE",
            "duet-lab/LICENSE",
            "pgduet/sql/pgduet.sql",
            "pgduet/lib/serve.py",
            "s3duet/bin/s3duet",
            "SOURCES.txt",
            "duet-tools.tar",
        ):
            with self.subTest(name=name):
                mode, data = self.src[name]
                self.src[name] = mode, data + b"changed"
                with self.assertRaises((ValueError, LabError)):
                    self.build()
                self.src[name] = mode, data

    def test_unmapped_repository_or_ambiguous_tool_cannot_be_skipped(self):
        self.src["unknown/LICENSE"] = (0o644, b"unmapped")
        with self.assertRaises((ValueError, LabError)):
            self.build()
        del self.src["unknown/LICENSE"]
        self.tools["etcdduet"]["files"]["bin/pgduet"] = digest(self.clients["bin/pgduet"])
        with self.assertRaises((ValueError, LabError)):
            self.build()

    def test_new_directory_only_and_all_files_are_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "release"
            output = self.build()
            kit.publish(target, output)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o700)
            self.assertEqual({p.name: p.read_bytes() for p in target.iterdir()}, output)
            self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in target.iterdir()))
            for name in ("empty", "link"):
                other = Path(tmp) / name
                if name == "empty":
                    other.mkdir()
                else:
                    other.symlink_to(target)
                with self.assertRaises((ValueError, LabError, FileExistsError)):
                    kit.publish(other, output)
            with self.assertRaises((ValueError, LabError, FileExistsError)):
                kit.publish(target, output)
            self.assertEqual({p.name: p.read_bytes() for p in target.iterdir()}, output)

    def test_partial_build_never_appears_as_a_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "release"
            outputs = self.build()
            with patch.object(kit, "atomic_output", side_effect=OSError("out of space")):
                with self.assertRaises(OSError):
                    kit.publish(target, outputs)
            self.assertFalse(list(Path(tmp).iterdir()))

            def race(staged, dest):
                (dest / "foreign").write_bytes(b"keep")
                rename(staged, dest)

            rename = os.rename
            with patch("os.rename", side_effect=race):
                with self.assertRaises(OSError):
                    kit.publish(target, outputs)
            self.assertEqual({p.name: p.read_bytes() for p in target.iterdir()}, {"foreign": b"keep"})
