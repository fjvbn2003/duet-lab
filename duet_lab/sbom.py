"""Describe the files we ship. Never discover components from a workstation or a running service."""

import io
import json
import re
import zipfile

from . import bundle
from .bundle import require, sha

KIT = "Duet-offline.zip"
TAR = "duet-tools.tar"
REPORTS = ("duet-tools.cdx.json", "Duet-offline.cdx.json")
OWNER = "fjvbn2003"
GITHUB = "https://github.com/" + OWNER + "/"
# A changed license needs review before the release declares another SPDX identifier.
MIT_ZERO = "9da0be3f7619dab36deff2818f3e2b71e0c5194a2deccdd5fa94c96cb52dd949"


def sources(revision, tools):
    versions = {"duet-lab": revision, **{name: tools[name]["commit"] for name in sorted(tools)}}
    for name, commit in versions.items():
        require(re.fullmatch("[a-z][a-z0-9-]+", name) and re.fullmatch("[0-9a-f]{40}", commit))
    return "".join(
        f"{name}  {GITHUB}{name}/commit/{commit}\n" for name, commit in versions.items()
    ).encode()


def licenses():
    return [{"license": {"id": "MIT-0", "acknowledgement": "declared"}}]


def hashes(data):
    return [{"alg": "SHA-256", "content": sha(data)}]


def properties(**attrs):
    return [{"name": "duet:" + name, "value": str(value)} for name, value in attrs.items()]


def member(archive, path, data):
    # Keep identical copies in the ZIP and the nested tar individually addressable.
    return {
        "type": "file",
        "bom-ref": f"member:{archive}!/{path}",
        "name": path.rsplit("/", 1)[-1],
        "hashes": hashes(data),
        "properties": properties(archive=archive, path=path, bytes=len(data)),
    }


def project(name, revision, files):
    url = GITHUB + name
    return {
        "type": "application",
        "bom-ref": f"repo:{name}@{revision}",
        "name": name,
        "group": OWNER,
        "version": revision,
        "purl": f"pkg:github/{OWNER}/{name}@{revision}",
        "licenses": licenses(),
        "externalReferences": [
            {"type": "vcs", "url": f"{url}/tree/{revision}"},
            {
                "type": "license",
                "url": f"{url}/blob/{revision}/LICENSE",
                "hashes": [{"alg": "SHA-256", "content": MIT_ZERO}],
            },
        ],
        "components": files,
    }


def inventory(name, raw, revision, parts):
    parent = "archive:" + name
    scope = "Includes the embedded client tar. " if name == KIT else ""
    root = {
        "type": "application",
        "bom-ref": parent,
        "name": name,
        "group": OWNER,
        "version": revision,
        "description": (
            "First-party files in this archive. "
            + scope
            + "The archive version identifies the Lab build revision. Project versions identify source commits. "
            "External runtimes, service images, development dependencies and site configuration are excluded."
        ),
        "hashes": hashes(raw),
        "licenses": licenses(),
        "externalReferences": [{"type": "vcs", "url": GITHUB + "duet-lab/tree/" + revision}],
        "properties": properties(bytes=len(raw)),
    }
    # Omit optional generation time and random serial so two builders produce identical bytes.
    doc = {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {"component": root},
        "components": parts,
        "compositions": [
            {
                "aggregate": "incomplete_first_party_only",
                "assemblies": [parent] + [c["bom-ref"] for c in parts if "components" in c],
            }
        ],
    }
    return (json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("ascii")


def assets(blob, tools, revision):
    """Inventory only the in-memory ZIP just produced and verified by kit.encode."""
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        files = {
            path[len("Duet/") :]: archive.read(path)
            for path in archive.namelist()
            if path.startswith("Duet/")
        }
        require(len(files) == len(archive.infolist()))
    require(files["SOURCES.txt"] == sources(revision, tools))
    tar = files[TAR]
    clients = bundle.decode(tar, bundle.layout(tools)[0])
    require(sha(clients["LICENSE"]) == MIT_ZERO, "Review the client license before publishing.")
    packaged = []
    snapshots = []
    mapped = set()
    remaining = set(files)
    for name in sorted([*tools, "duet-lab"]):
        require(sha(files[name + "/LICENSE"]) == MIT_ZERO, f"Review the license for {name}.")
        keys = sorted(path for path in remaining if path.startswith(name + "/"))
        remaining.difference_update(keys)
        commit = revision if name == "duet-lab" else tools[name]["commit"]
        snapshots.append(project(name, commit, [member(KIT, "Duet/" + k, files[k]) for k in keys]))
        if name == "duet-lab":
            continue
        members = []
        for path in sorted(tools[name]["files"]):
            require(path not in mapped and clients[path] == files[name + "/" + path], path)
            members.append(member(TAR, path, clients[path]))
            mapped.add(path)
        packaged.append(project(name, commit, members))
    require(remaining == {"START.html", "START.en.html", "SOURCES.txt", "SHA256SUMS", TAR})
    require(set(clients) - mapped == {"LICENSE", "SHA256SUMS", bundle.MANIFEST})
    for key in sorted(remaining):
        item = member(KIT, "Duet/" + key, files[key])
        if key == TAR:
            item["components"] = [member(TAR, k, clients[k]) for k in sorted(clients)]
        snapshots.append(item)
    packaged.extend(member(TAR, k, clients[k]) for k in sorted(set(clients) - mapped))
    outputs = {
        TAR: tar,
        KIT: blob,
        REPORTS[0]: inventory(TAR, tar, revision, packaged),
        REPORTS[1]: inventory(KIT, blob, revision, snapshots),
    }
    outputs["SHA256SUMS"] = "".join(f"{sha(data)}  {name}\n" for name, data in outputs.items()).encode(
        "ascii"
    )
    return outputs
