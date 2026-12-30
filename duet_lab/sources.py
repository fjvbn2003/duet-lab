"""Fetch only the first-party files named in the local lockfile."""

import hashlib
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from .arena import LabError
from .protocol import TOOLS, parse_json

RETRY_AFTER = (1, 3, 9)  # seconds before the second, third and fourth try


def client_paths(tool, *, probe=False):
    """The PostgreSQL probe ships separately from the CLI in newer kits."""
    paths = {"bin/" + tool}
    if tool == "pgduet":
        paths.add("sql/pgduet.sql")
        if probe:
            paths.add("lib/serve.py")
    return paths


def check_files(record, local=False):
    try:
        tool = record["tool"]
        paths = client_paths(tool, probe="lib/serve.py" in record["files"])
        if tool not in TOOLS.values() or set(record["files"]) != paths:
            raise ValueError
        if not local and (
            not re.fullmatch("[0-9a-f]{40}", record["commit"])
            or any(not re.fullmatch("[0-9a-f]{64}", value) for value in record["files"].values())
        ):
            raise ValueError
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise LabError("Invalid source pins or file paths.") from exc


def read_pins(path):
    pins = parse_json(path.read_text(encoding="utf-8"))
    try:
        if not isinstance(pins, dict) or set(pins) != set(TOOLS):
            raise ValueError
        for engine, record in pins.items():
            check_files(record)
            if record["tool"] != TOOLS[engine] or set(record) != {
                "tool",
                "commit",
                "files",
                "tag",
                "image",
            }:
                raise ValueError
            image = re.fullmatch("([a-z0-9][a-z0-9./_-]{0,255})@sha256:[a-f0-9]{64}", record["image"])
            if not image or not re.fullmatch(re.escape(image[1]) + ":[a-zA-Z0-9._-]+", record["tag"]):
                raise ValueError
        return pins
    except (KeyError, TypeError, ValueError) as exc:
        raise LabError("Invalid engines.lock.json. Check the image and source pins.") from exc


def fetch(url):
    """One download. A busy or unreachable server gets three more tries, a missing file does not."""
    for wait in (*RETRY_AFTER, None):
        try:
            with urlopen(url, timeout=30) as reply:
                data = reply.read(1024 * 1024 + 1)
            break
        except HTTPError as exc:
            # urlopen raised before entering the context. Some errors have no response.
            if exc.fp is not None:
                exc.close()
            cause, why, again = exc, f"HTTP {exc.code}", exc.code == 429 or exc.code >= 500
        except (URLError, OSError) as exc:
            cause, why, again = exc, "no connection", True
        if wait is None or not again:
            raise LabError(f"Could not download the pinned source from GitHub ({why}).") from cause
        time.sleep(wait)
    if len(data) > 1024 * 1024:
        raise LabError("Source exceeds the 1 MiB limit.")
    return data


def load_source(record, dest, source=None, *, bundled=None):
    if bundled is not None and source is not None:
        raise LabError("Choose only one source of client files.")
    check_files(record, local=source is not None)
    tool = record["tool"]
    executable = "bin/" + tool
    files = {}
    for path, expected in record["files"].items():
        if source is not None:
            data = (Path(source) / tool / path).read_bytes()
        else:
            if bundled is not None:
                data = bundled.get(path)
            else:
                data = fetch(
                    "https://raw.githubusercontent.com/fjvbn2003/%s/%s/%s"
                    % (tool, record["commit"], path)
                )
            if not isinstance(data, bytes) or hashlib.sha256(data).hexdigest() != expected:
                raise LabError("%s digest mismatch. Check your checkout and network." % path)
        files[path] = data
    for path, data in files.items():
        target = dest / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(data)
        target.chmod(0o700 if path == executable else 0o600)
    return dest / executable
