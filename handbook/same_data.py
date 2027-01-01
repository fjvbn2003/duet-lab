"""Draw the three decisions made by the local two-request exercise."""

from html import escape


def decisions(lang):
    if lang == "ko":
        return (
            ("stale", "첫 백업", "저장 거부", "요청은 02인데 영수증에는 01이 적혀 있습니다. B에 새 수신 파일이 생기지 않습니다."),
            ("held", "다른 해시", "백업만 보관", "02로 받은 백업은 남습니다. 복원할 때 잘못된 해시를 주면 새 DB가 생기지 않습니다."),
            ("restored", "승인한 해시", "새 DB에 복원", "같은 백업에 A에서 확인한 해시를 씁니다. 새 DB에서 주문 42, 43, 44를 읽습니다."),
        )
    return (
        ("stale", "Old backup", "No new copy", "B asked for 02. The receipt says 01. B refuses the transfer before saving a new file."),
        ("held", "Wrong digest", "Backup only", "B accepts 02 and keeps the backup. A wrong digest stops the restore before it creates a database."),
        ("restored", "Approved digest", "Orders restored", "Use the digest from A for that same backup. Open the new database and read orders 42, 43 and 44."),
    )


def ticket(lang, stage):
    """The receipt changes on the left. Keep the three orders in the same positions."""
    ko = lang == "ko"
    old = stage == "stale"
    done = stage == "restored"
    number = "01" if old else "02"
    shade = "#983b15" if old else "#08614e"
    ticket = "#fff0df" if old else "#def7ee"
    ink = "#122941"
    proof = ("검사 전", "불일치", "일치") if ko else ("Not checked", "Mismatch", "Match")
    digest = proof[0 if old else 2 if done else 1]
    orders = []
    for i, order in enumerate((42, 43, 44)):
        x = 122 + i * 80
        orders.append(
            f'<rect x="{x}" y="43" width="68" height="44" rx="4" fill="#fff" stroke="#aac1d8"/>'
            f'<text data-order="" x="{x + 34}" y="74" font-size="27">{order}</text>'
        )
    receipt = "영수증" if ko else "Receipt"
    body = "DB 본문" if ko else "Database"
    return f"""<g fill="{ink}" font-weight="600" font-size="17">
<rect x="1" y="1" width="378" height="133" rx="9" fill="#f1f6fc" stroke="#aac1d8"/>
<path d="M10 1H99V98H1V10Q1 1 10 1" fill="{ticket}"/>
<path d="M99 1V98" stroke="#66809b" stroke-dasharray="4 5"/>
<g text-anchor="middle">
<text x="50" y="27" fill="{shade}">{receipt}</text>
<text data-id="{number}" x="50" y="79" font-size="39" fill="{shade}">{number}</text>
<text x="236" y="30">{body}</text>
{''.join(orders)}
</g>
<path d="M1 98H379" stroke="#aac1d8"/>
<text x="17" y="122">{'승인한 SHA-256' if ko else 'Approved digest'}</text>
<text x="362" y="122" text-anchor="end" fill="{'#08614e' if done else '#983b15' if not old else '#475f77'}">{digest}</text>
</g>"""


def poster(lang):
    """The Wiki shows all three outcomes alongside their inputs."""
    ko = lang == "ko"
    title = "B가 기다리는 요청은 02입니다" if ko else "B is waiting for request 02"
    intro = "두 백업에 든 주문은 같습니다. B에 어떤 파일이 남을까요?" if ko else (
        "Both backups hold the same orders. What stays on B?"
    )
    rows = []
    for i, (key, label, result, _) in enumerate(decisions(lang)):
        mark = "#08614e" if i == 2 else "#983b15"
        rows.append(
            f'<g transform="translate(20 {114 + i * 158})">{ticket(lang, key)}'
            '<path d="M398 68H434m-10-10 10 10-10 10" stroke="#49607b" stroke-width="2" fill="none"/>'
            f'<text x="457" y="55" font-size="20" fill="#475f77">{label}</text>'
            f'<text x="457" y="94" font-weight="700" font-size="28" fill="{mark}">{result}</text></g>'
        )
    detail = " ".join(d[3] for d in decisions(lang))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 604" role="img" xml:lang="{lang}" aria-labelledby="title detail" font-family="system-ui, sans-serif" fill="#112643">
<title id="title">{title}</title>
<desc id="detail">{escape(detail)}</desc>
<rect width="760" height="604" fill="white"/>
<text x="22" y="45" font-weight="750" font-size="32">{title}</text>
<text x="22" y="82" font-size="21">{intro}</text>
{''.join(rows)}
</svg>
"""


def drill(lang):
    question = "요청 02를 기다리는 B에 무엇이 남을까요?" if lang == "ko" else (
        "B is waiting for request 02. What stays on disk?"
    )
    controls, panels = [], []
    for index, (stage, label, result, text) in enumerate(decisions(lang)):
        ident = f"req-{lang}-{stage}"
        checked = " checked" if index == 0 else ""
        controls.append(
            f'<input type="radio" id="{ident}" name="requests-{lang}" value="{stage}"'
            f' aria-describedby="{ident}-answer"{checked}><label for="{ident}">{label}</label>'
        )
        panels.append(
            f'<div data-request="{stage}" id="{ident}-answer">'
            '<svg aria-hidden="true" viewBox="0 0 380 135" font-family="system-ui, sans-serif">'
            f'{ticket(lang, stage)}</svg><div><strong>{result}</strong>{escape(text)}</div></div>'
        )
    return (
        f'<fieldset class="request-drill"><legend>{question}</legend>'
        + "".join(controls)
        + '<div class="outcomes">'
        + "".join(panels)
        + "</div></fieldset>"
    )
