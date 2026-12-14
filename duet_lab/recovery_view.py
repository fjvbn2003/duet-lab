"""Validate the fixed four-event experiment before saving or displaying a recording."""

import json
import re
from datetime import datetime

from .arena import LabError
from .protocol import TOOLS
from .restore import MAX_BYTES


def require(condition):
    if not condition:
        raise ValueError


def count(value, limit):
    return type(value) is int and 0 < value <= limit


def inventory(total):
    return dict(records=total, missing=4 - total, extra=0, changed=0)


def exact(actual, expected):
    # Compare types as well. False, 0.0 and 0 have different meanings on the wire.
    return json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(expected, sort_keys=True)


def validate_drill(item):
    require(
        isinstance(item, dict)
        and set(item)
        == {
            "engine",
            "observed_at",
            "source",
            "image",
            "duration_ms",
            "verified",
            "acknowledged",
            "partitioned",
            "reconnected",
            "restores",
        }
    )
    engine = item["engine"]
    require(engine in TOOLS and item["verified"] is True and exact(item["acknowledged"], 4))
    require(re.fullmatch("[0-9a-f]{40}", item["source"]))
    require(re.fullmatch("[a-z0-9][a-z0-9./_-]{0,255}@sha256:[0-9a-f]{64}", item["image"]))
    require(
        len(item["observed_at"]) <= 48
        and datetime.fromisoformat(item["observed_at"]).utcoffset() is not None
    )
    require(count(item["duration_ms"], 2**53 - 1))
    for phase, missing in (("partitioned", 2), ("reconnected", 0)):
        wanted = dict(
            schema=1,
            pair=engine,
            window=phase,
            acknowledged=4,
            exceptions=missing,
            nodes_disagree=missing,
            matched=missing == 0,
            a=inventory(4),
            b=inventory(4 - missing),
        )
        require(exact(item[phase], wanted))

    copies = item["restores"]
    require(isinstance(copies, list) and len(copies) == 2)
    for total, checkpoint in zip((2, 4), copies):
        require(isinstance(checkpoint, dict))
        require(count(checkpoint.get("bytes"), MAX_BYTES))
        require(count(checkpoint.get("restore_ms"), item["duration_ms"]))
        require(re.fullmatch("[a-f0-9]{64}", checkpoint["sha256"]))
        observed = {k: v for k, v in checkpoint.items() if k not in ("bytes", "restore_ms", "sha256")}
        require(exact(observed, dict(after=total, **inventory(total))))
    require(copies[0]["sha256"] != copies[1]["sha256"])
    require(sum(r["restore_ms"] for r in copies) <= item["duration_ms"])


def validate_drills(data):
    try:
        require(isinstance(data, dict) and set(data) == {"schema", "docker", "drills"})
        require(type(data["schema"]) is int and data["schema"] == 1)
        require(re.fullmatch(r"[0-9][0-9a-zA-Z._+~-]{0,95}", data["docker"]))
        require(isinstance(data["drills"], list) and 1 <= len(data["drills"]) <= len(TOOLS))
        engines = set()
        for item in data["drills"]:
            validate_drill(item)
            require(item["engine"] not in engines)
            engines.add(item["engine"])
    except (TypeError, ValueError, KeyError, OverflowError) as exc:
        raise LabError("Invalid or incomplete restore recording.") from exc
