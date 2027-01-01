"""Render the bilingual field guide. Use --write to update the tracked HTML."""

import argparse
import json
import re
from html import escape as e
from html import unescape
from pathlib import Path

from markdown_it import MarkdownIt

from . import backup, cases, client_files, download, flow, interrupted, pilot, receipts, reply, rollouts, route
from . import metric_gap, notices, order_43, role_flags, same_data, scans, seaweed, shift, sources
from . import window_metrics, xa

here = Path(__file__).resolve().parent
wiki = sources.WIKI
markdown = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False}).enable(
    "table"
)


def alternate(k, t):
    return f'<span lang="ko" data-lang="ko">{e(k)}</span><span lang="en" data-lang="en">{e(t)}</span>'


def translator(language):
    return lambda ko, en: ko if language == "ko" else en


def icon(key):
    values = {
        "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
        "print": '<path d="M6 17H3V8h18v9h-3M6 8V3h12v5M6 21h12v-8H6zM17 10.5h1"/>',
        "menu": '<path d="M3 5h18M3 12h18M3 19h18"/>',
        "search": '<circle cx="10" cy="10" r="6.7"/><path d="m15 15 5.5 5.5"/>',
        "close": '<path d="M5 5l14 14M19 5 5 19"/>',
        "home": '<path d="m3 11 9-8 9 8m-16-1v11h5v-6h4v6h5V10"/>',
        "copy": '<rect x="9" y="8" width="12" height="13" rx="2"/><path d="M15 5V3H3v13h3"/>',
        "check": '<path d="m4 12 5 5L20 6"/>',
        "db": '<ellipse cx="12" cy="5.5" rx="8" ry="3.5"/><path d="M4 5.5v13a8 3.5 0 0 0 16 0v-13M4 12a8 3.5 0 0 0 16 0"/>',
        "move": '<path d="M4 12h16m-6-6 6 6-6 6"/>',
        "prev": '<path d="M20 12H4m6-6-6 6 6 6"/>',
        "help": '<circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.6 2.6 0 1 1 3.8 2.3c-1 .5-1.2 1-1.2 2.1m0 3v.1"/>',
    }
    return f'<svg class="ico" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{values[key]}</svg>'


def anchor(url, title):
    return f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer">{e(title)}</a>'


def link(match, suffix):
    href = unescape(match[1])
    target = sources.local_target(href, suffix)
    if target.startswith("#"):
        return f'<a href="{e(target)}">'
    sources.link(href)
    return '<a target="_blank" rel="noopener noreferrer" href="' + e(href) + '">'


def code(match, lang):
    t = translator(lang)
    body = match[2].removesuffix("\n")
    label = t("명령 복사", "Copy code") if match[1] == "sh" else t("양식 복사", "Copy form")
    return f'''<div class="listing"><div class="code-actions"><span>{"Bash" if match[1] == "sh" else "TXT"}</span><button type="button" class="copy" data-done="{t("복사 완료", "Copied")}" data-note="{t("선택한 내용을 복사하세요", "Copy the selection")}" data-default="{label}">{icon("copy")}<span aria-live="polite">{label}</span></button></div><pre tabindex="0" aria-label="{t("명령 또는 서식", "Commands or form")}"><code>{body}</code></pre></div>'''


def render(text, lang):
    t = translator(lang)
    suffix = t("-KO", "")
    out = markdown.render(text)
    out = re.sub('<a href="([^"]+)">', lambda m: link(m, suffix), out)
    out = re.sub(
        r'<pre><code class="language-(sh|text)">(.*?)</code></pre>',
        lambda m: code(m, lang),
        out,
        flags=re.S,
    )
    index = [0]

    def table(m):
        index[0] += 1
        label = t("데이터 표", "Data table") + " " + str(index[0])
        return (
            '<div class="table" tabindex="0" role="region" aria-label="' + label + '">' + m[0] + "</div>"
        )

    return re.sub("<table>.*?</table>", table, out, flags=re.S)


def rollout(t):
    """Show both hosts at every stop, including the return trip."""
    new = t("새 버전", "New")
    states = rollouts.steps(t)
    trial = json.loads((here.parent / "examples/upgrade-rc2.json").read_text(encoding="utf-8"))

    def printed_path(host, release):
        pin = trial["archive_sha256"][release]
        if not re.fullmatch(r"[0-9a-f]{64}", pin):
            raise ValueError("Missing tar digest in the rollout record.")
        return f"<span>{host} <code>…/versions/{pin[:12]}…</code></span>"

    buttons, notes = [], []
    for i, (a, b, title, note) in enumerate(states):
        left, right = ("RC2" if value == "RC2" else new for value in (a, b))
        description = f"{title}. A {left}, B {right}"
        buttons.append(
            f'<div data-select="{i}" data-description="{e(description)}">'
            f'<span>{i + 1}</span>'
            f'<span data-build="{a}">{left}</span><span data-build="{b}">{right}</span></div>'
        )
        active = trial["selections"][i]["selected"]
        paths = "".join(printed_path(host, version) for host, version in zip("AB", active))
        notes.append(
            f'<div data-note="{i}"><p><strong>{i + 1}. {e(title)}</strong> {e(note)}'
            f'<span class="selected-paths">{paths}</span></p>'
            f'{rollouts.comparison(t, active)}</div>'
        )
    return f"""<figure class="rollout" data-step="0">
 <figcaption>{t("어느 서버가 새 버전일까요?", "Which host has switched?")}
  <span>{t("번호를 누르거나 ← →와 Enter를 쓰세요", "Choose a number or use ← → and Enter")}</span></figcaption>
 <div class="host-track">
  <div aria-hidden="true"><span></span><span>A</span><span>B</span></div>
  <div class="host-stops" role="group" aria-label="{t("교체와 롤백 단계", "Update and rollback steps")}">
   {''.join(buttons)}
  </div>
 </div>
 <div class="rollout-notes" role="status" aria-atomic="true">{''.join(notes)}</div>
 <div class="path-key"><code>deploy compare</code> {t("결과가 0이면 두 기록 모두 승인본과 일치합니다. 1이면 차이가 있습니다.", "returns 0 when both reports match, 1 when either differs.")}</div>
 <div class="path-key">{t("실습 경로는 줄여 썼습니다. 설치할 때는 승인한 해시 64자리 전체를 대조하세요.", "Trial paths are abbreviated. Check all 64 hex digits against the approved digest when installing.")}</div>
</figure>"""


def ledger(t):
    return f'''<div class="ledger">
  <div class="ledger-nav">
    <div class="tabs" role="group" aria-label="{t("복원할 시점", "Choose a recovery point")}">
      <button data-backup="first" type="button" aria-pressed="true">{t("첫 백업", "First backup")}</button>
      <button data-backup="new" type="button" aria-pressed="false">{t("새 백업", "Fresh backup")}</button>
    </div><span>{t("예시 데이터", "Example data")}</span>
  </div>
  <div class="hosts" data-state="first">
    <section class="host a">
     <h2><span>A</span>{t("원본", "Original")}</h2>
     <div class="paper"><p>{t("주문 42", "Order 42")}{icon("check")}</p><p>{t("주문 43", "Order 43")}{icon("check")}</p></div>
    </section>
    <div class="channel" aria-hidden="true"><span>{icon("db")}</span></div>
    <section class="host b">
     <h2><span>B</span>{t("복원본", "Restored")}</h2>
     <div class="paper"><p>{t("주문 42", "Order 42")}{icon("check")}</p><p class="missing">{t("주문 43", "Order 43")}<span>{t("누락", "Missing")}</span></p><p hidden class="present">{t("주문 43", "Order 43")}{icon("check")}</p></div>
    </section>
  </div>
  <div class="outcome" role="status">
    <p class="early">{t("첫 백업은 주문 43을 받기 전에 만들었습니다.", "The first backup predates order 43.")}</p>
    <p hidden class="latest">{t("새 백업에는 주문 42와 43이 모두 들어 있습니다.", "The fresh backup includes orders 42 and 43.")}</p>
  </div>
 </div>'''


def homepage(t, suffix, title):
    hero = t(
        "첫 백업이 끝난 뒤 주문 43번이 들어왔습니다. 두 파일 모두 검사에 통과했지만 43번은 새 백업에만 있습니다.",
        "Order 43 arrived after the first backup. Both snapshots pass their checks. Only the second contains order 43.",
    )
    cta = t("주문 두 건 직접 복원하기", "Restore both orders")
    return f"""<h1 tabindex="-1">{e(title)}</h1>
 <p class="intro">{hero}</p>
 {ledger(t)}
 <div class="start"><a class="primary" href="#First-restore{suffix}">{cta}{icon("move")}</a><a href="#Choose-a-tool{suffix}">{t("도구 12개 비교하기", "Compare 12 tools")}</a></div>
 <section class="caution"><h2>{t("장애가 나면 쓰기 전환을 보류하세요", "Pause before changing writers")}</h2>
 <p>{t("서비스 노드는 A와 B 두 대입니다. 운영자가 기존 쓰기 경로를 차단하고 요청별로 데이터를 대조한 뒤 복구를 승인합니다.", "Use two service nodes, A and B. An operator isolates the old writer, checks both copies against accepted requests and approves recovery.")}</p>
 <a href="#Recovery-decisions{suffix}">{t("장애 시 확인 순서", "Review the recovery checklist")}</a></section>
 <p class="online"><a href="#Visual-drills{suffix}">{t("그림으로 보는 복구 사례 12개", "12 illustrated recovery cases")}</a> · {anchor(cases.public(t("ko","en")), t("사례 모음", "Case library"))} · {anchor(wiki, t("GitHub Wiki 원문", "Original Wiki"))} · {anchor("https://fjvbn2003.github.io/duet-lab/" + t("?lang=ko", ""), t("브라우저 실습", "Web exercises"))}</p>"""


def build(pages):
    editions = sources.validate(pages)
    homes = sources.projects()
    extra = sources.project_chapters(homes, pages)
    headings = re.findall(r"^## (.*)$", pages["Home"], re.M)
    rev = sources.identity(pages)
    cases_digest = sources.identity(homes)
    tools = sorted(homes)
    drawings = flow.records()
    sections = []
    side = []
    for lang, entries in editions.items():
        t = translator(lang)
        suffix = t("-KO", "")
        H = "Home" + suffix
        home_title = t("처음으로", "Overview")
        labels = {
            "First-restore": t("시작하기", "Getting started"),
            "Client-rollout": t("설치와 복원", "Deployment and restore"),
            "Recovery-decisions": t("장애 대응", "Incident response"),
            "Contributing": t("참여하기", "Contributing"),
        }
        group = t("첫 화면", "Overview")
        sections.append(
            f'<article tabindex="-1" id="{H}" lang="{lang}" data-lang="{lang}" data-group="{group}">{homepage(t, suffix, t(*headings))}</article>'
        )
        menu = f'<a href="#{H}" class="overview">{icon("home")}{home_title}</a>'
        entries = entries + [(name, name + suffix) for name in tools]
        labels[tools[0]] = t("도구별 사례", "Tool cases")
        for j, (title, slug) in enumerate(entries):
            key = slug.removesuffix("-KO")
            if key in labels:
                group = labels[key]
                menu += f"<h2>{group}</h2>"
            menu += f'<a href="#{slug}">{e(title)}</a>'
            original = ""
            if slug in extra:
                question, text = extra[slug]
                title = key + " · " + question
                original = f' data-source="{sources.OWNER}/{key}/wiki"'
            else:
                top = pages[slug].split("\n\n", 2)
                text = top[2].rsplit("\n\n---\n\n", 1)[0]
            if key == "SQLite-transfer":
                before, after = text.split(sources.interrupted_link(lang))
                # Start the long transfer, the two checks and the interruption diagram
                # on fresh sheets so that a shell block never spans two pages.
                practice, question = render(before, lang).rsplit("<h3>", 1)
                step = '<h2 class="sheet">'
                practice = re.sub(r"<h3>(?=[23]\. )", step, practice)
                section = "SQLite-stop" + suffix
                jump = t("전송이 끊겼다면 남은 파일부터 확인하세요.", "Transfer interrupted? Check which files are on B.")
                first, rest = practice.split("</p>", 1)
                practice = first + f'</p><p class="online"><a href="#{section}">{jump}</a></p>' + rest
                heading = f'<h2 class="sheet" id="{section}" data-section tabindex="-1">'
                doc = practice + heading + question + interrupted.figure(lang) + render(after, lang)
            else:
                doc = render(sources.chapter_text(slug, text), lang)
            doc = doc.replace("<h3>", "<h2>").replace("</h3>", "</h2>")
            if key == "First-restore":
                title_text = t(
                    "같은 DB를 두 번 백업하면 어느 쪽을 쓸 수 있나요?",
                    "Can I use either backup of the same database?",
                )
                intro, rest = doc.split(f"<h2>{title_text}</h2>")
                story, rest = rest.split("</p>", 1)
                section = "Same-data" + suffix
                heading = f'<h2 class="sheet" id="{section}" data-section tabindex="-1">{title_text}</h2>'
                doc = intro + heading + story + "</p>" + same_data.drill(lang) + rest
            if key == "Client-rollout":
                first, rest = doc.split("</p>", 1)
                signed_title = t("두 파일이 모두 A에서 왔다면", "What if both files came from A?")
                intro, rest = rest.split(f"<h2>{signed_title}</h2>")
                story, rest = rest.split("</p>", 1)
                section = "Signed-clients" + suffix
                heading = f'<h2 class="sheet" id="{section}" data-section tabindex="-1">{signed_title}</h2>'
                doc = (first + "</p>" + rollout(t) + intro + heading + story + "</p>"
                       + rollouts.signed(t, lang) + rest)
                question = t("종료 코드가 둘 다 1인데 어느 쪽이 바뀌었을까요?",
                             "Both commands exited with 1. Which host switched?")
                intro, rest = doc.split(f"<h2>{question}</h2>")
                first, rest = rest.split("</p>", 1)
                section = "Switch-output" + suffix
                heading = f'<h2 class="sheet" id="{section}" data-section tabindex="-1">{question}</h2>'
                record = json.loads((here.parent / "examples/switch-output.json").read_bytes())
                doc = (intro + heading + first + "</p>"
                       + rollouts.switch_output(t, lang, record) + rest)
                files_title = t("pgduet 두 개가 모두 0.1.0이라면", "Both copies say pgduet 0.1.0")
                intro, rest = doc.split(f"<h2>{files_title}</h2>")
                story, rest = rest.split("</p>", 1)
                section = "Identify-files" + suffix
                heading = f'<h2 class="sheet" id="{section}" data-section tabindex="-1">{files_title}</h2>'
                poster = f'<figure class="client-files">{client_files.diagram(lang)}</figure>'
                doc = intro + heading + story + "</p>" + poster + rest
            if key == "Operations":
                # Keep the two diagrams and the rollout checklist on separate sheets.
                for page in (
                    t("B에서 공간을 비웠는데도 파일을 쓸 수 없습니다", "B still refuses writes after freeing disk space"),
                    t("지표 하나로 판단하기 어려운 세 가지 경우", "Three checks that need a closer look"),
                ):
                    cut = f"<h2>{page}</h2>"
                    sources.require(doc.count(cut) == 1, "Check the Operations print layout.")
                    doc = doc.replace(cut, f'<h2 class="sheet">{page}</h2>')
                roles_title = t("두 서버가 모두 주 서버로 보입니다", "Both targets say primary")
                intro, rest = doc.split(f"<h2>{roles_title}</h2>")
                story, rest = rest.split("</p>", 1)
                section = "Pair-roles" + suffix
                heading = f'<h2 class="sheet" id="{section}" data-section tabindex="-1">{roles_title}</h2>'
                doc = intro + heading + story + "</p>" + role_flags.drill(lang) + rest
                title_text = t("불일치가 해제됐습니다. B는 돌아왔을까요?", "Mismatch closed. Is B back?")
                intro, rest = doc.split(f"<h2>{title_text}</h2>")
                story, rest = rest.split("</p>", 1)
                section = "Role-notices" + suffix
                heading = f'<h2 class="sheet" id="{section}" data-section tabindex="-1">{title_text}</h2>'
                doc = intro + heading + story + "</p>" + notices.drill(lang) + rest
            if slug in extra:
                art = flow.diagram(key, drawings[key], question, lang, standalone=True, prefix=slug+"-")
                quick, rest = doc.split("</p>", 1)
                doc = quick + "</p>" + art + rest
                label = t("실험 결과와 기존 방식 비교", "View the results and alternatives")
                doc += f'<p class="online">{anchor(cases.public(lang, key), label)}</p>'
            prev = entries[j - 1] if j else (home_title, H)
            following = entries[j + 1] if j + 1 < len(entries) else (home_title, H)
            step = f'<div class="pager"><a href="#{prev[1]}">{icon("prev")}{e(prev[0])}</a><a href="#{following[1]}">{e(following[0])}{icon("move")}</a></div>'
            sections.append(
                f'<article tabindex="-1" id="{slug}" lang="{lang}" data-lang="{lang}" data-group="{group}"{original}><h1 tabindex="-1">{e(title)}</h1>{doc}{step}</article>'
            )
        side.append(f'<div class="chapters" lang="{lang}" data-lang="{lang}">{menu}</div>')
    css = (here / "handbook.css").read_text(encoding="utf-8")
    js = (here / "handbook.js").read_text(encoding="utf-8")
    policy = sources.policy(js, css)
    page = f'''<!doctype html>
<html lang="ko"><head><meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="wiki-sha256" content="{rev}">
<meta name="projects-sha256" content="{cases_digest}">
<meta name="referrer" content="no-referrer">
<meta name="description" content="두 노드의 복구를 실습하는 Duet Lab 한영 안내서입니다. 주문 두 건을 직접 복원하고 도구별 사례 12개와 수동 복구 조건을 검색하세요.">
{sources.ICON_LINK}
<link rel="canonical" href="{sources.SITE}guide.html">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Duet Lab 운영 가이드</title><style>{css}</style></head>
<body>
<a class="skip" href="#read">{alternate("본문 바로가기", "Skip to article")}</a>
<header><div class="bar">
<a href="#Home-KO" id="brand"><svg class="mark" aria-hidden="true" viewBox="0 0 44 36">
   <path d="M4 5h9c16 0 14 26 27 26M4 31h9C29 31 27 5 40 5" fill="none" stroke="#1752ce" stroke-width="6" stroke-linecap="round"/>
   <circle cx="4" cy="5" r="4" fill="#132947"/><circle cx="40" cy="5" r="4" fill="#132947"/>
 </svg>Duet Lab</a>
<span class="title">{alternate("운영 가이드", "Field guide")}</span>
<div class="actions">
<a class="action" href="#Home" id="language">{icon("globe")}<span lang="en">English</span></a>
<button class="action" type="button" id="print">{icon("print")}{alternate("인쇄", "Print")}</button>
<button class="action" type="button" id="menu" aria-controls="panel" aria-expanded="false">{icon("menu")}{alternate("목차", "Contents")}</button>
</div></div></header>
<noscript><div class="fallback">
<p lang="ko"><a href="#Home-KO">한국어</a> · 스크립트가 꺼져 있어 모든 페이지가 열려 있습니다. 브라우저의 찾기 기능으로 검색하세요. ZIP을 풀었다면 <code>duet-lab/docs/cases/ko/index.html</code>에서 사례 12개를 열 수 있습니다.</p>
<p lang="en"><a href="#Home">English</a> · Scripts are off. All chapters are open. Use Find in your browser to search. In the extracted ZIP, open <code>duet-lab/docs/cases/index.html</code> for all 12 cases.</p>
</div></noscript>
<div class="frame">
<aside id="panel">
<div id="finder"><label for="query">{icon("search")}<input id="query" type="search" autocomplete="off" spellcheck="false" aria-label="문서 검색" placeholder="문서 검색"></label><button data-reset type="button" id="reset" hidden>{icon("close")}{alternate("지우기", "Clear")}</button></div>
<div id="found" role="status" hidden></div>
<nav aria-label="목차" id="contents">{"".join(side)}</nav>
<div class="stamp">
<div>{alternate("문서 버전", "Guide version")}</div>
<a target="_blank" rel="noopener noreferrer" href="https://github.com/fjvbn2003/duet-lab/tree/main/wiki" title="SHA-256 {rev}">{alternate("문서 원본", "Source")} · {rev[:10]}</a>
<a target="_blank" rel="noopener noreferrer" href="https://github.com/fjvbn2003/duet-lab/tree/main/handbook/projects" title="SHA-256 {cases_digest}">{alternate("도구별 사례", "Tool cases")} · {cases_digest[:10]}</a>
</div>
</aside>
<main id="read">
<div class="location"><span id="topic"></span><a id="save" href="guide.html" download="Duet-Wiki.html" hidden>{alternate("오프라인 저장", "Save offline")}</a><a id="source" href="{wiki}" rel="noopener noreferrer" target="_blank">{alternate("GitHub 원문", "View on GitHub")}</a></div>
{"".join(sections)}
<footer><a id="download" href="guide.html" download="Duet-Wiki.html" hidden>{alternate("안내서 저장", "Save this guide")}</a>{alternate("이 문서의 검색과 예시 전환은 오프라인에서 동작합니다. ↗ 표시는 인터넷 연결이 필요한 링크입니다.", "Search and the backup example work offline. Links marked ↗ require a connection.")}</footer>
</main>
</div>
<script>{js}</script></body></html>
'''

    sources.check_render(pages, page, homes=homes)
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the guide, download page, worksheet, case pages, diagrams, walkthroughs and sitemap after validation")
    args = parser.parse_args()
    dest = sources.ROOT / "docs/guide.html"
    try:
        pages = sources.read(sources.ROOT / "wiki")
        page = build(pages).encode("utf-8")
        files = cases.render(pages, markdown.renderInline)
        case_count = len(files) - 1
        files.update(flow.render())
        for lang in ("en", "ko"):
            files[f"identify.{lang}.svg"] = client_files.diagram(lang)
            files[f"rollout.{lang}.svg"] = rollouts.diagram(lang)
            files[f"interrupted.{lang}.svg"] = interrupted.diagram(lang)
            files[f"two-requests.{lang}.svg"] = same_data.poster(lang)
            files[f"receipts.{lang}.svg"] = receipts.diagram(lang)
            files[f"seaweed-scan.{lang}.svg"] = seaweed.diagram(lang)
            files[f"metric-gap.{lang}.svg"] = metric_gap.diagram(lang)
            files[f"window-metrics.{lang}.svg"] = window_metrics.diagram(lang)
            files[f"notice.{lang}.svg"] = notices.poster(lang)
            files[f"role-flags.{lang}.svg"] = role_flags.poster(lang)
        files["route.html"] = route.render()
        files["xa.html"] = xa.render()
        files["receipts.html"] = receipts.render()
        files["backup.html"] = backup.render()
        files["reply.html"] = reply.render()
        files["shift.html"] = shift.render()
        files["scans.html"] = scans.render()
        files["pilot.html"] = pilot.render(pages)
        files["download.html"] = download.render()
        files["identify.html"] = client_files.render()
        files["order-43.html"] = order_43.render()
        sources.require(
            not dest.is_symlink() and dest.resolve() == dest
            and (not dest.exists() or (dest.is_file() and dest.stat().st_nlink == 1)),
            "Refusing a linked file at docs/guide.html.",
        )
        if args.write:
            dest.write_bytes(page)
        elif not dest.is_file() or dest.read_bytes() != page:
            parser.error("Guide output differs. Rebuild with python -m handbook.build --write.")
        cases.publish(files, write=args.write)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Checked {len(page):,} bytes in docs/guide.html, {case_count} case pages, 24 tool diagrams, two rollout diagrams, two backup diagrams, two request diagrams, two receipt diagrams, two SeaweedFS diagrams, six monitoring diagrams, the file drill, the order 43 worksheet, the shift workbook, the walkthroughs, the download page, the client file check and diagrams, the worksheet and the sitemap.")


if __name__ == "__main__":
    main()
