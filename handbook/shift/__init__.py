"""Build one portable workbook from the same inputs as the CLI and existing pages."""

import json
from html import escape as h
from pathlib import Path

from ..sources import ICON_LINK, SITE, policy
from . import evidence, pictures, scenes

HERE = Path(__file__).parent
icons = {
    "print": "M6 8V3h12v5M6 17H3V9h18v8h-3M6 14h12v7H6z M17 11.5h1",
    "next": "M4 12H20M13 5l7 7-7 7",
    "prev": "M20 12H4m7-7-7 7 7 7",
    "external": "M6 18 18 6M7 6h11v11",
    "sheet": "M8 3h7l5 5v13H5V3h3M14 4v5h5m-10 4h7m-7 4h5",
    "retry": "M4 10a8 8 0 1 1 1 6 M4 4v6h6",
    "list": "M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11",
}


def ic(k):
    return f'<svg class="icon" width="20" height="20" fill="none" viewBox="0 0 24 24" aria-hidden="true"><path stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="{icons[k]}"/></svg>'


brand = """<svg class="brand" width="42" height="40" viewBox="0 0 44 40" fill="none" aria-hidden="true"><path d="M4 6h6C23 6 21 34 34 34h6" stroke="#006752" stroke-width="5.3"/><path d="M4 34h6C23 34 21 6 34 6h6" stroke="#163b36" stroke-width="5.3"/><circle cx="37" cy="20" r="3.4" fill="#c64b26"/></svg>"""


def sheet(lang, chapters, records):
    ko = lang == "ko"
    # The timeline, print sheet and both translations share the same two readings.
    times = records[0]["selected_kst_2026_12_31"]
    why = chapters[0]["why"].format(up=times[1][0], down=times[3][0])
    chapters = [dict(chapters[0], why=why), *chapters[1:]]

    def t(a, b):
        return a if ko else b

    other = t("en", "ko")
    title = t("교대 수첩", "Shift notes")
    print_text = t("두 장 인쇄", "Print two sheets")

    def nav(n, c):
        return f'<a href="#{lang}-{n + 1}" data-case="{n}"><span>{n + 1:02d}</span>{h(c["name"])}<i aria-hidden="true"></i></a>'

    def illustration(i, c, r):
        x = int(r)
        kind = "back" if r else "front"
        caption = h(c["head"] if r else c["cover"])
        return f'''<figure class="{kind}">
      <div class="drawing" role="img" aria-label="{h(c["alt"][x])}">{pictures.draw(ko, i, r, records[i])}</div>
      <figcaption>{caption}</figcaption>
    </figure>'''

    def chapter(n, c):
        i = n + 1
        question = h(c["title"])
        answer = h(c["answer"])
        source = (
            h(c["source"])
            .replace(
                "python3 examples/acknowledgements.py",
                "<code>python3 examples/acknowledgements.py</code>",
            )
            .replace("\n\n", "<br>")
        )
        action = h(c["action"])
        next_button = t("다음 사례", "Next case") if i < 5 else t("인계 메모", "Handover")
        js = f'data-next="{i}"'
        reveal = f"{lang}-more-{i}"
        text = json.dumps(records[n], indent=2, ensure_ascii=False)
        return f'''<article id="{lang}-{i}" aria-labelledby="{lang}-title-{i}" data-item="{n}">
     <div class="spread">
      <div class="plate">
       <div class="locator"><span>{t("관찰 기록", "FIELD RECORD")}</span> <span>{i:02d} / 05</span></div>
       {illustration(n, c, False)}{illustration(n, c, True)}
      </div>
      <div class="story">
       <p class="topic">{h(c["small"])}</p>
       <h2 tabindex="-1" id="{lang}-title-{i}">{question}</h2>
       <p class="prompt">{h(c["prompt"])}</p>
       <button class="toggle js" aria-expanded="false" aria-controls="{reveal}" type="button">
        <span class="open-label">{ic("sheet")}{action}</span>
        <span class="shut-label">{ic("retry")}{t("처음 화면 다시 보기", "See the first view")}</span>
       </button>
       <div class="answer" id="{reveal}">
        <h3>{answer}</h3><p>{h(c["why"])}</p>
        <h4>{t("다음 당직자에게", "For the next shift")}</h4><p>{h(c["next"])}</p>
       </div>
      </div>
     </div>
     <div class="under">
      <details><summary>{ic("list")}{t("시험 조건과 측정값", "Test conditions and data")}</summary>
       <div class="details-body"><p>{source}</p><pre tabindex="0" aria-label="{t("측정값", "Measurements")}">{h(text)}</pre></div>
      </details>
      <a class="more" href="{SITE + h(c["url"])}" target="_blank" rel="noopener noreferrer">{h(c["link"])}{ic("external")}</a>
      <div class="moves js">{f'<button class="prev" aria-label="{t("이전 사례", "Previous case")}" type="button">{ic("prev")}</button>' if n else ""}
       <button class="next" type="button" {js}>{next_button}{ic("next")}</button>
      </div>
     </div>
    </article>'''

    def paper(side):
        lead = (
            t("먼저 보이는 것", "First look")
            if not side
            else t("기록을 펼친 뒤", "What the records show")
        )
        intro = (
            t(
                "이 장만 먼저 나눠 주세요. 무엇을 더 확인할지 여백에 적으세요.",
                "Pass out this sheet first. Write down one more thing you would check.",
            )
            if not side
            else t(
                "두 번째 장은 답을 나눈 뒤에 펼치세요. 각기 다른 실험에서 얻은 기록입니다.",
                "Unfold the second sheet after the discussion. Each row is a separate exercise.",
            )
        )

        def row(n, c):
            top = h(c["title"] if not side else c["answer"])
            bottom = h(c["prompt"] if not side else c["why"])
            follow = (
                '<div class="ruled"></div>' if not side else '<p class="pen">' + h(c["next"]) + "</p>"
            )
            return f"""<section class="print-row">
           <div class="pic">{pictures.draw(ko, n, side, records[n])}</div>
           <div class="lines"><p class="strap">{n + 1:02d} / {h(c["small"])}</p><h3>{top}</h3><p>{bottom}</p>{follow}</div>
         </section>"""

        return f"""<div class="page">
       <div class="print-title">{brand}<strong>Duet Lab</strong> / {title}<span>{lead} &nbsp; {int(side) + 1} / 2</span></div>
       <p class="print-intro">{intro}</p>
       {"".join(row(i, c) for i, c in enumerate(chapters))}
       <div class="last"><span>{t("격리 실험 · 서비스 전환 전 운영자 승인 필요", "Isolated trials · A service cutover needs operator approval")}</span><span>fjvbn2003.github.io/duet-lab</span></div>
    </div>"""

    def end():
        return f"""<section class="end js" data-item="5">
    <p class="topic">{t("두 노드 운영 · 인계 메모", "Two nodes · Handover")}</p>
    <h2 tabindex="-1">{t("교대 전에 남길 다섯 줄", "Five notes for the next shift")}</h2>
    <p>{t("열어 본 기록에는 표시가 있습니다. 실제 작업은 각 서버의 상태와 별도 승인 기록을 확인한 후에 진행하세요.", "A mark means you opened that record. Verify the actual servers and the operator’s approval before taking action.")}</p>
    <ol>{"".join(f'<li><a href="#{lang}-{i + 1}" data-go="{i}">{i + 1:02d} {h(c["name"])} {ic("external")}</a><span>{h(c["next"])}</span></li>' for i, c in enumerate(chapters))}</ol>
    <div class="end-actions"><button type="button" class="restart">{ic("retry")}{t("처음부터", "Start over")}</button><button type="button" class="paper-launch">{ic("print")}{print_text}</button></div></section>"""

    return f'''<div lang="{lang}" data-language="{lang}" data-title="{title} · Duet Lab">
    <div class="screen"><div class="top"><h1>{brand}<b>Duet Lab</b><span>{title}</span></h1>
      <div class="tools"><button class="paper-launch js" type="button" title="{print_text}">{ic("print")}<span>{print_text}</span></button>
        <a class="switch" href="#{other}-1" hreflang="{other}" lang="{other}">{t("English", "한국어")}</a></div></div>
    <nav aria-label="{t("사례", "Cases")}">{"".join(nav(i, c) for i, c in enumerate(chapters))}</nav>
    {"".join(chapter(i, c) for i, c in enumerate(chapters))}{end()}
    <footer><div><b>{t("연습용", "Practice")}</b> {t("각 장면은 별개의 실험입니다. 이 파일은 서버에 접속하지 않습니다.", "Five separate experiments. This file makes no connections to your servers.")}</div>
      <a class="save" hidden href="shift.html" download="Duet-Shift.html">{t("이 수첩 저장", "Save this workbook")}</a>
      <span class="network">{t("↗ 표시된 실습은 온라인에서 열립니다.", "Links marked ↗ open online.")}</span></footer>
    <p class="sr" role="status" aria-atomic="true"></p></div>
    <div class="paper">{paper(False)}{paper(True)}</div>
 </div>'''


def render():
    records = evidence.records()
    css = (HERE / "handout.css").read_text(encoding="utf-8").strip()
    # Stagger the drawings without inline style attributes. The page hashes all CSS.
    css += "\n" + "".join(f".d{i}{{--t:{10 * i}ms}}" for i in range(50))
    js = (HERE / "turn.js").read_text(encoding="utf-8").strip()
    return f'''<!doctype html>
<html lang="ko"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="{policy(js, css)}">
<meta name="description" content="Five two-node handover exercises. Read the logs, check the restored orders and print a worksheet with answers. 교대 전에 확인할 다섯 가지 기록.">
<title>교대 수첩 · Shift notes · Duet Lab</title>
<link rel="canonical" href="{SITE}shift.html">
{ICON_LINK}
<style>{css}</style></head>
<body><main>{sheet("ko", scenes.ko, records)}{sheet("en", scenes.en, records)}</main>
<script>{js}</script></body></html>
'''
