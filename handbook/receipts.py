"""A paper receipt reveals an omission that a pairwise comparison cannot see."""

from hashlib import sha256
from html import escape
from io import StringIO

from duet_lab import ledger
from examples.acknowledgements import incident

from . import cases, sources
from .sources import OWNER, ROOT, SITE, require

HERE = ROOT / "handbook"
REPO = OWNER + "/duet-lab/blob/main/"
EXCEPTIONS = (
    "r-003\tack\tmissing\tmissing\tequal",
    "r-004\tack\tmatch\tchanged\tdifferent",
    "r-005\tunknown\textra\tabsent\tdifferent",
)


def observe():
    """Use the same IDs, digests and comparison as the CLI. Never read a user export."""
    streams = {}
    for name, (count, rows) in incident().items():
        require(len(rows) == count, "Check the number of records in the receipt example.")
        streams[name] = iter([(k.encode("ascii"), sha256(v).hexdigest().encode("ascii")) for k, v in rows])
    out = StringIO()
    result = ledger.merge(streams, out)
    lines = out.getvalue().splitlines()
    require(
        tuple(lines[1:]) == EXCEPTIONS
        and result["nodes_disagree"] == 2
        and result["acknowledged"] == 4
        and result["exceptions"] == 3,
        "Recheck the explanation against the receipt example.",
    )
    return result, lines


def ledger_rows(lang):
    data = {name: dict(records) for name, (_, records) in incident().items()}
    missing = "기록 없음" if lang == "ko" else "No entry"
    blank = f'<span aria-hidden="true">—</span><span class="sr">{missing}</span>'
    rows = []
    for ref in sorted(set().union(*data.values())):
        a, b = data["a"].get(ref), data["b"].get(ref)
        receipt = data["client"].get(ref)
        kind = "omission" if a is None and b is None else "diff" if a != b else "same"
        cells = []
        for value in (a, b, receipt):
            content = escape(value.decode("ascii")) if value is not None else blank
            cells.append(f"<td>{content}</td>")
        rows.append(
            f'<tr class="{kind}"><th scope="row">{escape(ref)}</th>{"".join(cells)}</tr>'
        )
    return "\n".join(rows)


def article(lang, report, rows):
    ko = lang == "ko"

    def t(korean, english):
        return korean if ko else english

    suffix = t("-KO", "")
    other = t("en", "ko")
    link = "guide.html?lang=" + lang
    label = t("영수증 겹쳐 보기", "Add the receipts")
    label_back = t("두 서버만 보기", "Compare A and B only")
    reveal = t("영수증까지 대조", "Checked against receipts")
    side = t("서버끼리 대조", "Servers only")
    scope = t("결제 기록 대조", "Payment records")
    source = REPO + "docs/reconciliation" + t(".ko", "") + ".md"
    result = "\n".join(escape(row) for row in rows)
    return f'''<article lang="{lang}" id="{lang}">
<header>
<a class="brand" href="{link}">{cases.LOGO} Duet Lab</a>
<nav aria-label="{t("경로", "Navigation")}">
<a href="{link}#Verify-data{suffix}">{t("데이터 검증", "Verify data")}</a>
<a href="#{other}" hreflang="{other}" lang="{other}" class="switch">{t("English", "한국어")}</a>
</nav>
</header>
<div class="intro">
<p class="eyebrow">{scope} <span>·</span> {t("가상 거래", "Synthetic example")}</p>
<h1>{t("결제 r-003은 어디에 있을까?", "Where is r-003?")}</h1>
<p>{t("고객은 결제했다고 하는데 두 서버에 모두 내역이 없습니다. 다시 결제를 받아도 될까요?",
"A customer says the payment went through. Neither restored server has a record of it. Should you ask them to pay again?")}</p>
</div>
<section class="desk" aria-label="{scope}">
<div class="book">
<div class="strip">
<h2>{t("거래 내역", "Ledger")}</h2>
<button hidden type="button" data-show="{label}" data-hide="{label_back}" aria-controls="ledger-{lang} note-{lang}">
<span>{label}</span><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M5 3l3 2 4-2 4 2 3-2v18l-3-2-4 2-4-2-3 2zM8 10h8M8 14h6"/></svg></button>
</div>
<table id="ledger-{lang}">
<caption class="sr">{t("두 서버와 고객 영수증의 요청 번호별 내용", "Payment contents by request ID and source")}</caption>
<thead><tr><th scope="col">ID</th><th scope="col">{t("서버 A", "Server A")}</th><th scope="col">{t("서버 B", "Server B")}</th><th scope="col">{t("영수증", "Receipt")}</th></tr></thead>
<tbody>{ledger_rows(lang)}</tbody>
</table>
<p class="key">{t("줄표(—)는 빈칸입니다. 해시를 계산하기 전의 값을 적었습니다.",
"A dash means no entry. Values are shown before hashing.")}</p>
</div>
<div class="note" id="note-{lang}" role="status" aria-atomic="true">
<div class="only">
<p class="eyebrow">{side}</p>
<p class="number"><b>{report["nodes_disagree"]}</b>{t("건이 다릅니다", "differences")}</p>
<h2>{t("3번은 어디 갔을까요?", "Where is the third row?")}</h2>
<p>{t("두 장부에 있는 번호는 1, 2, 4, 5입니다. 3번 거래가 원래 있었는지 알려면 고객의 영수증이 필요합니다.",
"Put all the IDs from A and B together and you get 1, 2, 4 and 5. Neither ledger can tell you whether 3 ever existed.")}</p>
</div>
<div class="both">
<p class="eyebrow">{reveal}</p>
<p class="number"><b>{report["exceptions"]}</b>{t("건을 확인해야 합니다", "cases to review")}</p>
<h2>{t("다시 청구하지 마세요.", "Pause the retry.")}</h2>
<p>{t("고객의 영수증에 <code>charge-3</code>이 찍혀 있습니다. 원래 거래 번호로 결제사에 승인과 취소 내역을 확인하세요.",
"The customer has a receipt for <code>charge-3</code>. Use the original ID to check with the provider for authorizations and reversals.")}</p>
</div>
</div>
</section>
<section class="read">
<h2>{t("왜 3번도 <code>equal</code>일까?", "What does <code>equal</code> mean here?")}</h2>
<p>{t("마지막 열은 A와 B만 비교합니다. 양쪽에 없는 3번도 <code>equal</code>입니다. 영수증과 맞는지는 그 앞의 두 열에 나옵니다.",
"The last column compares A with B. Both lack the same entry, so it says <code>equal</code>. Read the two columns before it to check each server against the receipt.")}</p>
<dl>
<dt>r-003</dt><dd>{t("성공한 결제 한 건이 두 서버에서 함께 빠졌습니다. 누락은 한 건으로 셉니다.", "One payment, missing twice. The client saw a success response.")}</dd>
<dt>r-004</dt><dd>{t("ID는 같습니다. A의 <code>charge-4</code>는 영수증과 맞고 B의 <code>other</code>는 다릅니다.", "Same ID, different contents. A’s <code>charge-4</code> matches the receipt. B’s <code>other</code> differs.")}</dd>
<dt>r-005</dt><dd>{t("A의 본문은 <code>unknown</code>입니다. 영수증이 없으니 결제 결과를 따로 확인하고, 그동안 원본을 보존하세요.", "Only A has a row, with the value <code>unknown</code>. Keep it until you can verify the outcome.")}</dd>
</dl>
<div class="run">
<h3>{t("직접 확인하기", "Run the example")}</h3>
<p>{t("Duet Lab 루트에서 실행하세요. 아래 세 줄은 첫 대조의 차이만 보여 줍니다. 마지막에 네 건이 맞는다는 출력은 별개의 정상 예제입니다.",
"Run this in the Duet Lab root. The three rows below come from the first comparison. The final four matches in the terminal belong to a separate, clean example.")}</p>
<pre class="command"><code>python3 -B examples/acknowledgements.py</code></pre>
<pre class="lines" aria-label="{t("첫 대조의 출력", "First comparison output")}"><code>{result}</code></pre>
</div>
</section>
<footer>
<a href="{link}#Verify-data{suffix}">{t("검증 절차로 돌아가기", "Verification steps")}</a>
<a href="{source}">{t("실제 기록 대조 방법", "Compare your exports")} ↗</a>
<a href="{REPO}examples/acknowledgements.py">{t("예제 소스", "Example source")} ↗</a>
<a href="reply.html?lang={lang}">{t("169번을 다시 보내도 될까요?", "Should we send 169 again?")} →</a>
</footer>
<p class="paper"><strong>Duet Lab</strong> <a href="{SITE}receipts.html?lang={lang}">fjvbn2003.github.io/duet-lab/receipts.html?lang={lang}</a></p>
</article>'''


def render():
    report, lines = observe()
    css = (HERE / "receipts.css").read_text(encoding="utf-8")
    js = (HERE / "receipts.js").read_text(encoding="utf-8")
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{sources.policy(js, css)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Where is r-003? · 결제 r-003은 어디에 있을까? · Duet Lab</title>
<meta name="description" content="Compare two restored ledgers with four payment receipts. 복구한 두 서버에서 함께 사라진 결제 한 건을 영수증으로 찾습니다.">
{sources.ICON_LINK}
<link rel="canonical" href="{SITE}receipts.html">
<style>{css}</style>
</head>
<body><main>{article("en", report, lines)}{article("ko", report, lines)}</main>
<script>{js}</script></body>
</html>
'''


def diagram(lang):
    """The one row a two-way diff omits, for Markdown and print."""
    _, lines = observe()
    ref, _, a, b, verdict = lines[1].split("\t")
    original = dict(incident()["client"][1])[ref].decode("ascii")

    def t(ko, en):
        return ko if lang == "ko" else en

    title = t("영수증은 한 장, 두 장부에는 빈칸", "One receipt. Two empty rows.")
    desc = t(
        "r-003은 고객 영수증에만 있습니다. 양쪽에 모두 없어 서버끼리 비교한 값은 equal입니다.",
        "Both servers lack payment r-003. Their rows compare equal, but the client has a receipt.",
    )

    def label(x, y, text, size=18, *, weight=600, color="#162f47", code=False, align="middle"):
        face = ' font-family="Consolas,Liberation Mono,monospace"' if code else ""
        return (
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{align}"{face}>{escape(text)}</text>'
        )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 300" width="760" height="300" '
        f'role="img" lang="{lang}" aria-labelledby="title desc">',
        f'<title id="title">{title}</title><desc id="desc">{desc}</desc>',
        '<rect width="760" height="300" fill="#f8f8f2"/>',
        '<g font-family="Arial,Apple SD Gothic Neo,Malgun Gothic,sans-serif">',
        label(32, 44, title, 26, weight=700, align="start"),
        '<path fill="#fff4c8" stroke="#ab934b" d="M32 71h200v177'
        + 'l-10 9 -10 -9' * 10 + 'z"/>',
        label(132, 109, t("고객 영수증", "Client receipt"), 19),
        '<path d="M48 127H216M48 216H216" stroke="#887335" stroke-dasharray="5 5"/>',
        label(132, 165, ref, 25, code=True),
        label(132, 192, original, 18, code=True),
        label(132, 239, t("승인", "Acknowledged"), 16, color="#665212"),
        '<path d="M232 175H270V89H292M270 175V261H292" fill="none" stroke="#40596e" stroke-width="2"/>',
        '<path d="M286 82l8 7-8 7M286 254l8 7-8 7" fill="none" stroke="#40596e" stroke-width="2"/>',
    ]
    for i, (server, status) in enumerate((("A", a), ("B", b))):
        cy = 89 + i * 172
        parts.extend([
            f'<rect x="305" y="{cy - 26}" width="419" height="52" rx="4" fill="#fff" stroke="#a4b9c6"/>',
            label(374, cy + 7, t("서버 ", "Server ") + server, 19),
            f'<rect x="452" y="{cy - 18}" width="255" height="36" fill="#fff3eb" '
            'stroke="#b5491f" stroke-width="1.5" stroke-dasharray="5 4"/>',
            label(580, cy + 6, status, 19, color="#893a12", code=True),
        ])
    parts.extend([
        '<path d="M579 116V149M579 201V234" stroke="#557379" stroke-width="2"/>',
        label(374, 181, t("A와 B 비교", "A vs B"), 17),
        '<rect x="452" y="149" width="255" height="52" rx="4" fill="#d8f4ea"/>',
        label(580, 182, verdict, 21, color="#005c50", code=True),
        '</g></svg>',
    ])
    return "\n".join(parts) + "\n"
