"""A one-file SQLite exercise for a reader without a terminal or a service."""

import base64
import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Optional

from ..shift.evidence import ARCHIVE, TRIAL_SHA256, installation
from ..sources import ROOT, SITE, require

HERE = Path(__file__).resolve().parent
CLIPS = ROOT / "docs/clips"
MANIFEST = HERE.parent / "interrupted.json"
STOPS = ROOT / "examples/sqlite-stop.json"


@dataclass(frozen=True)
class Copy:
    orders: list
    receipt: bool
    restored: Optional[list]

    @property
    def answer(self):
        if self.restored is None:
            return "refused"
        require(
            self.restored in ([42], [42, 43]) and all(type(row) is int for row in self.restored),
            "Check the order numbers before adding a new answer.",
        )
        return "one" if self.restored == [42] else "both"


def verified(content, digest):
    require(sha256(content).hexdigest() == digest, "Recheck the SQLite case against the archived bytes.")
    return content


def compare(pair, interruptions):
    """Use the first transfer between VMs and two separate interruption trials."""
    _, trial = installation(pair)
    stops = interruptions["stops"]
    require(
        len(stops) == 3 and trial["restored"][0] == [42] and pair["restores"][0]["missing"] == [43]
        and pair["restores"][0]["mismatch_refused"] is True
        and pair["restores"][0]["sender"] == "RC2" and pair["restores"][0]["receiver"] == "candidate",
        "The first restore or the number of interruption trials changed.",
    )
    expected = [dict(stage, same_file=False, work_image=None) for stage in stops]
    require(
        interruptions["schema"] == 2 and interruptions["runs"] == 180
        and [item["result"] for item in interruptions["clients"]] == ["stops", "stops", "cleaned"]
        and json.dumps(interruptions["cleaned"], sort_keys=True) == json.dumps(expected, sort_keys=True),
        "Recheck which files remained and whether restoring them produced the same orders.",
    )
    first = trial["restored"][0]
    require(
        all(type(order) is int for order in first + trial["acknowledged"]),
        "Order numbers must be integers.",
    )
    copies = [Copy(first, True, first)]
    require(stops[0]["orders"] is None and stops[0]["restored"] is None, "The pre-publication stop changed.")
    for row, complete in zip(stops[1:], [False, True]):
        require(
            row["orders"] == row["work_image"] == trial["acknowledged"] == [42, 43]
            and row["same_file"] is True and row["receipt"] is complete
            and row["check"] == ("healthy" if complete else "receipt_invalid")
            and all(type(row[key]) is int for key in ("restore", "verify"))
            and all(type(value) is int for key in ("orders", "work_image", "restored") for value in (row[key] or []))
            and row["verify"] == row["restore"] == int(not complete)
            and row["restored"] == ([42, 43] if complete else None),
            "Compare the receipt, the exit codes and the restored rows before revising the answer key.",
        )
        copies.append(Copy(row["orders"], row["receipt"], row["restored"]))
    return copies


def observations():
    stops = verified(STOPS.read_bytes(), json.loads(MANIFEST.read_bytes())["source"])
    data = json.loads(stops)
    clients = data["clients"]
    require(
        all(
            re.fullmatch("[0-9a-f]{40}", client["commit"]) and re.fullmatch("[0-9a-f]{64}", client["sha256"])
            and type(client["bytes"]) is int and 0 < client["bytes"] <= 1 << 20
            for client in clients
        ) and len({client["sha256"] for client in clients}) == 3,
        "Review the exact clients before publishing the file checker.",
    )
    return data


def records():
    pair = verified(ARCHIVE.read_bytes(), TRIAL_SHA256)
    return compare(json.loads(pair), observations())


def media(lang, extension):
    digest = json.loads(MANIFEST.read_bytes())[lang][extension]
    body = verified((CLIPS / f"backup.{lang}.{extension}").read_bytes(), digest)
    mime = {"mp4": "video/mp4", "vtt": "text/vtt"}[extension]
    return f"data:{mime};base64," + base64.b64encode(body).decode("ascii")


def render():
    from ..sources import ICON_LINK, policy
    from .page import language

    rows = records()
    clients = observations()["clients"]
    pages = "".join(language(lang, rows, media, clients) for lang in ("ko", "en"))
    css = (HERE / "paper.css").read_text(encoding="utf-8").strip()
    js = "\n".join((HERE / name).read_text(encoding="utf-8").strip() for name in ("turn.js", "identify.js"))
    rules = policy(js, css) + "; media-src data:"
    return f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{rules}">
{ICON_LINK}
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<link rel="canonical" href="{SITE}backup.html">
<meta property="og:title" content="43번도 돌아올까요? · Will order 43 come back?">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE}backup.html">
<meta property="og:description" content="SQLite 사본 세 개에서 주문 43번을 찾아보세요. Compare three copies of a SQLite database after a late order and two interrupted transfers.">
<meta property="og:image" content="{SITE}backup.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Three SQLite copies. One holds order 42, two hold 42 and 43. Only the middle copy lacks a receipt.">
<meta name="twitter:card" content="summary_large_image">
<title>43번도 돌아올까요? · Will order 43 come back? · Duet Lab</title>
<meta name="description" content="Three SQLite copies, two orders. Predict which rows come back after an interrupted transfer. SQLite 사본 세 개에서 주문 43번을 찾습니다.">
<style>{css}</style>
</head>
<body><main>{pages}</main><script>{js}</script></body>
</html>
'''
