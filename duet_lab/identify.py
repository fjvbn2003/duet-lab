"""Match saved client files to recorded trials without executing any client."""

import json
import os
import stat
import sys
from contextlib import ExitStack
from pathlib import Path

from . import bundle, catalog, clients
from .arena import LabError
from .deploy_compare import Once
from .ledger import signature
from .protocol import parse_json
from .report import ROOT
from .sources import client_paths

SAMPLE = "2027-01-01"
INDEX_SHA256 = "e34dd66ac4d62f9676ae1af43ab271f3f8be84d8c68d6da689d032760c9a3980"
LABELS = ("rc1", "rc2", "lab", SAMPLE)


def options(commands):
    cmd = commands.add_parser(
        "identify",
        help="compare client files with recorded versions offline",
        description=(
            "Read a stationary copy of bin/TOOL and its companion files. "
            "No client runs. A match does not authorize a deployment or a change of writer."
        ),
        allow_abbrev=False,
    )
    cmd.add_argument("tool", choices=[*sorted(catalog.FIELDS), "all"])
    cmd.add_argument("directory", type=Path, help="directory containing bin/")
    cmd.add_argument(
        "--checkouts", action="store_true", help="read DIRECTORY/TOOL/bin/TOOL for each tool"
    )
    cmd.add_argument(
        "--expect",
        action=Once,
        choices=LABELS,
        help="require one reference for every tool (lab means this checkout's clients.lock.json)",
    )
    cmd.add_argument("--lang", choices=("en", "ko"), default="en")
    cmd.add_argument("--json", action="store_true")


def trial_index():
    """Use the January observations only for identification, never for installation."""
    directory = "client-checks/" + SAMPLE + "/"
    raw = clients.read_member(ROOT, "examples", directory + "index.json")
    if bundle.sha(raw) != INDEX_SHA256:
        raise LabError("Unexpected client trial index.")
    index = parse_json(raw.decode("utf-8"))
    locks = index["locks"]
    clients.validate(locks, index["trials"])
    for name, pin in locks.items():
        for path, expected in pin["reports"].items():
            raw = clients.read_member(ROOT, "examples", directory + name + "/" + path)
            if bundle.sha(raw) != expected:
                raise LabError("Unexpected client trial record.")
    return locks, index["trials"]


def references():
    return {
        "rc1": bundle.recorded_inventory(None),
        "rc2": clients.rc2_selection(),
        "lab": clients.selection()[0],
        SAMPLE: trial_index()[0],
    }


def read_input(root, path, flags):
    """Only path components from the fixed client layouts reach this function."""
    *directories, leaf = path.split("/")
    with ExitStack() as stack:
        parent = root
        parents = []
        try:
            for part in directories:
                parent = os.open(part, flags | os.O_DIRECTORY, dir_fd=parent)
                stack.callback(os.close, parent)
                parents.append(signature(os.fstat(parent)))
            before = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            # RC1 and RC2 have no PostgreSQL probe. Absence is part of a file set.
            return None, parents
        if not stat.S_ISREG(before.st_mode) or before.st_size > bundle.MAX_FILE:
            raise LabError("Expected a regular client file of at most 1 MiB.")
        with os.fdopen(os.open(leaf, flags, dir_fd=parent), "rb") as stream:
            initial = signature(before)
            if signature(os.fstat(stream.fileno())) != initial:
                raise LabError("Client file replaced.")
            data = stream.read(bundle.MAX_FILE + 1)
            if len(data) != before.st_size or signature(os.fstat(stream.fileno())) != initial:
                raise LabError("Client file changed.")
        return bundle.sha(data), [*parents, initial]


def scan(directory, names, checkouts):
    files = {}
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    root = os.open(directory, flags | os.O_DIRECTORY)
    try:
        before = signature(os.fstat(root))
        for name in names:
            paths = sorted(client_paths(name, probe=True))
            prefix = name + "/" if checkouts else ""
            files[name] = {path: read_input(root, prefix + path, flags) for path in paths}
        if before != signature(os.fstat(root)):
            raise LabError("Client directory changed.")
        return before, files
    finally:
        os.close(root)


def compare(args, refs):
    names = sorted(catalog.FIELDS) if args.tool == "all" else [args.tool]
    inputs = args.directory, names, args.checkouts
    first = scan(*inputs)
    if first != scan(*inputs):
        raise LabError("Different observations of client files.")
    observed = {
        name: {path: value for path, (value, _) in files.items()}
        for name, files in first[1].items()
    }
    return match(observed, refs, args.expect)


def match(observed, refs, expected):
    """Compare all paths, including files absent from an older layout."""
    if not observed:
        raise LabError("No client selected.")
    tools = {}
    for name, files in observed.items():
        if name not in catalog.FIELDS or set(files) != client_paths(name, probe=True):
            raise LabError("Incomplete client observation.")
        matches, differences = {}, {}
        for label, pins in refs.items():
            pin = pins[name]
            differences[label] = [
                path for path, value in files.items() if value != pin["files"].get(path)
            ]
            if not differences[label]:
                matches[label] = pin["commit"]
        tools[name] = dict(files=files, matches=matches, differences=differences)
    # A mixture of known tools may not match any one recorded set.
    common = [label for label in refs if all(label in t["matches"] for t in tools.values())]
    warnings = []
    if "s3duet" in tools and {"rc1", "rc2"}.intersection(tools["s3duet"]["matches"]):
        warnings.append("s3_metadata")
    return dict(
        schema=1, scope="client_files", tools=tools, matches=common, expected=expected,
        matches_expected=expected in common if expected else None, warnings=warnings,
    )


def difference(path, observed, required, ko):
    if observed[path] is None:
        reason = "누락" if ko else "missing"
    elif path not in required:
        reason = "추가" if ko else "unexpected"
    else:
        reason = "내용 다름" if ko else "changed"
    return f"{path} ({reason})"


def display(report, refs, ko):
    print(
        "도구별로 일치하는 시험 기록과 해당 기록의 소스 커밋입니다."
        if ko else "Matching records and the source commits used for each trial"
    )
    expected = report["expected"]
    for tool, row in report["tools"].items():
        matches = ", ".join(f"{key} {rev[:10]}" for key, rev in row["matches"].items())
        print(f"{tool:<12}", matches or ("일치하는 기록 없음" if ko else "No match"))
        for label, paths in row["differences"].items():
            if paths and (label == expected if expected else not matches):
                required = refs[label][tool]["files"]
                details = [difference(p, row["files"], required, ko) for p in paths]
                print("  ", label, "·", ", ".join(details))
    print(
        "공통 기록" if ko else "Shared reference",
        ", ".join(report["matches"]) or ("없음" if ko else "None"),
    )
    if not report["matches"] and all(row["matches"] for row in report["tools"].values()):
        print(
            "도구별로 일치하는 기록은 있지만 전체 조합을 시험한 기록이 없습니다."
            if ko else "Each tool matches a record, but no single set covers all of them."
        )
    if expected:
        text = ("일치" if ko else "Matches") if report["matches_expected"] else (
            "불일치" if ko else "Mismatch"
        )
        print(expected, text)
    if "s3_metadata" in report["warnings"]:
        print(
            "RC1·RC2의 s3duet은 x-amz-missing-meta가 있어도 복사할 수 있습니다. 복사 전에 원장을 확인하세요."
            if ko else "RC1 and RC2 s3duet can copy despite x-amz-missing-meta. Check the ledger first."
        )
    print(
        "파일만 대조했습니다. 서비스 상태와 쓰기 전환 승인은 별도로 확인하세요."
        if ko else "Files only. Check service health and writer approval separately."
    )


def command(args):
    ko = args.lang == "ko"
    try:
        refs = references()
    except (LabError, OSError, ValueError, TypeError, KeyError):
        print("Duet Lab 시험 기록을 확인하세요." if ko else "Check the Duet Lab trial records.", file=sys.stderr)
        return 2
    try:
        report = compare(args, refs)
    except (LabError, OSError, ValueError):
        print(
            "파일을 읽을 수 없거나 읽는 중 바뀌었습니다. 링크가 없는 고정 사본을 확인하세요."
            if ko else "Unsafe, unreadable or changing input. Use a stationary copy without symlinks.",
            file=sys.stderr,
        )
        return 2
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        display(report, refs, ko)
    return int(not report["matches"] or report["matches_expected"] is False)
