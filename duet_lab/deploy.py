"""Offline, operator-selected client versions. Never run a bundled tool or change a server."""

import fcntl
import json
import os
import re
import stat
import sys
import time
from contextlib import contextmanager, suppress
from pathlib import Path

from . import bundle, catalog, deploy_compare, deploy_signed
from .arena import LabError
from .bundle import require
from .deploy_compare import Once
from .ledger import snapshot
from .report import publish
from .sources import client_paths

NONE = "none"


def digest(value, *, inactive=False):
    if inactive and value == NONE:
        return value
    require(re.fullmatch(r"[0-9a-f]{64}", value), "Supply the complete lowercase archive SHA-256.")
    return value


def private(info):
    require(
        stat.S_ISDIR(info.st_mode)
        and stat.S_IMODE(info.st_mode) == 0o700
        and info.st_uid == os.geteuid(),
        "Expected a private directory owned by the current user with mode 0700.",
    )


def sync_directory(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def locked(root, *, create=False, write=False):
    """Cooperate only with other deploy commands in a trusted local parent."""
    fresh = False
    if create:
        try:
            root.mkdir(mode=0o700)
            fresh = True
        except FileExistsError:
            pass
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        private(os.fstat(fd))
        try:
            fcntl.flock(fd, (fcntl.LOCK_EX if write else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise LabError("Another deployment operation holds this directory. Recheck status.") from exc
        require(os.path.samestat(os.fstat(fd), root.lstat()))
        if fresh:
            (root / "versions").mkdir(mode=0o700)
            publish(root / "ACTIVE", NONE + "\n")
            sync_directory(root.parent)
        private((root / "versions").lstat())
        yield
        require(os.path.samestat(os.fstat(fd), root.lstat()))
    finally:
        os.close(fd)


def active(root):
    with snapshot(root / "ACTIVE") as state:
        info = os.fstat(state.fileno())
        require(
            stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1 and info.st_uid == os.geteuid(),
            "Expected a private regular ACTIVE file with mode 0600.",
        )
        raw = state.read(66)
        require(raw.endswith(b"\n"), "Invalid ACTIVE record.")
        return digest(raw[:-1].decode("ascii"), inactive=True)


def verify(root, pin):
    if pin == NONE:
        return {}
    # A rollback must still work when this checkout's inventory has moved on.
    # Derive the v1 allowlist from known names, never from an installed manifest.
    directory = root / "versions" / digest(pin)
    names = bundle.directory_tools(directory)
    clients = set()
    for name in names:
        clients.update(client_paths(name, probe=name == "pgduet" and os.path.lexists(directory / "lib")))
    paths = clients | {bundle.MANIFEST, "LICENSE", "SHA256SUMS"}
    with bundle.directory_bytes(directory, paths) as files:
        require(
            bundle.sha(bundle.encode(files)) == pin, "Installed bytes differ from the pinned archive."
        )
        return {key: bundle.sha(files[key]) for key in sorted(clients)}


def names(hashes):
    return sorted(key[4:] for key in hashes if key.startswith("bin/"))


def prepare(args):
    pin = digest(args.expect_sha256)
    tools = bundle.inventory(args.tool)
    hashes, _ = bundle.layout(tools)
    raw = bundle.read(args.input, bundle.MAX_ARCHIVE)
    require(bundle.sha(raw) == pin, "Unexpected bundle SHA-256.")
    files = bundle.decode(raw, hashes)
    return pin, files, hashes


def select(root, current, installed, args):
    require(digest(args.before, inactive=True) == current, "Active version changed. Review status again.")
    target = digest(args.to, inactive=True)
    proposed = verify(root, target)
    previous, following = set(names(installed)), set(names(proposed))
    removed = sorted(previous - following)
    added = sorted(following - previous)
    changed = sorted(key for key in installed.keys() & proposed.keys() if installed[key] != proposed[key])
    if args.apply:
        require(
            not removed or args.allow_remove, "Review removed tools and explicitly pass --allow-remove."
        )
        require(active(root) == current, "Active version changed. Review status again.")
        try:
            if current != target:
                publish(root / "ACTIVE", target + "\n", replace=True)
            require(active(root) == target)
            require(verify(root, target) == proposed)
        except (OSError, LabError, ValueError) as exc:
            raise LabError(f"Switch unconfirmed. Check deploy status before any retry. {exc}") from exc
    selected = proposed if args.apply else installed
    return dict(
        previous=current,
        target=target,
        added=added,
        removed=removed,
        applied=args.apply,
        active=target if args.apply else current,
        added_files=sorted(proposed.keys() - installed.keys()),
        removed_files=sorted(installed.keys() - proposed.keys()),
        changed_files=changed,
        tools=names(selected),
        file_sha256=selected,
    )


def options(sub):
    parser = sub.add_parser("deploy", help="stage, select, roll back or compare client tools")
    commands = parser.add_subparsers(dest="operation", required=True)
    deploy_compare.options(commands)
    deploy_signed.options(commands)
    stage = commands.add_parser(
        "stage", help="verify a new archive and keep its bytes inactive", allow_abbrev=False
    )
    status = commands.add_parser("status", help="verify and show the active clients", allow_abbrev=False)
    switch = commands.add_parser(
        "switch", help="preview a switch, including rollback", allow_abbrev=False
    )
    path = commands.add_parser(
        "path", help="print the verified active directory for a specific pin", allow_abbrev=False
    )
    for cmd in (stage, status, switch, path):
        cmd.add_argument(
            "--root",
            action=Once,
            required=True,
            type=Path,
            help="deployment directory in a trusted local parent",
        )
        if cmd is not path:
            cmd.add_argument("--json", action="store_true", help="print a machine-readable result")
        if cmd in (stage, path):
            cmd.add_argument(
                "--expect-sha256",
                action=Once,
                required=True,
                help="independently approved archive digest",
            )
    stage.add_argument("input", type=Path, help="canonical client tar archive")
    stage.add_argument(
        "--tool",
        choices=sorted(catalog.FIELDS),
        action="append",
        help="exact subset (repeat for each tool, default all)",
    )
    switch.add_argument(
        "--from",
        dest="before",
        action=Once,
        required=True,
        metavar="CURRENT",
        help="current digest or none",
    )
    switch.add_argument("--to", action=Once, required=True, help="staged digest, or none to deactivate")
    switch.add_argument("--apply", action="store_true", help="change ACTIVE after verification")
    switch.add_argument(
        "--allow-remove", action="store_true", help="approve tools leaving the active selection"
    )


def command(args):
    op = args.operation
    if op == "compare":
        return deploy_compare.command(args)
    if op == "compare-signed":
        return deploy_compare.command(args, deploy_signed.compare)
    root = args.root.absolute()
    require(str(root).isprintable(), "Choose a printable deployment path.")
    applying = op == "switch" and args.apply
    if applying:
        require(
            sys.stdout is not None and not getattr(sys.stdout, "closed", False),
            "Switch needs standard output. Check the output destination and review the preview.",
        )
    if op == "stage":
        pin, files, hashes = prepare(args)
    with locked(root, create=op == "stage", write=op in ("stage", "switch")):
        if op == "capture":
            started = int(time.time())
        current = active(root)
        if op == "path":
            require(current == digest(args.expect_sha256), "The approved version is not active.")
        installed = verify(root, current)
        result = dict(schema=1, active=current, tools=names(installed), file_sha256=installed)
        if op == "stage":
            folder = root / "versions" / pin
            if not os.path.lexists(folder):
                bundle.stage(folder, files, hashes, pin)
            result.update(staged=pin, staged_tools=names(verify(root, pin)))
        elif op == "switch":
            result.update(select(root, current, installed, args))
        require(active(root) == result["active"], "Active version changed. Review status again.")
    if op == "path":
        print(root / "versions" / current)
    elif op == "capture":
        print(json.dumps(deploy_signed.observation(args, result, started), sort_keys=True))
    elif applying:
        try:
            display(args, result)
            sys.stdout.flush()
        except (OSError, ValueError) as exc:
            # The lock is released. A failed receipt must never reverse or repeat a switch.
            if sys.stdout is sys.__stdout__:
                # Avoid another flush of the broken stream during interpreter shutdown.
                with suppress(OSError, ValueError):
                    sys.stdout.close()
            raise LabError(
                "Switch output failed. The active version may already have changed. "
                "Check deploy status and deploy path --expect-sha256 before any retry."
            ) from exc
    else:
        display(args, result)
    return 0


def display(args, result):
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        if args.operation == "stage":
            print("Staged", result["staged"], ", ".join(result["staged_tools"]))
        if args.operation == "switch":
            print("Applied" if args.apply else "Preview", result["previous"], "->", result["target"])
            print("Added", ", ".join(result["added"]) or "-")
            print("Added files", ", ".join(result["added_files"]) or "-")
            print("Removed files", ", ".join(result["removed_files"]) or "-")
            print("Changed files", ", ".join(result["changed_files"]) or "-")
            print("Removed", ", ".join(result["removed"]) or "-")
        print("Active", result["active"])
        print("Tools", ", ".join(result["tools"]) or "-")
