"""Render the two firing states from the local Prometheus comparison."""

from datetime import datetime, timezone
from html import escape

from duet_lab.arena import LabError
from duet_lab.protocol import parse_json
from duet_lab.recovery_view import exact

from .sources import ROOT, require


def seconds(value):
    stamp = datetime.fromisoformat(value)
    require(stamp.tzinfo == timezone.utc, "Use UTC for both Prometheus processes.")
    return stamp.timestamp()


def elapsed(data):
    """The two columns are different processes. The two rows are different targets."""
    try:
        snapshots = data["snapshots"]
        drop, restore = map(seconds, data["change_utc"])
        require(
            data["source"] == "synthetic" and data["prometheus"] == "3.5.0"
            and data["hosts"] == ["duet-a.example:9100", "duet-b.example:9100"]
            and data["evaluation_seconds"] == 60 and data["for_seconds"] == 120
            and len(snapshots) == 5,
            "Review the captions for this experiment.",
        )
        times = [seconds(row["observed_utc"]) for row in snapshots]
        require(
            times[0] < drop < times[1] < times[2] < restore < times[3] < times[4],
            "The filter changes must precede the observations.",
        )
        for i, row in enumerate(snapshots):
            stage = ("normal", "drop", "drop", "recover", "recover")[i]
            state = "pending" if i % 2 else "firing"
            gap = [["DuetSampleIncomplete", side, state] for side in "ab"]
            fault = [["DuetReplicationDegraded", "b", state]]
            alerts = {"normal": [[], []], "drop": [[], gap], "recover": [fault, fault]}
            require(
                row["stage"] == stage and row["alerts"] == alerts[stage]
                and set(row["targets"]) == {"a", "b"},
                "Check both sets of alert labels and states.",
            )
            for side, record in row["targets"].items():
                stamps = record["duet_sample_timestamp_seconds"]
                require(
                    isinstance(stamps, list) and len(stamps) == 2 and all(
                        type(n) is int and 0 <= times[i] - n <= 6 for n in stamps
                    ),
                    "The two samples must be current.",
                )
                expected = dict(
                    up=1, node_textfile_scrape_error=0, duet_expected=1, duet_watch_target=1,
                    duet_sample_timestamp_seconds=stamps,
                    duet_collector_success=None if stage == "drop" and side == "b" else 1,
                    duet_healthy=None if stage == "drop" and side == "a" else int(stage == "normal" or side == "a"),
                )
                require(exact(record, expected), "Check status flags against the original scrape.")
        return round(times[2] - drop), round(times[4] - restore)
    except (IndexError, TypeError, KeyError) as exc:
        raise ValueError("Incomplete metric comparison.") from exc


def diagram(lang):
    require(lang in ("en", "ko"), "Unknown language for the metric comparison.")
    try:
        data = parse_json((ROOT / "examples/metric-gap.json").read_bytes())
    except LabError as exc:
        raise ValueError("Invalid Prometheus comparison.") from exc
    delays = elapsed(data)

    def t(ko, en):
        return ko if lang == "ko" else en

    title = t("두 노드가 응답해도 지표가 빠질 수 있습니다", "Both scrapes worked. Two values were missing.")
    description = t(
        "A에서 상태, B에서 수집 성공 값이 빠져 두 곳에 경보가 떴습니다. 필터를 해제하자 B만 복제 이상이었습니다.",
        "A lost its health flag. B lost its collector flag. Both raised an alert. After restoring the flags only B reported degraded replication.",
    )
    ink, quiet, rule = "#142c40", "#435b66", "#b9c7c4"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xml:lang="{lang}" width="800" height="498" viewBox="0 0 800 498" '
        'role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>',
        '<rect width="800" height="498" fill="#fcfbf6"/>',
        '<g font-family="system-ui, sans-serif">',
    ]

    def text(x, y, label, size=18, color=ink, anchor="start", bold=500):
        out.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{bold}">{escape(str(label))}</text>'
        )

    text(25, 42, title, 27, bold=730)
    text(26, 75, "Prometheus 3.5.0    ·    up = 1", 17, quiet)
    text(774, 75, t("점선은 지표가 빠진 자리입니다.", "Dashes mark missing values."), 17, quiet, "end")
    for i, delay in enumerate(delays):
        sample = data["snapshots"][2 + i * 2]
        y = 95 + 174 * i
        out.append(f'<g data-elapsed="{delay}"><rect x="24" y="{y}" width="752" height="42" fill="{ink}"/>')
        phase = t("필터 적용", "Filter on") if not i else t("필터 해제", "Filter off")
        text(40, y + 28, phase + t(f" 후 {delay}초", f"  +{delay} s"), 18, "white", bold=680)
        text(760, y + 28, sample["alerts"][1][0][0], 18, "white", "end", 650)
        for x, label in [(65, t("노드", "Node")), (247, "duet_collector_success"),
                         (470, "duet_healthy"), (680, t("경보", "Alert"))]:
            text(x, y + 69, label, 16, quiet, "middle", 600)
        for j, side in enumerate("ab"):
            cy = y + 94 + j * 39
            out.append(f'<path d="M24 {cy - 17}H776" stroke="{rule}"/>')
            text(65, cy + 8, side.upper(), 19, anchor="middle", bold=720)
            for x, key in [(247, "duet_collector_success"), (470, "duet_healthy")]:
                val = sample["targets"][side][key]
                if val is None:
                    out.append(f'<rect x="{x-31}" y="{cy-11}" width="62" height="26" rx="3" '
                               'fill="#fbede4" stroke="#97412f" stroke-dasharray="4 3"/>')
                text(x, cy + 8, "—" if val is None else val, 19, ink, "middle", 660)
            firing = any(item[1] == side for item in sample["alerts"][1])
            text(680, cy + 8, t("발동", "Firing") if firing else t("없음", "None"), 18,
                 "#91372a" if firing else quiet, "middle", 690)
        out.append("</g>")
    out.append(f'<path stroke="{rule}" d="M24 431H776"/>')
    text(25, 460, t("B의 상태 0은 수집 성공을 확인한 뒤에만 복제 이상으로 해석합니다.",
                    "B reported 0. Interpret it only after the collector reports success."), 17, bold=620)
    text(25, 484, t("모의 대상 두 곳의 경보를 처음 확인할 때까지 걸린 시간입니다. 알림 전달 시간은 제외했습니다.",
                    "Times show when we first saw the alerts fire on synthetic targets. Delivery was not measured."),
         15, quiet)
    return "\n".join(out + ["</g>", "</svg>", ""])
