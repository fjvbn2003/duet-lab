"""Draw the two scans of each SeaweedFS pair from the checked recordings."""

import json
from html import escape

from duet_lab.arena import LabError
from duet_lab.seaweed_control import COMPLETE, check_recording
from duet_lab.sources import read_pins

from .sources import ROOT, require

INK, MUTED, RULE = "#172f45", "#425a65", "#b6c3c5"
GREEN, RUST = "#006451", "#973d24"


def reads(record, pin):
    try:
        check_recording(record, pin)
    except LabError as exc:
        raise ValueError("Invalid SeaweedFS recording.") from exc
    rows = []
    for row in record["runs"]:
        first, second = row["samples"]
        require(first["b"] == second["b"], "The two scans found different files. Show both scans separately.")
        rows.append((row["mode"], len(row["logged"]), first["b"]))
    return rows


def diagram(lang):
    require(lang in ("ko", "en"), "Unknown diagram language.")

    def t(ko, en):
        return ko if lang == "ko" else en

    pin = read_pins(ROOT / "engines.lock.json")["seaweedfs"]
    mac, linux = [
        reads(json.loads((ROOT / "examples" / name).read_bytes()), pin)
        for name in ("seaweed.json", "seaweed.linux.json")
    ]
    require(mac == linux, "The recordings differ. Draw one figure for each host.")
    labels = {
        "live": t("계속 실행", "Kept running"),
        "early": t("초반에 종료", "Early stop"),
        "partial": t("중간에 종료", "Midway stop"),
        "late": t("마지막에 종료", "Late stop"),
    }
    title = t("하트비트가 돌아온 뒤 B에서 읽은 파일", "Which files could B read after the heartbeat returned?")
    subtitle = t("A에는 파일 12개가 남았습니다. 각 시험에서 B를 두 번 조회한 결과가 같았습니다.",
                 "A kept all 12 files in each run. Both scans on B gave the same result.")
    detail = " · ".join(f"{labels[mode]} {len(ids)}/12" for mode, _, ids in linux)
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title detail" '
        f'xml:lang="{lang}" viewBox="0 0 880 412" width="880" height="412">',
        f'<title id="title">{title}</title><desc id="detail">{subtitle} {detail}</desc>',
        '<rect width="880" height="412" fill="#fbfaf4"/>',
        f'<path stroke="{INK}" stroke-width="4" d="M0 2H880"/>',
        '<g font-family="system-ui, Apple SD Gothic Neo, Noto Sans CJK KR, Malgun Gothic, sans-serif">',
    ]

    def text(x, y, content, size=18, fill=INK, anchor="start", weight=600):
        out.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{fill}">{escape(str(content))}</text>')

    text(24, 43, title, 26)
    text(24, 76, subtitle, 19, MUTED, weight=400)
    text(24, 122, t("A의 상태", "A"), 17, MUTED)
    text(222, 122, t("A의 로그 속 이름", "Names in A’s log"), 16, MUTED, "middle")
    text(310, 122, t("B에서 읽은 파일 번호", "File IDs read on B"), 17, MUTED)
    text(852, 122, t("누락", "Missing"), 17, MUTED, "end")
    for index, (mode, logged, ids) in enumerate(linux):
        top = 135 + 56 * index
        out.append(f'<g id="{mode}" transform="translate(0 {top})">')
        out.append(f'<path stroke="{RULE}" d="M24 0H856"/>')
        text(24, 35, labels[mode], 18)
        text(222, 35, logged, 21, anchor="middle")
        for number in COMPLETE:
            read = number in ids
            x = 310 + 38 * (number - 1)
            out.append(f'<g data-file="{number}" data-read="{"yes" if read else "no"}" '
                       f'transform="translate({x} 10)">')
            if read:
                out.append(f'<path d="M0 0H21L31 10V36H0Z" fill="{GREEN}"/>'
                           '<path d="M21 0V10H31" fill="#9acaba"/>')
                text(16, 27, number, 17, "#fff", "middle")
            else:
                out.append(f'<rect x="1" y="1" width="29" height="34" fill="none" stroke="{RUST}" '
                           'stroke-dasharray="4 3" stroke-width="1.5"/>'
                           f'<path stroke="{RUST}" stroke-width="2" d="M9 18H22"/>')
            out.append("</g>")
        missing = len(COMPLETE) - len(ids)
        text(844, 36, missing, 23, RUST if missing else INK, "end")
        out.append("</g>")
    out.append(f'<path stroke="{RULE}" d="M24 359H856"/>')
    text(24, 392, t("점선은 두 번 모두 찾지 못한 파일입니다.",
                    "Dashed outlines mark files absent in both scans."), 17, RUST)
    text(854, 392, "SeaweedFS 3.85", 16, MUTED, "end")
    return "\n".join(out + ["</g>", "</svg>", ""])
