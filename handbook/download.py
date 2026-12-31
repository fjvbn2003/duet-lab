"""Render the release guide from reviewed, already published GitHub assets."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from duet_lab.portable import print_links, printable

from .sources import ICON_LINK, ROOT, SITE, policy, require

HERE = ROOT / "handbook"


def validate(data):
    require(
        isinstance(data, dict) and set(data) == {"current", "previous"}, "Expected two releases."
    )
    for record in data.values():
        require(
            isinstance(record, dict) and set(record) == {"tag", "commit", "sha256", "bytes"},
            "Check the release fields.",
        )
        for key, pattern in (
            ("tag", r"v[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[1-9][0-9]*)?"),
            ("commit", "[a-f0-9]{40}"),
            ("sha256", "[a-f0-9]{64}"),
        ):
            value = record[key]
            require(
                isinstance(value, str) and re.fullmatch(pattern, value), f"Invalid release {key}."
            )
        size = record["bytes"]
        # Web Crypto hashes a complete ArrayBuffer. Keep this interaction bounded.
        require(type(size) is int and 0 < size <= 32 * 1024**2, "Check the archive size.")
    for key in ("tag", "commit", "sha256"):
        require(data["current"][key] != data["previous"][key], f"Ambiguous release {key}.")


def records():
    data = json.loads((HERE / "download.json").read_bytes())
    validate(data)
    return data


def compare(path, record):
    """Compare to reviewed inputs without extracting or running the archive."""
    require(path.is_file() and not path.is_symlink(), "Choose a regular ZIP file.")
    size = record["bytes"]
    require(path.stat().st_size == size, "Unexpected ZIP size.")
    with path.open("rb") as source:
        raw = source.read(size + 1)
    require(
        len(raw) == size and hashlib.sha256(raw).hexdigest() == record["sha256"],
        "Unexpected ZIP digest.",
    )


def render():
    data = records()
    current = data["current"]
    previous = data["previous"]
    css = (HERE / "download.css").read_text(encoding="utf-8")
    js = (HERE / "download.js").read_text(encoding="utf-8")
    js, css = printable(js, css)
    html = (HERE / "download.html").read_text(encoding="utf-8")
    values = {
        **current,
        "megabytes": f"{current['bytes'] / 1024**2:.2f}",
        "formatted": f"{current['bytes']:,}",
        "short": current["commit"][:9],
        "old_tag": previous["tag"],
        "old_bytes": previous["bytes"],
        "old_sha": previous["sha256"],
        "site": SITE,
        "repo": "https://github.com/fjvbn2003/duet-lab",
        "policy": policy(js, css),
        "icon": ICON_LINK,
        "style": css,
        "script": js,
    }
    for key, value in values.items():
        html = html.replace("@@" + key + "@@", str(value))
    require("@@" not in html, "Unresolved download field.")
    return print_links(html)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, help="downloaded Duet-offline.zip to compare")
    args = parser.parse_args()
    try:
        record = records()["current"]
        compare(args.zip, record)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Size and SHA-256 match {record['tag']}. Verify build provenance separately.")


if __name__ == "__main__":
    main()
