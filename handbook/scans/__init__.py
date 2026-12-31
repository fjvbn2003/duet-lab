"""Build the A-to-B file drill and its printable answer sheet."""
import json
from html import escape
from pathlib import Path

from duet_lab.sources import read_pins

from ..cases import LOGO
from ..sources import ICON_LINK, ROOT, SITE, policy
from .records import MODES, read

HERE = Path(__file__).parent
REPO = "https://github.com/fjvbn2003/duet-lab/blob/main/"
MODES_KO = ("계속 실행", "초기 강제 종료", "중간 강제 종료", "후기 강제 종료", "종료 요청")
MODES_EN = ("Keep running", "Kill early", "Kill midway", "Kill late", "Request stop")


def measured(groups, lang):
    """Each number has two independent reads. Include the actual IDs for both."""
    def t(ko, en):
        return ko if lang == "ko" else en

    modes = t(MODES_KO, MODES_EN)
    body = []
    for i, group in enumerate(groups):
        how = t("통신 단절", "Link cut") if group["isolation"] == "link_cut" else t("동기화 중단", "Sync paused")
        label = f'{group["hosts"].split(" x ")[1]} · {group["runtime"]} · {how}'
        cells = []
        for j, run in enumerate(group["runs"]):
            first, second = run["b_after"]
            cells.append(
                f'<td data-set="{i}" data-mode="{run["mode"]}" data-lang="{lang}" '
                f'data-started="{run["started"]}" data-scans="{json.dumps(run["b_after"])}" '
                f'data-before="{json.dumps(run["b_before"])}" data-log="{json.dumps(run["visible_ids"])}">'
                f'<span class="compact">{modes[j]}</span><b>{len(first)} / {len(second)}</b></td>'
            )
        body.append(f'<tr><th scope="row">{label}</th>{"".join(cells)}</tr>')
    heads = "".join(f'<th scope="col">{v}</th>' for v in modes)
    return f'''<table>
<caption>{t("B에서 읽은 파일 수 · 첫 조회 / 재조회", "Files read on B · First read / Second read")}</caption>
<thead><tr><th scope="col">{t("환경과 중단 방법", "Environment and interruption")}</th>{heads}</tr></thead>
<tbody>{"".join(body)}</tbody></table>'''


def sheet(lang, groups):
    def t(ko, en):
        return ko if lang == "ko" else en

    modes = t(MODES_KO, MODES_EN)
    names = (t("B의 동기화 중단", "Pause sync on B"), t("두 서버 통신 단절", "Cut the link"))
    title = t("B에서 몇 개를 읽었을까?", "How many files could B read?")
    stage = t(("재개 전", "첫 조회", "재조회"), ("Before", "First read", "Second read"))
    link = f"{SITE}scans.html?lang={lang}"
    detail = REPO + "docs/seaweed" + t(".ko", "") + ".md"
    home = REPO + "examples/seaweed-operations.json"
    options = "".join(
        f'<label><input type="radio" name="condition-{lang}" value="{mode}"'
        f'{" checked" if mode == "early" else ""}><span>{modes[i]}</span></label>'
        for i, mode in enumerate(MODES)
    )
    steps = "".join(
        f'<button type="button" data-index="{i}" aria-pressed="{str(i == 1).lower()}">{label}</button>'
        for i, label in enumerate(stage)
    )

    def lane(num):
        # The two rows are separate trials. A marker shows what was interrupted.
        path = (
            '<path d="M14 18h10m18 0h8"/><path class="break" d="M30 12v12m6-12v12"/>'
            if not num else
            '<path d="M14 18h10m18 0h8"/><path class="break" d="m27 12 12 12m0-12L27 24"/>'
        )
        icon = f'''<svg aria-hidden="true" width="64" height="36" viewBox="0 0 64 36">
<g fill="none" stroke="currentColor" stroke-width="2">
<rect x="1" y="9" width="13" height="18" rx="2"/><rect x="50" y="9" width="13" height="18" rx="2"/>
<path d="M4 14h7m42 0h7M4 22h4m45 0h4"/>{path}</g></svg>'''
        return f'''<div class="lane" data-row="{num}" aria-hidden="true">
<div class="who">{icon}<span>{names[num]}</span></div>
<div class="strip"></div>
<strong class="total"></strong>
</div>'''

    number = t("A에 쓴 파일 12개", "12 files written on A")
    choices = "".join(f"<span>{i}</span>" for i in range(1, 13))
    return f'''<article lang="{lang}" data-title="{escape(title)}">
<header><a href="{SITE}?lang={lang}" aria-label="Duet Lab">{LOGO}Duet Lab</a>
<div class="bar"><a class="save" href="scans.html" download="Duet-Files-12.html" hidden>{t("오프라인 저장", "Save offline")}</a>
<button type="button" class="paper">{t("인쇄", "Print")}</button>
<button type="button" class="lang" lang="{t("en","ko")}">{t("English", "한국어")}</button></div></header>
<p class="overline">SeaweedFS 3.85 <span>·</span> {t("두 서버 실험", "Two-host trial")}</p>
<h1>{title}</h1>
<p class="lead">{t("한 번은 B의 동기화를 멈췄고, 다른 한 번은 두 서버의 통신을 끊었습니다. A에 파일 12개를 쓴 뒤, 다시 연결하기 전 B에서 읽힌 건 두 번 다 1번과 2번뿐이었습니다.", "In one trial we paused sync on B. In another we cut the link between the servers. We wrote twelve files on A in each trial. Before reconnecting, B could read only files 1 and 2.")}</p>
<section class="exercise" hidden aria-label="{t("기록 비교", "Compare recordings")}">
<fieldset><legend>{t("A에서 한 일", "Action on A")}</legend><div class="modes">{options}</div></fieldset>
<div class="frame">
<div class="frame-head"><b>{number}</b><span class="log"></span></div>
{lane(0)}{lane(1)}
<div class="key"><span>{t("번호가 보이면 본문을 읽은 파일", "Numbered files were readable")}</span><span class="dash">{t("빗금은 읽지 못한 파일", "Hatching marks unread files")}</span></div>
</div>
<div class="steps">
<div role="group" aria-label="{t("조회 시점", "Reading")}">{steps}</div>
<button type="button" class="play" data-on="{t("일시 정지", "Pause")}" data-off="{t("재생", "Play")}" data-resume="{t("계속 재생", "Resume")}" data-again="{t("처음부터", "Replay")}">
<svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path class="go" d="M3 1l11 7-11 7z"/><path class="pause" d="M2 1h4v14H2zM10 1h4v14h-4z"/></svg>
<span>{t("재생","Play")}</span></button></div>
<p class="where">{t("Rocky Linux 9.8 두 대 · Podman 5.8.2 · 재생 간격은 설명용입니다.", "Two Rocky Linux 9.8 hosts · Podman 5.8.2 · Playback is not to scale.")}</p>
<div aria-live="polite" aria-atomic="true" class="reading">
<p class="sr"></p><p class="note"></p></div>
<p class="hold">{t("두 번 모두 12개가 읽혀도 자동으로 쓰기를 넘기지 않습니다. 운영자가 기존 쓰기 서버의 격리와 복구할 범위를 확인해야 합니다.", "Even two complete reads do not trigger a switch. An operator must confirm the original writer is isolated and decide which data to restore.")}</p>
</section>
<section class="print">
<h2>{t("첫 번째 질문", "First question")}</h2>
<p>{t("A를 일찍 강제 종료한 두 실험에서 직전 로그에는 시험 파일 이름이 하나도 보이지 않았습니다. B의 동기화만 멈췄을 때와 통신을 끊었을 때 같은 결과를 예상하나요? 그렇게 예상한 이유도 생각해 보세요.", "We killed A early in both trials. Neither log showed a test filename just before the kill. Do you expect the same result after a sync pause and a network cut? What led you to that prediction?")}</p>
<p class="hint">{t("각 줄에서 B가 읽었을 번호에 동그라미를 치세요.", "Circle the file IDs you expect B to read in each trial.")}</p>
<div class="pick"><b>{names[0]}</b><div>{choices}</div></div>
<div class="pick"><b>{names[1]}</b><div>{choices}</div></div>
<h2>{t("두 번째 질문", "Second question")}</h2>
<p>{t("이번에는 A에 종료를 요청했고 종료 코드는 0이었습니다. B에서 12개를 모두 읽을 수 있다고 판단하기 전에 무엇을 확인하겠습니까?", "In a new trial A received a stop request and exited with code 0. What would you check before concluding B has all twelve files?")}</p>
<div class="answer"></div><div class="answer"></div>
<h2>{t("세 번째 질문", "Third question")}</h2>
<p>{t("재연결 뒤 같은 환경에서 수집기를 네 번 실행했습니다. 종료 코드는 차례로 1, 2, 2, 1입니다. 어느 실행에서 파일이 다르다고 판단할 수 있을까요? 2가 나온 두 번은 어떻게 보고할까요?", "In that trial we ran the collector four times after reconnecting. Its exit codes were 1, 2, 2, 1. Which runs established a difference? How would you report the two runs that returned 2?")}</p>
<div class="answer"></div><div class="answer"></div>
<div class="foot"><span>{t("다음 쪽에서 실제 결과를 확인하세요.", "Check your answers on the next page.")}</span><b>1 / 2</b></div>
</section>
<section class="answer-key"><div class="foot"><span>Duet Lab · SeaweedFS 3.85</span><b>2 / 2</b></div><h2>{t("같은 두 서버, 달라진 결과", "Same two hosts, different results")}</h2>
<p>{t("A를 일찍 강제 종료한 두 실험에서 직전 로그에 시험 파일 이름은 0개였습니다. 동기화를 멈춘 실험에서는 B에서 두 차례 모두 1번과 2번만 읽혔습니다. 통신을 끊은 실험에서는 두 차례 모두 12개를 읽었습니다. 왜 달랐는지는 확인하지 못했습니다.", "Just before each early kill, neither log showed any test filenames. After a sync pause B read only files 1 and 2 on both checks. After a network cut B read all twelve on both checks. We don’t know why these results differed.")}</p>
<p>{t("동기화를 멈추고 A에 종료를 요청한 별도 실험에서는 A의 종료 코드가 0이었어도 B에서 1번과 2번만 읽혔습니다. A를 다시 시작한 뒤 원본 12개는 모두 남아 있었습니다.", "In a separate trial with sync paused, A exited with code 0 after a stop request. B could read only files 1 and 2. After restart we could still read all twelve originals on A.")}</p>
</section>
<section class="check">
<h2>{t("검사 결과 1과 2는 어떻게 다를까요?", "What do exit codes 1 and 2 mean?")}</h2>
<p>{t("동기화를 멈추고 A에 종료를 요청한 실험을 봅시다. 재연결 뒤 수집기를 네 번 실행해 따로 보관한 파일 목록과 본문 해시를 대조했습니다. 서명을 확인한 두 번만 파일 차이가 드러났습니다. 나머지 두 번은 기준을 신뢰할 수 없어 판단을 보류했습니다.", "Consider the stop request with sync paused. After reconnecting, we ran the collector four times against an independent list of paths and hashes. Two runs verified its signature and found a difference. In the other two runs we could not trust the list, so the result was unknown.")}</p>
<ol class="codes">
<li><b>1</b>{t("원본 목록", "Original list")}<span>{t("차이 확인", "Difference")}</span></li>
<li><b>2</b>{t("폐기한 키", "Revoked key")}<span>{t("판단 보류", "Unknown")}</span></li>
<li><b>2</b>{t("바뀐 목록", "Altered list")}<span>{t("판단 보류", "Unknown")}</span></li>
<li><b>1</b>{t("원본 재검사", "Check original")}<span>{t("차이 확인", "Difference")}</span></li>
</ol>
</section>
<details class="evidence" open>
<summary>{t("실험 20건의 결과표", "All 20 trials in four settings")}</summary>
{measured(groups, lang)}
<p>{t("각 칸은 독립된 한 번의 실험입니다. 위 두 줄은 Ubuntu 한 대씩, 아래 두 줄은 같은 Rocky Linux 두 대입니다. 모든 실험에서 재개 전 B는 2개, 재개 후 A는 12개였습니다.", "Each cell represents a separate experiment. The first two rows each used one Ubuntu host. The last two used the same pair of Rocky Linux hosts. In every trial B read two before resumption and A read twelve after it.")}</p>
<p>{t("두 번의 조회 결과만으로 영구 유실이나 복제에 걸리는 최대 시간을 알 수 없습니다. 원본과 앱의 성공 기록을 보존하고, 의도한 삭제가 있는지 확인한 뒤 두 서버에서 같은 경로를 읽어 본문을 대조하세요. 기존 쓰기 서버의 격리와 복구할 데이터 범위를 운영자가 확인할 때까지 전환을 보류하세요.", "Two reads cannot establish permanent loss or an upper bound on delay. Keep the originals and client acknowledgements. Check for intended deletes and compare the bodies at the same paths on both servers. Hold the cutover until an operator confirms the writer is isolated and agrees on the data to restore.")}</p>
</details>
<footer><p>{t("2026년 12월 15일에 기록한 실습입니다. 실제 서버에 접속하거나 복구를 실행하지 않습니다. 아래 링크는 인터넷 연결이 필요합니다.", "Recorded on 15 December 2026. This exercise does not contact a server or perform recovery. The links below require internet access.")}</p>
<a href="{home}">{t("원자료", "Source data")}</a>
<a href="{REPO}docs/signed-window{t(".ko","")}.md">{t("서명 확인 절차", "Verify the reference")}</a>
<a href="{detail}">{t("재현 절차와 한계", "Method and limits")}</a>
<a href="{SITE}flow.html?tool=weedduet&amp;lang={lang}&amp;step=3">{t("반대 방향으로 보낸 100개 보기", "100 files in the other direction")}</a>
<a href="{link}" class="print">{link}</a></footer>
</article>'''


def render():
    raw = (ROOT / "examples/seaweed-operations.json").read_bytes()
    pin = read_pins(ROOT / "engines.lock.json")["seaweedfs"]
    groups = read(raw, pin)
    css = (HERE / "read.css").read_text(encoding="utf-8").strip()
    js = (HERE / "read.js").read_text(encoding="utf-8").strip()
    return f'''<!doctype html>
<html lang="ko"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="{policy(js, css)}">
<meta name="description" content="Compare two reads after a SeaweedFS sync pause or network cut. 동기화를 멈춘 경우와 두 서버의 통신을 끊은 경우를 비교합니다.">
<title>파일 12개 · Twelve files · Duet Lab</title>
<link rel="canonical" href="{SITE}scans.html">
{ICON_LINK}
<style>{css}</style></head>
<body><main>{sheet("ko", groups)}{sheet("en", groups)}</main>
<script>{js}</script></body></html>
'''
