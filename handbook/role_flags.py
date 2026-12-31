"""Trace a Valkey role reading back to the machine it came from."""

from html import escape

from duet_lab.arena import LabError
from duet_lab.protocol import parse_json
from duet_lab.recovery_view import exact

from .metric_gap import seconds
from .sources import ROOT, require

MISMATCH = "DuetPairRoleMismatch"
REVERSED = "DuetPairRoleReversed"
UNKNOWN = "DuetPairRoleUnverified"
BASE = "DuetReplicationDegraded"
# The two targets in Prometheus keep their labels throughout. The adapter
# changes which exporter supplies a response. Only the outage stops Valkey.
STEPS = {
    "normal": ("AB", [1, 0], None),
    "a_twice": ("AA", [1, 1], MISMATCH),
    "b_twice": ("BB", [0, 0], MISMATCH),
    "missing": ("AB", [1, None], UNKNOWN),
    "swapped": ("BA", [0, 1], REVERSED),
    "restored": ("AB", [1, 0], None),
    "outage": ("AB", [None, None], UNKNOWN),
    "restart": ("AB", [1, 0], None),
}


def readings(data):
    """Check the eight observations, including both returns to the baseline."""
    rows = {}
    try:
        require(
            data["collector"] == "v0.1.0-rc.2" and data["server_version"] == "9.2.2"
            and data["prometheus"] == "3.5.0" and data["node_exporter"] == "1.13.1"
            and exact([data["scrape_seconds"], data["evaluation_seconds"]], [2, 60])
            and exact([data["checks_per_host"], data["polls"]], [279, 278])
            and data["order_43"] == {
                "before": ["A", "B"], "during": ["B"], "after": ["A", "B"],
                "b_role": ["replica", "replica"],
            }
            and len(data["samples"]) == len(STEPS),
            "Review the scope of the Valkey role exercise.",
        )
        last = 0
        for name, row in zip(STEPS, data["samples"]):
            sources, flags, alert = STEPS[name]
            stopped = name == "outage"
            before = [BASE, BASE] if stopped else []
            after = sorted(before + ([alert] if alert else []))
            start, end = seconds(row["changed_utc"]), seconds(row["confirmed_utc"])
            require(
                row["scenario"] == name and row["targets"] == list(sources)
                and exact(row["flags"], flags) and exact(row["healthy"], [int(not stopped)] * 2)
                and row["before"] == before and row["after"] == after and last <= start < end,
                f"Check the observed signals and alerts for {name}.",
            )
            rows[name] = row
            last = end
    except (KeyError, TypeError, OverflowError, AttributeError) as exc:
        raise ValueError("Incomplete role observations.") from exc
    return rows


def trace(lang):
    require(lang in ("en", "ko"), "Unknown language for the role exercise.")
    try:
        return readings(parse_json((ROOT / "examples/role-flags.json").read_bytes()))
    except LabError as exc:
        raise ValueError("Invalid role observations.") from exc


FONT = "system-ui, 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif"
INK, GREY = "#142d43", "#465e6c"
BLUE, RUST = "#1857a0", "#93451c"


def text(x, y, label, size=16, color=INK, weight=600, align="middle"):
    return (f'<text x="{x}" y="{y}" text-anchor="{align}" fill="{color}" '
            f'font-size="{size}" font-weight="{weight}">{escape(str(label))}</text>')


def wiring(row, lang):
    """Left to right tracks the *response*. The network requests go the other way."""
    ko = lang == "ko"
    interrupted = row["scenario"] == "outage"
    parts = [
        text(40, 17, "서버" if ko else "Host", 15, GREY),
        text(147, 17, "수집한 응답" if ko else "Response", 15, GREY),
        text(266, 17, "수집 대상" if ko else "Target", 15, GREY),
    ]
    for i, host in enumerate("AB"):
        y = 55 + i * 68
        color = BLUE if not i else RUST
        flag = "–" if interrupted else 1 - i
        # Draw a socket even when its wire is missing.
        parts += [
            f'<rect x="3" y="{y-23}" width="69" height="46" rx="7" fill="{color}"/>',
            text(21, y + 6, host, 19, "white", 700),
            f'<path d="M38 {y-13}v26" stroke="white" opacity=".6"/>',
            text(55, y + 7, flag, 21, "white", 700),
            f'<circle cx="76" cy="{y}" r="4" fill="{color}"/>',
        ]
    for i, (source, flag) in enumerate(zip(row["targets"], row["flags"])):
        y, end = 55 if source == "A" else 123, 55 + i * 68
        color = BLUE if source == "A" else RUST
        path = f"M76 {y}C144 {y} 154 {end} 218 {end}"
        # A crossing is a bridge, not a junction. Two paths from one socket
        # share the same start, so leave their initial segment unbroken.
        if row["scenario"] == "swapped" and i == 1:
            parts.append(f'<path d="{path}" fill="none" stroke="#fbfaf4" stroke-width="12"/>')
        parts += [
            f'<path d="{path}" fill="none" stroke="{color}" stroke-width="3"/>',
            (f'<path class="response" pathLength="100" d="{path}" fill="none" '
             'stroke-width="2.5" stroke-linecap="round" stroke="white" opacity="0"/>'),
            f'<path d="M212 {end-6}l12 6-12 6z" fill="{color}"/>',
            (f'<rect x="230" y="{end-23}" width="70" height="46" rx="7" '
             f'fill="white" stroke="{INK}" stroke-width="1.5"/>'),
            text(247, end + 6, "ab"[i], 19, INK),
            f'<path d="M264 {end-13}v26" stroke="#bdcad4"/>',
            text(282, end + 7, "–" if flag is None else flag, 21, color, 750),
        ]
    return "".join(parts)


def poster(lang):
    row = trace(lang)["a_twice"]
    ko = lang == "ko"
    title = "두 응답이 모두 A에서 왔다" if ko else "Both responses came from A"
    note = ("A는 1, B는 0을 보냈다. 수집 대상 a와 b에 A의 1만 기록됐다." if ko else
            "A reported 1 and B reported 0. The adapter sent A’s reading to both targets.")
    lines = (
        ["A는 주 서버, B는 복제본이다.", "시험에서 두 대상에 A의 응답을", "넣자 양쪽 모두 1이 됐다.",
         "먼저 a와 b가 실제로 어느", "서버를 가리키는지 확인한다."]
        if ko else
        ["A is primary. B is a replica.", "We fed A’s response to both", "targets. Both now show 1.",
         "Check where a and b point", "before acting on the alert."]
    )
    labels = "".join(text(416, 147 + i * 26 + (16 if i >= 3 else 0), s, 18, INK, 530, "start")
                     for i, s in enumerate(lines))
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 704 356" '
        f'role="img" xml:lang="{lang}" aria-labelledby="heading detail" font-family="{FONT}">\n'
        f'<title id="heading">{title}</title><desc id="detail">{note}</desc>\n'
        '<rect width="704" height="356" rx="12" fill="#fbfaf4"/>'
        + text(26, 37, "Valkey  /  local_primary", 17, BLUE, 650, "start")
        + text(24, 81, title, 32, INK, 730, "start") + "\n"
        + '<path d="M24 103H680M388 122V275" stroke="#c5cdd0"/>'
        + f'<g transform="translate(26 114) scale(1.12)">{wiring(row, lang)}</g>\n'
        + labels + '<rect x="0" y="294" width="704" height="62" rx="7" fill="#142d43"/>'
        + text(24, 332, "a = 1    /    b = 1", 21, "white", 700, "start")
        + text(679, 332, row["after"][0], 21, "#ffc49c", 700, "end")
        + "\n</svg>\n"
    )


def drill(lang):
    ko = lang == "ko"
    rows = trace(lang)
    cases = [
        ("normal", "각자 응답", "One each",
         "a는 A, b는 B에서 읽었습니다. 43번 주문은 두 서버에 있었습니다.",
         "Target a read A and b read B. We found order 43 on both servers."),
        ("a_twice", "A 두 번", "A twice",
         "두 응답이 A에서 왔습니다. B에 직접 접속해 역할을 확인하세요.",
         "Both readings came from A. Check the role on B directly."),
        ("b_twice", "B 두 번", "B twice",
         "두 응답이 B에서 왔습니다. A가 복제본이 됐다고 단정하지 마세요.",
         "Both readings came from B. We learned nothing about A’s role."),
        ("missing", "b 값 누락", "No flag on b",
         "B의 응답에서 역할 값만 뺐습니다. 빈칸에 0을 넣으면 첫 장면과 같아집니다.",
         "We left the role out of B’s response. Filling the gap with 0 would make this look normal."),
        ("swapped", "서로 교체", "Swap replies",
         "a는 B, b는 A에서 읽었습니다. 실제 역할은 그대로입니다. 주소와 변경 기록을 확인하세요.",
         "Target a read B and b read A. The roles stayed put. Check the addresses and change log."),
        ("outage", "A 중단", "Stop A",
         "A의 Valkey를 끄자 복제 경보도 두 건 울렸습니다. B는 복제본을 유지했고 43번을 읽을 수 있었습니다.",
         "We stopped Valkey on A. Two replication alerts also fired. B stayed a replica and still held order 43."),
    ]
    group = "roles-" + lang
    controls, outcomes = [], []
    for key, kor, eng, note_ko, note_en in cases:
        item, label, note = rows[key], kor if ko else eng, note_ko if ko else note_en
        ident = f"{group}-{key}"
        checked = " checked" if key == "a_twice" else ""
        controls.append(
            f'<input type="radio" name="{group}" id="{ident}" value="{key}"{checked} '
            f'aria-describedby="{ident}-answer"><label for="{ident}">{label}</label>'
        )
        values = ["–" if n is None else str(n) for n in item["flags"]]
        result = " · ".join(f"{side} = {value}" for side, value in zip("ab", values))
        alert = next((s for s in item["after"] if s != BASE), None)
        verdict = alert or ("역할 경보 없음" if ko else "No role alert")
        outcomes.append(
            f'<div data-pair="{key}" id="{ident}-answer">'
            f'<svg aria-hidden="true" viewBox="0 0 304 150" font-family="{FONT}">{wiring(item, lang)}</svg>'
            f'<div><span class="when">{label}</span><strong>{result}</strong>'
            f'<samp>{verdict}</samp><p>{note}</p></div></div>'
        )
    title = "수집 대상을 바꾸면 어떻게 보일까요?" if ko else "Which server answered each target?"
    return (
        f'<fieldset class="role-drill"><legend>{title}</legend>{"".join(controls)}'
        f'<div class="outcomes">{"".join(outcomes)}</div></fieldset>'
    )
