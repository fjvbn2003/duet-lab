"""Pack only the twelve tested client tools. No downloaded code runs here."""

import hashlib
import io
import json
import os
import stat
import tarfile
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path

from . import catalog, clients
from .arena import LabError
from .arguments import Once
from .ledger import signature, snapshot
from .report import ROOT, atomic_output
from .sources import fetch, read_pins

MAX_FILE = 1 << 20
MAX_ARCHIVE = 16 << 20
BLOCK = tarfile.BLOCKSIZE
MANIFEST = "manifest.json"


def require(ok, message="The bundle does not match the selected tools in this checkout."):
    if not ok:
        raise LabError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def selection_for(tools):
    selection = sorted(catalog.FIELDS if tools is None else tools)
    require(
        selection and len(set(selection)) == len(selection) and set(selection) <= set(catalog.FIELDS),
        "Choose each known tool once.",
    )
    return selection


def inventory(tools):
    selection = selection_for(tools)
    locks, _ = clients.selection()
    return {name: clients.driver(locks[name]) for name in selection}


def recorded_inventory(tools):
    """Resolve only the original recording inputs, never a fallback for a new build."""
    selection = selection_for(tools)
    trials = catalog.read_recording(catalog.TRIALS)
    catalog.validate(trials)
    locks = read_pins(ROOT / "engines.lock.json")
    result = {}
    for name in selection:
        row = trials[name]
        files = {"bin/" + name: row["source_sha256"]}
        if name in catalog.LIVE:
            lock = locks[catalog.LIVE[name]]
            require(
                lock["commit"] == row["commit"] and lock["files"]["bin/" + name] == files["bin/" + name]
            )
            files = lock["files"]
        result[name] = dict(commit=row["commit"], files=files)
    return result


def read(path, limit=MAX_FILE):
    with snapshot(path) as stream:
        raw = stream.read(limit + 1)
    require(0 < len(raw) <= limit, "The input is empty or exceeds its size limit.")
    return raw


def layout(tools):
    # Never derive an output path from the incoming archive or its manifest.
    hashes = {path: digest for tool in tools.values() for path, digest in tool["files"].items()}
    manifest = dict(schema=1, tools=tools)
    generated = {
        MANIFEST: (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("ascii"),
        "LICENSE": read(ROOT / "LICENSE"),
    }
    hashes.update((path, sha(raw)) for path, raw in generated.items())
    sums = "".join(f"{digest}  {path}\n" for path, digest in sorted(hashes.items()))
    generated["SHA256SUMS"] = sums.encode("ascii")
    hashes["SHA256SUMS"] = sha(generated["SHA256SUMS"])
    return hashes, generated


def mode(name):
    return 0o700 if name.startswith("bin/") else 0o600


def encode(files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in sorted(files.items()):
            item = tarfile.TarInfo(name)
            item.size = len(data)
            item.mode = mode(name)
            archive.addfile(item, io.BytesIO(data))
    raw = out.getvalue()
    require(len(raw) <= MAX_ARCHIVE)
    return raw


def check_file(name, data, expected):
    require(
        0 < len(data) <= MAX_FILE and sha(data) == expected,
        f"Unexpected contents for {name}. Check the source revision.",
    )


def build(tools, directory):
    hashes, files = layout(tools)
    for name, spec in tools.items():
        for path in spec["files"]:
            if directory is None:
                data = fetch(
                    f"https://raw.githubusercontent.com/fjvbn2003/{name}/{spec['commit']}/{path}"
                )
            else:
                data = read(directory / name / path)
            check_file(path, data, hashes[path])
            files[path] = data
    return encode(files)


def decode(raw, hashes):
    """Walk a fixed number of bounded, uncompressed USTAR entries and require canonical bytes."""
    files = {}
    offset = 0
    for name, digest in sorted(hashes.items()):
        try:
            item = tarfile.TarInfo.frombuf(raw[offset : offset + BLOCK], "ascii", "strict")
        except (tarfile.HeaderError, ValueError, OverflowError) as exc:
            raise LabError("Invalid bundle header.") from exc
        require(item.name == name and item.type == tarfile.REGTYPE and 0 < item.size <= MAX_FILE)
        offset += BLOCK
        data = raw[offset : offset + item.size]
        check_file(name, data, digest)
        files[name] = data
        offset += (item.size + BLOCK - 1) // BLOCK * BLOCK
    # Also binds all metadata, padding and the end of the archive. No extra members.
    require(encode(files) == raw)
    return files


@contextmanager
def directory_bytes(path, names):
    """Read only the exact private layout. Callers authenticate the bytes before use."""
    files = {}
    folders = {name.split("/")[0] for name in names if "/" in name}
    observed = {}
    with ExitStack() as opened:
        for prefix in ("", *sorted(folders)):
            folder = path / prefix if prefix else path
            prefix = prefix + "/" if prefix else ""
            before = folder.lstat()
            require(
                stat.S_ISDIR(before.st_mode)
                and stat.S_IMODE(before.st_mode) == 0o700
                and before.st_uid == os.geteuid()
            )
            observed[folder] = signature(before)
            expected = {s[len(prefix) :].split("/")[0] for s in names if s.startswith(prefix)}
            with os.scandir(folder) as entries:
                for child in entries:
                    require(child.name in expected)
                    expected.remove(child.name)
                    name = prefix + child.name
                    if name in folders:
                        continue
                    leaf = Path(child.path)
                    require(stat.S_ISREG(leaf.lstat().st_mode))
                    file = opened.enter_context(snapshot(leaf))
                    info = os.fstat(file.fileno())
                    require(
                        stat.S_IMODE(info.st_mode) == mode(name)
                        and info.st_nlink == 1
                        and info.st_uid == os.geteuid()
                    )
                    data = file.read(MAX_FILE + 1)
                    require(0 < len(data) <= MAX_FILE)
                    files[name] = data
            require(not expected)
        yield files
    require(all(signature(folder.lstat()) == before for folder, before in observed.items()))


def audit_directory(path, hashes):
    with directory_bytes(path, hashes) as files:
        for name, data in files.items():
            check_file(name, data, hashes[name])
        return encode(files)


def stage(destination, files, hashes, expected):
    """Verify a private sibling first. Never overwrite someone else's existing directory."""
    require(not os.path.lexists(destination), "Choose a new destination in a trusted directory.")
    parent = destination.parent
    with tempfile.TemporaryDirectory(dir=parent, prefix=".duet-stage-") as folder:
        work = Path(folder)
        for subdir in sorted({name.split("/")[0] for name in files if "/" in name}):
            (work / subdir).mkdir(mode=0o700)
        for name, data in files.items():
            with atomic_output(work / name, mode=mode(name), binary=True) as output:
                output.write(data)
        require(sha(audit_directory(work, hashes)) == expected)
        # mkdir reserves this new name exclusively, even if it appeared while staging.
        # Publish the checked directory over our empty reservation on the same filesystem.
        destination.mkdir(mode=0o700)
        os.rename(work, destination)
        fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def directory_tools(directory):
    """Bound the set of candidate names before checking the complete layout."""
    require(stat.S_ISDIR(directory.lstat().st_mode))
    programs = directory / "bin"
    require(stat.S_ISDIR(programs.lstat().st_mode))
    names = set()
    with os.scandir(programs) as entries:
        for entry in entries:
            require(entry.name in catalog.FIELDS)
            names.add(entry.name)
    require(names)
    return names


def drill_files(directory, expected, required):
    """Bind an offline drill to this exact directory and retain the bytes we verified."""
    names = directory_tools(directory)
    require(set(required) <= names, "The bundle lacks a required tool.")
    hashes, _ = layout(inventory(names))
    raw = audit_directory(directory, hashes)
    require(sha(raw) == expected, "Unexpected bundle SHA-256.")
    return decode(raw, hashes)


def options(sub):
    parser = sub.add_parser("bundle", help="pack, verify or unpack the tested tools for offline use")
    operations = parser.add_subparsers(dest="operation", required=True)
    create = operations.add_parser("build", help="build a reproducible, uncompressed tar archive")
    source = create.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--fetch", action="store_true", help="download selected files from pinned GitHub commits"
    )
    source.add_argument(
        "--checkouts",
        action=Once,
        type=Path,
        help="read DIR/<project> offline and require tested file hashes",
    )
    create.add_argument(
        "--out", action=Once, type=Path, required=True, help="a new archive file in an existing directory"
    )
    verify = operations.add_parser(
        "verify", help="compare a tar archive or unpacked directory to this checkout"
    )
    unpack = operations.add_parser(
        "unpack", help="check an approved tar archive and create a private directory"
    )
    unpack.add_argument(
        "--directory", action=Once, type=Path, required=True, help="new path in a trusted parent directory"
    )
    for cmd in (create, verify, unpack):
        cmd.add_argument(
            "--tool",
            choices=sorted(catalog.FIELDS),
            action="append",
            help="select a tool (repeatable, default all twelve)",
        )
        cmd.add_argument(
            "--json", action="store_true", help="show selected tools and archive hash as JSON"
        )
        if cmd is not create:
            cmd.add_argument("input", type=Path)
            cmd.add_argument(
                "--expect-sha256",
                action=Once,
                required=cmd is unpack,
                help="archive digest obtained independently",
            )


def command(args):
    tools = inventory(args.tool)
    if args.operation == "build":
        require(
            args.out.parent.is_dir() and not os.path.lexists(args.out),
            "Choose a new file in an existing directory.",
        )
        raw = build(tools, args.checkouts)
        with atomic_output(args.out, binary=True) as output:
            output.write(raw)
    else:
        hashes, _ = layout(tools)
        directory = stat.S_ISDIR(args.input.lstat().st_mode)
        if directory:
            require(args.operation == "verify", "Unpack requires a tar archive.")
            raw = audit_directory(args.input, hashes)
        else:
            raw = read(args.input, MAX_ARCHIVE)
        if args.expect_sha256 is not None:
            require(sha(raw) == args.expect_sha256, "Unexpected bundle SHA-256.")
        if not directory:
            files = decode(raw, hashes)
            if args.operation == "unpack":
                stage(args.directory, files, hashes, args.expect_sha256)
    if args.json:
        print(
            json.dumps(
                dict(schema=1, tools=sorted(tools), sha256=sha(raw), bytes=len(raw)), sort_keys=True
            )
        )
    else:
        print("Tools", ", ".join(sorted(tools)))
        print("Archive SHA-256", sha(raw))
    return 0
