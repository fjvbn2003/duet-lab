"""Derive the pgduet rollback illustration and executable lookup from the CLI records."""

import json
from pathlib import Path

from duet_lab import bundle, identify
from duet_lab.portable import prepare
from .sources import require

HERE = Path(__file__).resolve().parent
PATHS = ("bin/pgduet", "sql/pgduet.sql", "lib/serve.py")


def programs():
    # The browser has one executable. It cannot tell which side files are on disk.
    result = {}
    for label, tools in identify.references().items():
        for tool, pin in tools.items():
            digest = pin["files"]["bin/" + tool]
            row = result.setdefault(digest, {"tool": tool, "refs": {}, "warn": False})
            require(row["tool"] == tool, "Two tools share an executable. Review the file lookup.")
            row["refs"][label] = pin["commit"]
            if tool == "s3duet" and label in ("rc1", "rc2"):
                row["warn"] = True
    return result


def steps():
    refs = identify.references()
    old = refs["rc2"]["pgduet"]["files"]
    new = refs["lab"]["pgduet"]["files"]
    require(set(new) == set(PATHS) and set(old) == set(PATHS[:2]), "Review the pgduet layouts.")
    reports = []
    for files in (new, {**new, **old}, {**old, "lib/serve.py": None}):
        reports.append(identify.match({"pgduet": files}, refs, "rc2"))
    changed = [r["tools"]["pgduet"]["differences"]["rc2"] for r in reports]
    require(
        [set(paths) for paths in changed] == [set(PATHS), {"lib/serve.py"}, set()]
        and [r["matches"] for r in reports] == [["lab"], [], ["rc1", "rc2"]],
        "Update the rollback illustration to match the client records.",
    )
    return reports


def both(en, ko):
    return f'<span lang="en">{en}</span><span lang="ko">{ko}</span>'


def trace(ok):
    """An open trace marks a difference. Always give the same result in text."""
    line = (
        '<path d="M2 12H98"/><circle cx="50" cy="12" r="10" fill="currentColor"/>'
        '<path d="m45 12 4 4 6-8" stroke="white"/>'
        if ok else
        '<path d="M2 12H29L41 3M71 12H98"/><path d="m50 6 12 12m0-12L50 18"/>'
    )
    return (
        '<svg viewBox="0 0 100 24" aria-hidden="true" fill="none" stroke="currentColor" '
        f'stroke-width="2.6" stroke-linecap="round">{line}</svg>'
    )


def panels():
    rows = steps()
    target = rows[-1]["tools"]["pgduet"]["files"]
    answers = [
        both(
            "All three paths differ. The Lab copy has a separate probe.",
            "세 경로가 모두 다릅니다. Lab 사본에는 상태를 확인하는 파일이 하나 더 있습니다.",
        ),
        both(
            "The program and SQL match RC2. The probe left in <code>lib/</code> rules out both releases.",
            "실행 파일과 SQL은 RC2와 같습니다. <code>lib/</code>에 남은 파일 때문에 RC1과도 RC2와도 일치하지 않습니다.",
        ),
        both(
            "RC1 and RC2 have identical pgduet files. Check the other tools to tell the kits apart.",
            "RC1과 RC2의 pgduet 파일은 같습니다. 두 묶음을 구별하려면 다른 도구도 확인하세요.",
        ),
    ]
    headings = [
        both("Lab kit", "Lab 원본"),
        both("Two files back", "두 파일 교체"),
        both("Fresh RC2", "새 폴더에 RC2"),
    ]
    result = []
    for index, report in enumerate(rows, 1):
        data = report["tools"]["pgduet"]
        lines = []
        for path in PATHS:
            value = data["files"][path]
            ok = path not in data["differences"]["rc2"]
            state = both("Match", "일치") if ok else (
                both("Extra", "추가") if not target[path] else both("Changed", "내용 다름")
            )
            empty = both("Absent", "없음")
            saved = value[:8] if value else empty
            expected = target[path][:8] if target[path] else empty
            lines.append(
                f'<tr class="{"same" if ok else "diff"}"><th scope="row"><code>{path}</code></th>'
                f'<td>{saved}</td><td>{trace(ok)}<strong>{state}</strong></td><td>{expected}</td></tr>'
            )
        verdict = ", ".join(report["matches"]) or both("No match", "일치 없음")
        result.append(
            f'<div class="panel" id="view{index}"><h2>{headings[index - 1]}</h2><table>'
            f'<caption class="sr">{both("Client files compared with RC2", "RC2와 파일 대조")}</caption>'
            f'<thead><tr><th scope="col">{both("Path", "경로")}</th>'
            f'<th scope="col">{both("Copy", "사본")}</th>'
            f'<th scope="col">{both("Result", "결과")}</th><th scope="col">RC2</th></tr></thead>'
            f'<tbody>{"".join(lines)}</tbody></table>'
            f'<p class="answer" id="answer{index}"><b>{verdict}</b> {answers[index - 1]}</p></div>'
        )
    return "".join(result)


def render():
    html = (HERE / "client_files.html").read_text(encoding="utf-8")
    script = (HERE / "client_files.js").read_text(encoding="utf-8")
    data = json.dumps(programs(), separators=(",", ":"))
    require("<" not in data and script.count("@@PROGRAMS@@") == 1, "Check the program index.")
    script = script.replace("@@PROGRAMS@@", data).replace("@@MAX@@", str(bundle.MAX_FILE))
    style = (HERE / "client_files.css").read_text(encoding="utf-8")
    html = html.replace("@@STYLE@@", style).replace("@@SCRIPT@@", script)
    html = prepare(html.replace("@@PANELS@@", panels()), portable_links=True)
    require("@@" not in html, "Unresolved field in the client lookup.")
    return html


def diagram(lang):
    """Show all three saved folders together in the GitHub Wiki."""
    ko = lang == "ko"
    title = "두 파일을 되돌리면 무엇이 남을까요?" if ko else "What stays behind after copying two files back?"
    detail = (
        "세 폴더에서 pgduet의 버전은 0.1.0입니다. 가운데 폴더에는 새 상태 확인 파일이 남아 있습니다."
        if ko else "All three copies of pgduet say 0.1.0. The middle folder still has the newer probe."
    )
    labels = ("Lab 원본", "두 파일 교체", "새 폴더에 RC2") if ko else ("Lab kit", "Two files back", "Fresh RC2")
    rows = steps()
    parts = []
    for i, path in enumerate(PATHS):
        y = 163 + 64 * i
        parts.append(
            f'<text x="24" y="{y + 36}" font-family="monospace" font-size="21">{path}</text>'
        )
    for i, (label, row) in enumerate(zip(labels, rows)):
        x = 229 + 200 * i
        shade = "#fff0df" if i == 1 else "#eff5fd"
        color = "#913602" if i == 1 else "#102644"
        parts.append(
            f'<g transform="translate({x} 0)" text-anchor="middle" font-size="21">'
            f'<path d="M0 145V118Q0 110 8 110H63L76 122H172Q180 122 180 130V398H0Z" fill="{shade}"/>'
            f'<text x="90" y="151" font-weight="650" fill="{color}">{label}</text>'
        )
        for j, path in enumerate(PATHS):
            y = 163 + 64 * j
            value = row["tools"]["pgduet"]["files"][path]
            text = value[:8] if value else ("없음" if ko else "Absent")
            extra = j == 2 and i == 1
            fill = "#913602" if extra else "#102644"
            stroke = "#913602" if extra else "#aac1d8"
            dash = ' stroke-dasharray="5 4"' if not value else ""
            parts.append(
                f'<rect x="12" y="{y}" width="156" height="54" rx="5" fill="white" '
                f'stroke="{stroke}" stroke-width="{2 if extra else 1}"{dash}/>'
                f'<text x="90" y="{y + 36}" fill="{fill}" font-family="monospace">{text}</text>'
            )
            if i:
                equal = rows[i - 1]["tools"]["pgduet"]["files"][path] == value
                mark = "=" if equal else "≠"
                parts.append(f'<text x="-10" y="{y + 34}" font-size="23" fill="#364c68">{mark}</text>')
        result = ", ".join(row["matches"]) or ("일치 없음" if ko else "No match")
        parts.append(f'<text x="90" y="380" font-weight="700" fill="{color}">{result}</text></g>')
    note = (
        "실행 파일과 SQL은 같아도 lib/serve.py가 남으면 RC2와 일치하지 않습니다."
        if ko else "The program and SQL match RC2. The extra lib/serve.py rules it out."
    )
    key = "일치하는 기록" if ko else "Records"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 834 467" role="img" xml:lang="{lang}" aria-labelledby="file-title-{lang} file-detail-{lang}" font-family="system-ui, sans-serif" fill="#102644">
<title id="file-title-{lang}">{title}</title>
<desc id="file-detail-{lang}">{detail}</desc>
<rect width="834" height="467" fill="white"/>
<text x="24" y="44" font-size="31" font-weight="700">{title}</text>
<text x="24" y="82" font-size="20">{'세 사본 모두 pgduet 0.1.0' if ko else 'All three report pgduet 0.1.0'}</text>
<text x="24" y="151" font-size="19" fill="#415670">{'SHA-256 앞 8자리' if ko else 'SHA-256 prefix'}</text>
{''.join(parts)}
<text x="24" y="380" font-size="21" font-weight="650">{key}</text>
<text x="24" y="441" font-size="21" fill="#913602">{note}</text>
</svg>
"""
