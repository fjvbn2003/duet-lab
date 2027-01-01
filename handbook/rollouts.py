"""Two views of the same update and rollback. The Wiki needs a static picture."""

from html import escape


def steps(t):
    return [
        ("RC2", "RC2", t("두 대 모두 RC2", "Start on RC2"),
         t("파일만 옮긴 상태입니다. 두 서버에서 현재 선택한 도구의 해시를 적어 두세요.",
           "Staging the new files leaves both selections alone. Record the active digest on each host.")),
        ("RC2", "new", t("B만 교체", "Switch B first"),
         t("여기서 작업이 끊기면 A는 여전히 RC2입니다. B의 경로 끝에 새 tar의 해시가 있는지 확인한 뒤 A로 넘어가세요.",
           "If you stop here, A still uses RC2. Check that the path on B ends in the approved digest of the new tar before moving to A.")),
        ("new", "new", t("A도 교체", "Switch A"),
         t("이제 두 서버 모두 새 도구를 씁니다. 복제 상태와 쓰기 권한을 확인하세요.",
           "Both hosts now use the new tools. Check replication and confirm which accounts can write.")),
        ("RC2", "new", t("A부터 되돌리기", "Roll back A first"),
         t("2단계와 같은 모습입니다. 작업 기록을 확인하세요. 지금은 B를 RC2로 되돌릴 차례입니다.",
           "This looks just like step 2. Check the change log. This time the next move is to return B to RC2.")),
        ("RC2", "RC2", t("B도 되돌리기", "Roll back B"),
         t("양쪽 모두 RC2로 돌아왔습니다. 서버에 적용한 SQL이나 그동안 들어온 주문은 그대로 남습니다.",
           "Both hosts use RC2 again. Changing tools leaves applied SQL and new orders in place.")),
    ]


def comparison(t, active):
    """Show both approved targets. A staged rollout and a rollback can look identical."""
    rows = []
    for release, title in (("candidate", t("새 버전", "New")), ("RC2", "RC2")):
        cells = []
        for observed in active:
            if observed == release:
                cells.append(f'<td class="equal">{t("일치", "Match")}</td>')
            else:
                cells.append(f'<td class="diff">{t("다름", "Differs")}</td>')
        code = int(active != [release, release])
        rows.append(
            f'<tr data-approved="{release}"><th scope="row">{title}</th>'
            f'{"".join(cells)}<td>{code}</td></tr>'
        )
    return f"""<table class="approval">
 <caption>{t("승인한 tar에 따라 결과가 달라집니다", "Compare each host with the approved tar")}</caption>
 <thead><tr><th scope="col">{t("기준", "Target")}</th>
 <th scope="col">A</th><th scope="col">B</th><th scope="col">{t("종료 코드", "Exit code")}</th></tr></thead>
 <tbody>{''.join(rows)}</tbody>
</table>"""


def signed(t, lang):
    """Four checks from examples/signed_rollout.py, including two refusals."""
    cases = [
        (t("B만 선택", "B only"), 1, 1, 1, "B",
         t("A는 아직 선택한 도구가 없습니다.", "A has no active tools yet.")),
        (t("둘 다 선택", "Both"), 0, 2, 2, "B",
         t("두 기록 모두 승인본과 같습니다.", "Both records match the approved archive.")),
        (t("지난 기록", "Old files"), 2, 3, 2, "B",
         t("요청 3에 요청 2의 기록이 왔습니다. 다시 수집하세요.",
           "You asked for 3 and received records for 2. Collect both again.")),
        (t("A 복사", "Copy A"), 2, 3, 3, "A",
         t("B의 파일에 A의 서명이 있습니다. B의 기록을 다시 받으세요.",
           "The file labelled B carries A’s signature. Collect B’s own report.")),
    ]
    fields, panels = [], []
    group = f"signed-{lang}"
    for i, (title, code, request, report, second_key, note) in enumerate(cases, 1):
        name = f"{group}-{i}"
        checked = " checked" if i == 1 else ""
        fields.append(
            f'<input type="radio" name="{group}" id="{name}" value="{i}"{checked} '
            f'aria-describedby="{name}-answer"><label for="{name}">{title}</label>'
        )
        records = []
        for node, key in (("A", "A"), ("B", second_key)):
            selected = i != 1 or node == "B"
            active = t("승인본", "Approved") if selected else t("미선택", "None active")
            warning = ' class="invalid"' if report != request else ""
            copied = ' class="invalid"' if node != key else ""
            records.append(
                f'<div class="ticket"><samp>{node.lower()}.json</samp>'
                f'<span{warning}>{t("요청", "Request")} {report}</span>'
                f'<span data-toolset="{"pin" if selected else "none"}">{active}</span>'
                f'<b data-key="{key}"{copied}>{t("서명", "Signed by")} {key}</b></div>'
            )
        result = [t("일치", "Match"), t("다름", "Mismatch"), t("판정 보류", "No verdict")][code]
        panels.append(
            f'<div data-scene="{i}" data-verdict="{code}" data-request="{request}" '
            f'data-report="{report}" id="{name}-answer">'
            f'<div class="request"><span class="when">{title} · </span>'
            f'{t("이번 요청", "Requested now")} {request}</div>'
            f'{"".join(records)}<div class="verdict"><strong>{code} · {result}</strong> {note}</div></div>'
        )
    caption = t("두 서명이 이번 요청과 맞나요?", "Do both signatures belong to this request?")
    hint = t("그림에서는 매번 새로 만드는 64자리 요청 값을 1, 2, 3으로 줄여 썼습니다.",
             "The numbers 1, 2 and 3 stand for three different 64-character challenges.")
    return (
        f'<fieldset class="signed-drill"><legend>{caption}</legend>{"".join(fields)}'
        f'<div class="outcomes" aria-live="polite" aria-atomic="true">{"".join(panels)}</div>'
        f'<div class="key-note">{hint}</div></fieldset>'
    )


def switch_output(t, lang, trial):
    """Follow the first pair of observations from exit status to verified path."""
    first = trial["rounds"][0]
    rows = [
        ("switch", "switch_exit", t("종료 코드", "Exit code"),
         t("둘 다 JSON을 받지 못했습니다. 어느 쪽에 RC2가 남았을까요?",
           "Neither host returned JSON. Is either still on RC2?")),
        ("status", "active", "active",
         t("해시 앞 8자리입니다. A는 RC2에 남았고 B의 선택은 바뀌었습니다.",
           "First eight digits of each digest. A still has RC2. B’s selection changed.")),
        ("path", "target_path_exit", t("종료 코드", "Exit code"),
         t("승인한 tar의 전체 해시로 조회하니 B에서만 경로가 나왔습니다.",
           "We checked the full approved tar digest. Only B printed a directory.")),
    ]
    fields, panels = [], []
    for command, key, label, note in rows:
        name = f"output-{lang}-{command}"
        checked = " checked" if command == "switch" else ""
        fields.append(
            f'<input type="radio" id="{name}" name="output-{lang}" value="{command}"{checked} '
            f'aria-describedby="{name}-result"><label for="{name}">{command}</label>'
        )
        pair = "".join(
            f'<div class="reading"><b>{side}</b><span>{label}</span>'
            f'<samp>{escape(str(first[side][key])[:8])}</samp></div>'
            for side in "AB"
        )
        panels.append(
            f'<div id="{name}-result" data-step="{command}"><b class="when">{command}</b>'
            f'{pair}<div class="explain">{note}</div></div>'
        )
    title = t("A와 B의 기록을 차례로 보세요", "Read the two hosts’ records in order")
    return (
        f'<fieldset class="switch-drill"><legend>{title}</legend>{"".join(fields)}'
        f'<div class="outcomes">{"".join(panels)}</div></fieldset>'
    )


def diagram(lang):
    def t(ko, en):
        return ko if lang == "ko" else en

    ink, blue, rust = "#112942", "#174BC0", "#983E13"
    title = t("A는 RC2, B는 새 버전. 다음은?", "A runs RC2. B runs the new tools. What’s next?")
    desc = t(
        "업데이트는 B, A 순서로 합니다. 롤백은 A, B 순서입니다. 2단계와 4단계의 버전은 같습니다.",
        "Update B then A. Roll back A then B. The same versions appear at steps two and four.",
    )
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 370" width="720" height="370" '
        f'role="img" aria-labelledby="title description" xml:lang="{lang}">',
        f'<title id="title">{escape(title)}</title><desc id="description">{escape(desc)}</desc>',
        '<rect width="720" height="370" fill="#f5f8fc"/>',
        '<g font-family="system-ui, Apple SD Gothic Neo, Malgun Gothic, sans-serif" '
        'text-anchor="middle" font-weight="700" font-size="24" fill="#112942">',
        f'<text x="360" y="44" font-size="{30 if lang == "ko" else 26}">{escape(title)}</text>',
        '<path d="M110 91H644" stroke="#9daec3" stroke-width="2"/>',
        '<text x="30" y="158">A</text><text x="30" y="219">B</text>',
    ]
    for i, (a, b, _, _) in enumerate(steps(t), 1):
        x = 110 + 133 * (i - 1)
        color = {2: blue, 4: rust}.get(i)
        lines.append(f'<g transform="translate({x} 0)" data-a="{a}" data-b="{b}">')
        if color:
            lines.extend((
                f'<rect x="-64" y="113" width="128" height="129" rx="9" fill="none" stroke="{color}" stroke-width="3"/>',
                f'<path d="M0 242V269" stroke="{color}" stroke-width="3"/>',
                f'<path d="M-6 263L0 273 6 263Z" fill="{color}"/>',
            ))
        lines.extend((
            f'<circle cy="90" r="17" fill="{color or "#f5f8fc"}" stroke="{color or "#9daec3"}" stroke-width="2"/>',
            f'<text y="98" font-size="21" fill="{"white" if color else ink}">{i}</text>',
        ))
        for top, revision in ((119, a), (180, b)):
            new = revision == "new"
            label = t("새 버전", "New") if new else "RC2"
            lines.extend((
                f'<rect x="-58" y="{top}" width="116" height="55" rx="5" fill="{"#84e5c1" if new else "#dee7f4"}"/>',
                f'<text y="{top + 36}">{label}</text>',
            ))
        lines.append("</g>")
    for x, color, lead, next_step in (
        (243, blue, t("B를 업데이트한 뒤", "After upgrading B"), t("B 확인 후 A도 업데이트", "Check B, then upgrade A")),
        (509, rust, t("A를 되돌린 뒤", "After rolling back A"), t("A 확인 후 B도 롤백", "Check A, then roll back B")),
    ):
        lines.extend((
            f'<text x="{x}" y="302" font-size="21" font-weight="500">{lead}</text>',
            f'<text x="{x}" y="337" font-size="{24 if lang == "ko" else 20}" fill="{color}">{next_step}</text>',
        ))
    lines.append("</g></svg>")
    return "\n".join(lines) + "\n"
