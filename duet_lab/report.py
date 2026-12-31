"""Validate the evidence and write a portable, self-contained HTML replay."""

import json
import os
import re
import stat
import tempfile
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path

from . import readings
from .arena import LabError
from .portable import prepare
from .protocol import TOOLS, parse_json, validate_check

ROOT = Path(__file__).resolve().parents[1]


def read_recording(path):
    """Read a snapshot of a regular file, even if its length changes during the read."""
    limit = 1024 * 1024
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise LabError("Choose a regular recording file no larger than 1 MiB.")
        with os.fdopen(fd, "rb", closefd=False) as fp:
            payload = fp.read(limit + 1)
    finally:
        os.close(fd)
    if len(payload) > limit:
        raise LabError("Recording exceeds the 1 MiB limit.")
    return parse_json(payload.decode("utf-8"))


def validate(data):
    try:
        if (
            not isinstance(data, dict)
            or set(data) != {"schema", "docker", "runs"}
            or type(data["schema"]) is not int
            or data["schema"] != 1
            or not isinstance(data["docker"], str)
            or not 1 <= len(data["docker"]) <= 128
            or not isinstance(data["runs"], list)
            or not data["runs"]
        ):
            raise ValueError
        seen = set()
        for trial in data["runs"]:
            if not isinstance(trial, dict) or set(trial) != {
                "engine",
                "verified",
                "steps",
                "observed_at",
                "source",
                "image",
                "duration_ms",
            }:
                raise ValueError
            engine = trial["engine"]
            if (
                engine in seen
                or engine not in TOOLS
                or trial["verified"] is not True
                or not isinstance(trial["steps"], list)
                or len(trial["steps"]) != 3
                or type(trial["duration_ms"]) is not int
                or not 0 <= trial["duration_ms"] < 2**53
                or datetime.fromisoformat(trial["observed_at"]).utcoffset() is None
                or not re.fullmatch("local|[a-f0-9]{40}", trial["source"])
                or not re.fullmatch("[a-z0-9][a-z0-9./_-]{0,255}@sha256:[a-f0-9]{64}", trial["image"])
            ):
                raise ValueError
            seen.add(engine)
            elapsed = 0
            for step, expected in zip(
                trial["steps"],
                (("connected", "v1", "v1"), ("partitioned", "v2", "v1"), ("reconnected", "v2", "v2")),
            ):
                if not isinstance(step, dict) or set(step) != {"phase", "a", "b", "elapsed_ms", "check"}:
                    raise ValueError
                if (step["phase"], step["a"], step["b"]) != expected:
                    raise ValueError
                if (
                    type(step["elapsed_ms"]) is not int
                    or not elapsed <= step["elapsed_ms"] <= trial["duration_ms"]
                ):
                    raise ValueError
                elapsed = step["elapsed_ms"]
                check = validate_check(TOOLS[engine], int(step["a"] != step["b"]), step["check"])
                # The replay shows A and B. It must not hide a third voter.
                if len(check["nodes"]) != 2:
                    raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise LabError("Invalid or incomplete recording.") from exc


def render(data):
    if isinstance(data, dict) and "drills" in data:
        from .recovery_view import validate_drills

        validate_drills(data)
        name = "recovery.html"
    else:
        validate(data)
        name = "replay.html"
    template = (ROOT / "duet_lab" / name).read_text(encoding="utf-8")
    page = prepare(readings.assemble(template), portable_links=True)
    page = page.replace("@@READINGS@@", readings.sheet(data))
    return page.replace("@@RECORDING@@", json.dumps(data, allow_nan=False).replace("<", "\\u003c"))


def publish(path, text, replace=False, mode=0o600):
    with atomic_output(path, replace, mode) as f:
        f.write(text)


@contextmanager
def atomic_output(path, replace=False, mode=0o600, *, binary=False):
    """Publish even a large stream only after its producer exits successfully."""
    path = Path(path)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb" if binary else "w", encoding=None if binary else "utf-8") as f:
            yield f
            f.flush()
            os.fchmod(f.fileno(), mode)
            os.fsync(f.fileno())
        if replace:
            os.replace(name, path)
            name = None
        else:
            try:
                os.link(name, path)
            except FileExistsError as exc:
                raise LabError("Output already exists at %s. Choose a new path." % path) from exc
    finally:
        if name is not None:
            # A rename may have landed even if the caller lost its result.
            with suppress(FileNotFoundError):
                os.unlink(name)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
