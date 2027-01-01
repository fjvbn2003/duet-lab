"""Select reviewed clients without reassigning historical observations to newer code."""

import hashlib
import os
import re
import stat
from contextlib import ExitStack

from . import catalog
from .arena import LabError
from .report import ROOT, read_recording
from .sources import client_paths, read_pins

LOCK = ROOT / "clients.lock.json"
TRIALS = ROOT / "examples" / "client-trials.json"


def validate(locks, rows, *, current=True):
    catalog.validate_trials(rows)
    try:
        if not isinstance(locks, dict) or set(locks) != set(catalog.FIELDS):
            raise ValueError
        for name, pin in locks.items():
            row = rows[name]
            if set(pin) != {"commit", "files", "reports"} or pin["commit"] != row["commit"]:
                raise ValueError
            files = client_paths(name, probe=current)
            reports = set(catalog.report_paths(name, current=current))
            for key, paths in (("files", files), ("reports", reports)):
                entries = pin[key]
                if not isinstance(entries, dict) or set(entries) != paths:
                    raise ValueError
                if not all(re.fullmatch("[a-f0-9]{64}", value) for value in entries.values()):
                    raise ValueError
            if pin["files"]["bin/" + name] != row["source_sha256"]:
                raise ValueError
    except (TypeError, KeyError, ValueError) as exc:
        raise LabError(
            "Invalid client selection. Check clients.lock.json and client-trials.json."
        ) from exc


def selection():
    try:
        locks, rows = read_recording(LOCK), read_recording(TRIALS)
    except (OSError, UnicodeError) as exc:
        raise LabError("Cannot read the approved client selection.") from exc
    validate(locks, rows)
    return locks, rows


def verify_tree(name, lock, row, read):
    """At packaging time, recompute each result from the actual Git blobs in the ZIP."""
    expected = {**lock["files"], **lock["reports"]}

    def checked(path):
        if path not in expected:
            raise LabError("Unreviewed path in client evidence.")
        data = read(path)
        if hashlib.sha256(data).hexdigest() != expected[path]:
            raise LabError(f"Unexpected contents for {name}/{path}.")
        return data

    actual = catalog.evidence(name, lock["commit"], checked, current=True)
    if actual != (row, lock["files"], lock["reports"]):
        raise LabError(f"Client evidence differs from the reviewed selection for {name}.")


def read_member(root, name, path):
    """Read one bounded file below a user-selected kit. Only lockfile paths reach this function."""
    limit = 1024 * 1024
    flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
    parts = path.split("/")
    with ExitStack() as opened:
        folder = None
        for part in (root, name, *parts[:-1]):
            folder = os.open(part, flags | os.O_DIRECTORY, dir_fd=folder)
            opened.callback(os.close, folder)
        fd = os.open(parts[-1], flags, dir_fd=folder)
        opened.callback(os.close, fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise LabError("Expected a regular evidence file.")
        with os.fdopen(fd, "rb", closefd=False) as source:
            data = source.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise LabError("Client evidence is empty or larger than 1 MiB.")
    return data


def archived_trial(root, name, manifest, *, selected=None):
    locks, records = selection() if selected is None else selected
    lock, row = locks[name], records[name]
    if driver(lock) != manifest["tools"][name]:
        raise LabError("The verified client archive and the approved trial differ.")
    verify_tree(name, lock, row, lambda path: read_member(root, name, path))
    return {**lock, "guests": row["guests"], "observed_at": row["observed_at"]}


def driver(lock):
    return {"commit": lock["commit"], "files": lock["files"]}


def rc2_selection():
    """Read only inputs for the RC2 measurements, never a fallback for this kit."""
    directory = ROOT / "examples" / "rc2"
    try:
        locks = read_recording(directory / "clients.lock.json")
        rows = read_recording(directory / "client-trials.json")
    except (OSError, UnicodeError) as exc:
        raise LabError("Cannot read the archived RC2 inputs.") from exc
    validate(locks, rows, current=False)
    return locks


def with_images(locks):
    engines = read_pins(ROOT / "engines.lock.json")
    return {name: {**pin, **driver(locks[pin["tool"]])} for name, pin in engines.items()}


def live_pins():
    """Combine unchanged service images with the drivers selected for this build."""
    locks, _ = selection()
    return with_images(locks)


def measurement_pins(schema):
    """A comparison uses one complete set of inputs. Never mix old and new drivers."""
    if type(schema) is int:
        if schema == 1:
            return read_pins(ROOT / "engines.lock.json")
        if schema == 2:
            return with_images(rc2_selection())
        if schema == 3:
            return live_pins()
    raise LabError("Unknown comparison schema.")
