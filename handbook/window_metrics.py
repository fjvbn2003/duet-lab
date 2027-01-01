"""Read the local Prometheus observations behind the half-order example."""

from datetime import datetime, timezone

from duet_lab.protocol import parse_json
from duet_lab.recovery_view import exact

from .metric_gap import seconds
from .sources import ROOT, require

INCOMPLETE = "DuetWindowAuditIncomplete"
EXCEPTIONS = "DuetWindowExceptions"


def timeline(data):
    """Return the evaluation times after checking both series, including the controls."""
    try:
        require(
            data["source"] == "synthetic"
            and data["prometheus"] == "3.5.0"
            and (data["scrape_seconds"], data["evaluation_seconds"], data["for_seconds"]) == (2, 60, 120),
            "Check the Prometheus setup.",
        )
        rows = data["inputs"]
        base = rows["real_ok"]
        stamp, end = base["sample"], base["expiry"]
        expected = {"inventory": 1, "success": 1, "count": 0, "extra": {}, "sample": stamp, "expiry": end}
        invalid = {
            "nan": {"count": "NaN"},
            "partial": {"count": "0.5"},
            "negative": {"count": -1, "inventory": None},
            "forever": {"expiry": "+Inf"},
            "foreign": {"expiry": rows["foreign"]["expiry"], "extra": {"zone": "south"}},
        }
        changes = dict(
            real_ok={},
            real_missing={"count": 1},
            real_failed={"success": 0, "count": None, "expiry": None},
            expired={"count": 1, "expiry": rows["expired"]["expiry"]},
            **invalid,
        )
        require(
            exact(rows, {k: dict(expected, **v) for k, v in changes.items()})
            and rows["expired"]["expiry"] < stamp < stamp + 180 < min(end, rows["foreign"]["expiry"]),
            "Review the two gauges and their labels for each test target.",
        )
        fresh = data["restored"]
        require(
            exact(
                fresh,
                {"success": 1, "count": 0, "extra": {}, "sample": fresh["sample"], "expiry": fresh["expiry"]},
            )
            and fresh["expiry"] > fresh["sample"] + 180,
            "Expected a new comparison.",
        )
        series = []
        for observer in ("before", "after"):
            times = []
            for index, row in enumerate(data["observations"][observer]):
                when = seconds(row["evaluated_utc"])
                require(
                    0 <= seconds(row["observed_utc"]) - when < 3
                    and row["up"] == len(rows)
                    and (not times or abs(when - times[-1] - 60) < 0.5),
                    "Check the collection and evaluation times.",
                )
                times.append(when)
                live = "firing" if index >= 2 else "pending"
                alerts = {
                    "expired": ["DuetWindowReviewExpired", "firing"],
                    "real_missing": [EXCEPTIONS, "firing"],
                    "real_failed": ["DuetCollectorFailed", live],
                }
                if observer == "before":
                    alerts["partial"] = [EXCEPTIONS, "firing"]
                else:
                    alerts.update({k: [INCOMPLETE, live] for k in invalid})
                require(
                    row["alerts"] == (alerts if index < 3 else {}),
                    "Check every alert before, during and after the two-minute hold.",
                )
            require(
                len(times) == 4
                and stamp <= times[0] < times[2] <= stamp + 180
                and times[2] < fresh["sample"] <= times[3],
                "The replacement must follow the firing state.",
            )
            series.append([datetime.fromtimestamp(t, timezone.utc).strftime("%H:%M:%S") for t in times])
        require(series[0] == series[1], "The two evaluation schedules differ.")
        return series[0]
    except (IndexError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Incomplete window observation.") from exc


def diagram(lang):
    require(lang in ("en", "ko"), "Choose English or Korean.")
    data = parse_json((ROOT / "examples/window-metrics.json").read_bytes())
    times = timeline(data)

    def say(ko, en):
        return ko if lang == "ko" else en

    title = say("예외가 0.5건이라면?", "Half an order?")
    desc = say(
        "예전 규칙은 0.5를 예외로 셌습니다. 새 규칙은 2분 뒤 잘못된 값을 알렸습니다. 새 표본을 받은 뒤 두 경보가 해제됐습니다.",
        "The earlier rule reported an exception. Two minutes later the revised rule flagged an invalid value. Both cleared with a new sample.",
    )
    missing = say("예외 발생", "Exception")
    pending = say("대기 중", "Pending")
    warning = say("값 확인", "Invalid value")
    resolved = say("해제", "Cleared")
    body = []
    for i, stamp in enumerate(times):
        old, new = (resolved, resolved) if i == 3 else (missing, pending if i < 2 else warning)
        value = data["inputs"]["partial"]["count"] if i < 3 else data["restored"]["count"]
        ink = "#126448" if i == 3 else "#922849"
        tone = "#126448" if i == 3 else "#184caa"
        shape = (
            '<path d="M404 0l6 6 12-14" fill="none" stroke-width="4"/>'
            if i == 3
            else '<rect x="405" y="-8" width="16" height="16"/>'
            if i == 2
            else '<circle cx="413" r="8" fill="#fff" stroke-width="3"/>'
        )
        body.append(f"""  <g transform="translate(0 {151 + 64 * i})">
    <path d="M22 -32H594" stroke="#c2d1dc"/>
    <text x="77" y="7" data-time="{i + 1}">{stamp}</text>
    <text x="189" y="7" font-weight="700">{value}</text>
    <text x="306" y="7" fill="{ink}">{old}</text>
    <g stroke="{tone}" fill="{tone}">{shape}</g>
    <text x="507" y="7" fill="{tone}" font-weight="700">{new}</text>
  </g>""")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title about" xml:lang="{lang}" viewBox="0 0 616 390" width="616" height="390">
<title id="title">{title}</title>
<desc id="about">{desc}</desc>
<rect width="616" height="390" fill="#fff"/>
<g text-anchor="middle" fill="#103052" font-size="20" font-family="system-ui, sans-serif">
  <text x="24" y="44" font-size="30" font-weight="700" text-anchor="start">{title}</text>
  <text x="590" y="42" font-size="17" text-anchor="end">2027-01-01 · UTC</text>
  <path d="M22 69H594V119H22Z" fill="#e7eff8"/>
  <text x="77" y="102">{say("평가 시각", "Time")}</text>
  <text x="189" y="102">{say("건수", "Count")}</text>
  <text x="306" y="102">0dbd058</text>
  <text x="504" y="102" font-weight="700">{say("수정한 규칙", "Revised")}</text>
  <path d="M413 151V279" stroke="#184caa" stroke-width="3"/>
{chr(10).join(body)}
  <path d="M22 375H594" stroke="#8198ae"/>
</g>
</svg>
'''
