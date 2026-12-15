"""Validate the complete payloads of one closed SeaweedFS directory against an independent record."""

import math
import re
import time

from .arena import LabError, run
from .ledger import snapshot
from .protocol import parse_json

DIFFERENCES = {"only_a", "only_b", "kind_mismatch", "content_differs", "unreadable_a", "unreadable_b"}
NODE_METRICS = {
    f"tree_{source}_{node}": (f"tree_{suffix}", node)
    for source, suffix in (
        ("files", "files"),
        ("only", "exclusive_paths"),
        ("unreadable", "unreadable_files"),
    )
    for node in ("a", "b")
}
HELP = {
    "duet_weedduet_tree_verified": "Whether both file trees matched the reviewed directory.",
    "duet_weedduet_tree_files": "Files listed on this filer in the reviewed directory.",
    "duet_weedduet_tree_exclusive_paths": "Paths present only on this filer.",
    "duet_weedduet_tree_unreadable_files": "Files on this filer that failed the read check.",
    "duet_weedduet_tree_kind_mismatch": "Paths with different file types.",
    "duet_weedduet_tree_content_differs": "Paths with conflicting content.",
}
# Only known diagnostics become labels. Never include an endpoint, path, hash or command output.
ERRORS = {
    1: ("tree_mismatch", "read_budget", "listing_changed"),
    2: ("below_min_files", "node_identity", "cannot_compare"),
}
MAX_BYTES = 16384


def require(test):
    if not test:
        raise LabError("Invalid weedduet reference, arguments or verification report.")


def number(value):
    return type(value) is int and 0 <= value < 10**18


def reference(stream):
    raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES)
    value = parse_json(raw.decode("utf-8"))
    require(
        isinstance(value, dict)
        and set(value) == {"schema", "path", "files", "directories", "bytes", "tree_sha256"}
    )
    require(number(value["schema"]) and value["schema"] == 1)
    require(number(value["files"]) and value["files"] > 0)
    require(number(value["directories"]) and number(value["bytes"]) and number(2 * value["bytes"]))
    require(isinstance(value["tree_sha256"], str) and re.fullmatch("[0-9a-f]{64}", value["tree_sha256"]))
    path = value["path"]
    require(isinstance(path, str) and path.startswith("/") and path.isprintable())
    require(path == "/" or all(part not in ("", ".", "..") for part in path[1:].split("/")))
    require(not (path + "/").startswith(("/.weedduet/", "/topics/.system/")))
    return value


def endpoints(flags):
    """Forward exactly the same two URLs. Nothing else can affect the verify invocation."""
    options = {}
    args = iter(flags)
    for arg in args:
        name, sep, value = arg.partition("=")
        require(name in ("--a", "--b", "--timeout", "--max-age-seconds") and name not in options)
        if not sep:
            value = next(args, "")
        require(value and not value.startswith("-"))
        if name in ("--timeout", "--max-age-seconds"):
            require(re.fullmatch("[0-9]{1,18}", value))
        options[name] = value
    # When omitted, both check and verify use the same WEEDDUET_A_URL / WEEDDUET_B_URL.
    return [item for option in ("--a", "--b") if option in options for item in (option, options[option])]


def outcome(code, body, expected):
    require(isinstance(body, dict))
    if set(body) == {"error"}:
        require(body["error"] in ERRORS.get(code, ()))
        return {"tree_verified": 0}, body["error"]
    fields = {"files_a", "files_b", "counts"}
    require(code in (0, 1) and set(body) == (fields if code else fields | {"tree_sha256"}))
    counts = body["counts"]
    require(
        isinstance(counts, dict) and counts.keys() == DIFFERENCES and all(map(number, counts.values()))
    )
    require(number(body["files_a"]) and number(body["files_b"]))
    require(bool(code) == any(counts.values()))
    if not code:
        require(body["tree_sha256"] == expected["tree_sha256"])
        require(body["files_a"] == body["files_b"] == expected["files"])
    metrics = {
        "tree_verified": int(code == 0),
        "tree_files_a": body["files_a"],
        "tree_files_b": body["files_b"],
        **{"tree_" + key: value for key, value in counts.items()},
    }
    return metrics, "tree_different" if code else None


def remaining(end):
    duration = end - time.monotonic()
    if duration <= 0 or not math.isfinite(duration):
        raise LabError("The combined tree and heartbeat check exceeded its deadline.")
    return duration


def scan(args, end):
    try:
        with snapshot(args.tree_reference) as stream:
            record = reference(stream)
            command = [
                args.tool,
                "verify",
                "--summary",
                "--read-data",
                "--json",
                "--path",
                record["path"],
                "--min-files",
                str(record["files"]),
                "--max-bytes",
                str(2 * record["bytes"]),
                "--expect-sha256",
                record["tree_sha256"],
                *endpoints(args.args),
            ]
            proc = run(command, purpose="weedduet verify", timeout=remaining(end), accept=(0, 1, 2))
            return outcome(proc.returncode, parse_json(proc.stdout), record)
    except (OSError, UnicodeError) as exc:
        raise LabError("Cannot read a stable tree reference.") from exc
