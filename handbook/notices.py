"""Build the alert story from receipt times, independent of the evaluation clock."""

import hashlib
from html import escape

from duet_lab.arena import LabError
from duet_lab.protocol import parse_json
from duet_lab.recovery_view import exact

from .metric_gap import seconds
from .role_flags import BLUE, FONT, GREY, INK, MISMATCH, REVERSED, RUST, UNKNOWN, text
from .sources import ROOT, require

REVIEW = "DuetPairRoleReview"
OWNER = "duet-a.example:9100"
STEPS = {
    "normal": ([1, 0], None),
    "both-a": ([1, 1], MISMATCH),
    "b-missing": ([1, None], UNKNOWN),
    "reversed": ([0, 1], REVERSED),
    "restored": ([1, 0], None),
}
SETTING = {
    "schema": 1,
    "job": "duet-nodes",
    "tool": "valkeyduet",
    "pair": "west",
    "owner": OWNER,
    "prometheus": "3.5.0",
    "alertmanager": "0.35.1",
    "receiver": "loopback",
    "scrape_seconds": 2,
    "evaluate_seconds": 60,
    "group_wait_seconds": 1,
    "group_interval_seconds": 2,
    "group_by": ["alertname", "job", "tool", "pair"],
    "repeat_seconds": 3600,
    "send_resolved": True,
}


def _stream(run, review):
    """Check each transition and match each closing message to its opening."""
    files = ["pair.example.yml", "roles.example.yml"]
    if review:
        files.append("notice.example.yml")
    stages = [k for k in STEPS if k != "reversed" or review]
    rows = run["stages"]
    require(run["rule_files"] == sorted(files), "Wrong rules in the notification test.")
    require([row["stage"] for row in rows] == stages, "Keep both returns to normal.")
    started, receipts = {}, {}
    last = 0
    for row in rows:
        key = row["stage"]
        flags, reason = STEPS[key]
        require(
            exact(row["input"], flags) and exact(row["roles"], flags) and exact(row["up"], [1, 1]),
            "Check both targets and both role flags.",
        )
        expected = {reason} if reason else set()
        if reason and review:
            expected.add(REVIEW)
        first, end = seconds(row["changed"]), seconds(row["read_at"])
        require(last <= first <= end, "Overlapping observations.")
        arrivals = row["deliveries"]
        require(len(arrivals) == len(set(started) ^ expected), "Missing or repeated notification.")
        last = first
        for item in arrivals:
            name, state = item["alert"], item["state"]
            when = seconds(item["notified_at"])
            require(last <= when <= end, "Compare receiver times in order.")
            if state == "firing":
                require(name in expected - set(started) and "end" not in item, "Unexpected first message.")
                started[name] = item["start"]
                sent = seconds(item["start"])
            else:
                require(state == "resolved" and name not in expected, "Unexpected closing message.")
                require(started.pop(name) == item["start"], "Not the same notification.")
                sent = seconds(item["end"])
                require(sent >= seconds(item["start"]), "Inverted alert times.")
            require(sent <= when, "Check the clocks in the local trial.")
            receipts[name, state] = item["notified_at"]
            last = when
        require(set(started) == expected and row["firing"] == sorted(expected), "Check the open alerts.")
        last = end
    require(
        seconds(receipts[MISMATCH, "resolved"]) < seconds(receipts[UNKNOWN, "firing"]),
        "Check the interval between notifications.",
    )
    return receipts


def readings(data):
    try:
        require(exact({k: data[k] for k in SETTING}, SETTING), "Unexpected receiver configuration.")
        paths = ("pair.example.yml", "roles.example.yml", "notice.example.yml")
        expected = {p: hashlib.sha256((ROOT / "monitoring" / p).read_bytes()).hexdigest() for p in paths}
        require(data["rules"] == expected, "Recheck the alert demo when changing its rules.")
        return {key: _stream(data[key], key == "with_review") for key in ("diagnostics", "with_review")}
    except (KeyError, TypeError, AttributeError, IndexError, OverflowError) as exc:
        raise ValueError("Incomplete alert receipts.") from exc


def interval(data, run):
    receipts = readings(data)[run]
    return f'{seconds(receipts[UNKNOWN, "firing"]) - seconds(receipts[MISMATCH, "resolved"]):.1f}'


def trace():
    try:
        return parse_json((ROOT / "examples/role-notices.json").read_bytes())
    except LabError as exc:
        raise ValueError("Invalid alert receipts.") from exc


def clock(stamp):
    """UTC time as shown in the receipt list, rounded to a tenth of a second."""
    from datetime import datetime, timezone

    point = datetime.fromtimestamp(round(seconds(stamp), 1), timezone.utc)
    return point.strftime("%H:%M:%S.%f")[:10]


def poster(lang, *, inline=False, narrow=False):
    """A common time scale and two different marks for opening and closing."""
    require(lang in ("ko", "en"), "Choose a language for the notification chart.")
    ko = lang == "ko"
    data = trace()
    mail = readings(data)["with_review"]
    gap = interval(data, "with_review")
    start = seconds(mail[MISMATCH, "firing"])
    end = seconds(mail[REVIEW, "resolved"])

    width, height = (320, 294) if narrow else (704, 347)
    x0, x1 = (109, 301) if narrow else (156, 672)
    layout = "narrow" if narrow else "wide"

    def position(alert, status):
        ratio = (seconds(mail[alert, status]) - start) / (end - start)
        return round(x0 + (x1 - x0) * ratio, 1)

    left = position(MISMATCH, "resolved")
    right = position(UNKNOWN, "firing")
    title = f"두 알림 사이 {gap}초" if ko else f"{gap} s between notifications"
    description = (
        "불일치 알림이 해제되고 확인 불가 알림을 기다리는 동안에도 두 노드 검토 요청이 남아 있습니다."
        if ko else
        "Review stayed open after Mismatch closed, through the gap and the two later alerts."
    )
    rows = (
        (MISMATCH, "불일치" if ko else "Mismatch", RUST),
        (UNKNOWN, "확인 불가" if ko else "Unverified", RUST),
        (REVERSED, "위치 바뀜" if ko else "Reversed", RUST),
        (REVIEW, "검토 요청" if ko else "Review", BLUE),
    )
    top = 65 if narrow else 106
    bottom = top + 181
    pad = 12 if narrow else 24
    size = 15 if narrow else 18
    parts = [
        (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
         f'viewBox="0 0 {width} {height}" data-layout="{layout}" role="img" xml:lang="{lang}" '
         f'font-family="{FONT}">'),
        f'<title>{title}</title><desc>{description}</desc>',
        f'<rect width="{width}" height="{height}" fill="#fff"/>',
        text(pad, 26 if narrow else 43, title, 18 if narrow else 29, INK, 720, "start"),
    ]
    if not narrow:
        parts.extend([
            text(678, 42, "수신 시각 · UTC" if ko else "Received · UTC", 16, GREY, 600, "end"),
            '<path d="M24 64H680" stroke="#bacbd6"/>',
        ])
    parts.extend([
        f'<rect x="{left}" y="{top}" width="{right-left:.1f}" height="181" fill="#ffedc7"/>',
        f'<path d="M{left} {top-3}V{bottom}M{right} {top-3}V{bottom}" stroke="{RUST}" stroke-dasharray="3 4"/>',
        text(left - 3, top - 12, clock(mail[MISMATCH, "resolved"]), 14 if narrow else 16, INK, 600, "end"),
        text(right + 3, top - 12, clock(mail[UNKNOWN, "firing"]), 14 if narrow else 16, INK, 600, "start"),
        f'<path d="M{left} {top-18}H{right}" stroke="{RUST}" stroke-width="2"/>',
    ])
    for i, (key, label, color) in enumerate(rows):
        y = top + 26 + i * 45
        a, b = position(key, "firing"), position(key, "resolved")
        parts.extend([
            text(pad, y + 6, label, size, color, 690, "start"),
            f'<path d="M{x0} {y}H{x1}" stroke="#c0ced5"/>',
            f'<path d="M{a} {y}H{b}" stroke="{color}" stroke-width="7"/>',
            f'<circle cx="{a}" cy="{y}" r="7" fill="{color}"/>',
            f'<rect x="{b-6:g}" y="{y-6}" width="12" height="12" fill="white" stroke="{color}" stroke-width="3"/>',
        ])
        if inline:
            step = ("gap", "unknown", "reversed", "aligned")[i]
            x = b if key in (MISMATCH, REVIEW) else a
            parts.append(
                f'<circle data-at="{step}" cx="{x}" cy="{y}" r="13" fill="none" stroke="{INK}" stroke-width="2.5"/>'
            )
    y = height - 30
    box = 110 if narrow else 152
    corner = "UTC" if narrow else ("모의 입력 · Valkey" if ko else "Simulated inputs · Valkey")
    parts.extend([
        f'<circle cx="{pad+8}" cy="{y}" r="6" fill="{INK}"/>',
        text(pad + 24, y + 6, "발생" if ko else "Firing", 16, INK, 620, "start"),
        f'<rect x="{box}" y="{y-6}" width="12" height="12" fill="white" stroke="{INK}" stroke-width="2.5"/>',
        text(box + 24, y + 6, "해제" if ko else "Resolved", 16, INK, 620, "start"),
        text(width - pad - 2, y + 6, corner, 15, GREY, 590, "end"),
        "</svg>",
    ])
    return "\n".join(parts) + "\n"


def drill(lang):
    """Follow four messages. Show every answer on paper, including the flags."""
    ko = lang == "ko"

    def t(korean, english):
        return korean if ko else english

    messages = readings(trace())["with_review"]
    steps = [
        ("gap", MISMATCH, "resolved", "1 / –", t("해제", "Resolved"),
         t("B의 값이 사라져 불일치를 판단할 수 없습니다. 두 수집 주소는 모두 응답했습니다.",
           "Both targets answered. Without B’s flag, the two readings could no longer be compared.")),
        ("unknown", UNKNOWN, "firing", "1 / –", t("확인 불가", "Unknown"),
         t("B의 값은 여전히 비어 있습니다. 확인 불가 알림을 받을 때까지 검토 요청이 계속 열려 있었습니다.",
           "B’s flag was still missing. Review stayed open until this message arrived and beyond.")),
        ("reversed", REVERSED, "firing", "0 / 1", t("뒤바뀜", "Reversed"),
         t("값이 둘 다 돌아왔지만 위치가 바뀌었습니다. 두 수집 주소와 사전에 정한 주 서버를 대조하세요.",
           "Both flags returned, but on opposite targets. Check each address against the approved owner.")),
        ("aligned", REVIEW, "resolved", "1 / 0", t("다시 일치", "Aligned"),
         t("두 값이 처음과 같아졌습니다. 데이터가 맞는지, 기존 쓰기 경로를 막았는지는 따로 확인해야 합니다.",
           "The flags match the original pair again. Check the data and the old write path separately.")),
    ]
    controls, answers = [], []
    group = "notice-" + lang
    for i, (step, name, state, flags, label, note) in enumerate(steps):
        key = group + "-" + step
        time = clock(messages[name, state])
        checked = " checked" if i == 0 else ""
        controls.append(
            f'<input type="radio" name="{group}" value="{step}" id="{key}"{checked} '
            f'aria-describedby="{key}-answer"><label for="{key}">{label}</label>'
        )
        answers.append(
            f'<div data-receipt="{step}" id="{key}-answer">'
            f'<div class="readings"><span class="when">{label}</span><time>{time}</time> UTC'
            f'<strong>a / b &nbsp; {flags}</strong></div>'
            f'<div><samp>{name} · {state}</samp><p>{escape(note)}</p></div></div>'
        )
    question = t("알림을 받은 순간에 a와 b가 보낸 값", "Readings when each notification arrived")
    return (
        f'<fieldset class="notice-drill"><legend>{question}</legend>'
        + "".join(controls)
        + '<div class="outcomes">'
        + poster(lang, inline=True)
        + poster(lang, inline=True, narrow=True)
        + "".join(answers)
        + '</div></fieldset>'
    )
