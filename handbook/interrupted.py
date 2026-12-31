"""Show the three interruptions as one Wiki picture or a keyboard-operated comparison."""

import json
from html import escape
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "examples/sqlite-stop.json"
INK, GREY, GREEN, RED = "#172f45", "#425a65", "#006650", "#95371e"
MONO = "ui-monospace, SFMono-Regular, Consolas, Liberation Mono, monospace"
SANS = "system-ui, Apple SD Gothic Neo, Noto Sans CJK KR, Malgun Gothic, sans-serif"


def stops(lang):
    data = json.loads(DATA.read_bytes())["stops"]
    if lang == "ko":
        headings = ["저장 전", "DB만 저장", "검증 기록까지 저장"]
        outcomes = ["복원할 파일이 없음", "주문은 보이지만 복원 거부", "42번과 43번 복원"]
        notes = [
            "작업 폴더의 image에서는 두 주문을 읽었습니다. 아직 B.db는 없습니다.",
            "두 주문이 모두 보입니다. 검증 기록이 없어 check가 receipt_invalid를 반환했습니다.",
            "같은 신호로 멈췄지만 검증에 통과했습니다. 새 파일에 두 주문을 복원했습니다.",
        ]
    else:
        headings = ["Before either file", "Database only", "Database and receipt"]
        outcomes = ["No file to restore", "Orders visible, restore refused", "Restored 42 and 43"]
        notes = [
            "We could read both orders from image in the working directory. B.db did not exist yet.",
            "Both orders were visible. Without the receipt, check reported receipt_invalid.",
            "The same signal stopped the process. Verification passed and both orders were restored to a fresh file.",
        ]
    if len(data) != 3 or [s["restore"] for s in data] != [1, 1, 0]:
        raise ValueError("Check the three restore attempts before rebuilding the guide.")
    return zip(data, headings, outcomes, notes)


def text(x, y, label, size, color=INK, anchor="middle", mono=False):
    family = f' font-family="{MONO}"' if mono else ""
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}"{family} '
        f'fill="{color}" font-weight="600">{escape(str(label))}</text>'
    )


def pair(row):
    """The same two files in each medium, drawn about the vertical axis."""
    if row["orders"] is None:
        db = (
            f'<rect x="-98" width="88" height="74" rx="3" stroke="{GREY}" '
            f'stroke-width="1.5" fill="none" stroke-dasharray="5 5"/>{text(-54, 44, "—", 19, GREY)}'
        )
    else:
        entries = "".join(
            text(-69, 42 + 25 * j, value, 19, mono=True)
            + f'<path d="M-46 {36 + 25*j}h22" stroke="{GREY}" stroke-width="2.5"/>'
            for j, value in enumerate(row["orders"])
        )
        db = (
            f'<rect x="-101" y="4" width="88" height="74" rx="3" fill="#dae4e8" stroke="{GREY}"/>'
            f'<rect x="-98" width="88" height="74" rx="3" fill="white" stroke="{INK}" stroke-width="2"/>'
            f'<path fill="{INK}" d="M-97 1h86v21H-97z"/>{text(-54, 16, "orders", 15, "white", mono=True)}'
            f'<path d="M-97 48h86" stroke="#98a9b8"/>{entries}'
        )
    edge = "M24 0h72v76" + "l-6-5-6 5" * 6 + "z"
    if row["receipt"]:
        receipt = (
            f'<path d="{edge}" fill="#e1f1e9" stroke="{GREEN}" stroke-width="2"/>'
            f'<path d="M38 13h42m-42 10h24" stroke="{GREEN}" stroke-width="2.8"/>'
            f'<path d="M42 45l12 10 23-23" fill="none" stroke="{GREEN}" stroke-width="5"/>'
        )
    else:
        receipt = (
            f'<path d="{edge}" fill="none" stroke="{GREY}" stroke-width="1.5" stroke-dasharray="5 5"/>'
            + text(60, 45, "—", 19, GREY)
        )
    return (
        f'<g stroke-linecap="round" stroke-linejoin="round">{db}{receipt}'
        + text(-54, 104, "B.db", 16, INK if row["orders"] else GREY, mono=True)
        + text(66, 104, "B.db.duet.json", 15, GREEN if row["receipt"] else GREY, mono=True)
        + "</g>"
    )


def diagram(lang):
    ko = lang == "ko"
    title = "백업을 멈췄을 때 남은 파일" if ko else "When did the backup stop?"
    stages = list(stops(lang))
    alt = " ".join(note for _, _, _, note in stages)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title detail" '
        f'xml:lang="{lang}" viewBox="0 0 930 368" width="930" height="368">',
        f'<title id="title">{escape(title)}</title><desc id="detail">{escape(alt)}</desc>',
        '<rect width="930" height="368" fill="#fbfaf4"/>',
        f'<path stroke="{INK}" stroke-width="3" d="M0 1.5h930"/>',
        f'<g font-family="{SANS}">',
        text(24, 42, title, 25, anchor="start"),
        text(905, 41, "SIGTERM / SIGHUP", 17, GREY, "end", mono=True),
        f'<path d="M25 77H904m-9-7 9 7-9 7" fill="none" stroke="{GREY}" stroke-width="2"/>',
        '<path d="M310 111V342M620 111V342" stroke="#b1bec1"/>',
    ]
    for j, (row, heading, outcome, _) in enumerate(stages):
        rc = row["restore"]
        lines.extend((
            f'<g transform="translate({155 + 310*j} 0)" data-exit="{rc}">',
            f'<circle cy="77" r="19" fill="{INK}"/>',
            text(0, 83, f"{j + 1:02}", 17, "white", mono=True),
            text(0, 126, heading, 21),
            f'<g transform="translate(0 147)">{pair(row)}</g>',
            '<path d="M-124 270h248" stroke="#bcc7c9"/>',
            text(0, 303, outcome, 20 if ko else 18, RED if rc else GREEN),
            text(0, 333, ("restore · 종료 코드 " if ko else "restore · exit ") + str(rc), 16, GREY, mono=True),
            "</g>",
        ))
    return "\n".join(lines + ["</g>", "</svg>", ""])


def figure(lang):
    ko = lang == "ko"
    label = "언제 멈췄나요?" if ko else "When did it stop?"
    choices = ["저장 전", "DB만", "두 파일"] if ko else ["Before", "DB only", "Both files"]
    fields, panels = [], []
    group = "stop-" + lang
    for j, (row, heading, outcome, note) in enumerate(stops(lang), 1):
        name = f"{group}-{j}"
        default = " checked" if j == 2 else ""
        fields.append(
            f'<input type="radio" name="{group}" id="{name}" value="{j}"{default} '
            f'aria-describedby="{name}-answer"><label for="{name}">{j}. {choices[j-1]}</label>'
        )
        panels.append(
            f'<div data-stop="{j}" id="{name}-answer">'
            f'<svg aria-hidden="true" viewBox="-135 -6 286 124" font-family="{SANS}">{pair(row)}</svg>'
            f'<div><span class="when">{heading}</span><strong>{outcome}</strong>'
            f'<p>{note}</p><samp>verify {row["verify"]} · restore {row["restore"]}</samp></div></div>'
        )
    return (
        f'<fieldset class="interruption"><legend>{label}</legend>{"".join(fields)}'
        f'<div class="outcomes">{"".join(panels)}</div></fieldset>'
    )
