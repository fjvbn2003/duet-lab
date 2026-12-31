"""Follow a client log to the next key in three recorded MariaDB crash tests."""

from hashlib import sha256

from duet_lab import catalog, clients
from duet_lab.protocol import parse_json
from . import cases, sources
from .sources import OWNER, ROOT, SITE, require

HERE = ROOT / "handbook"
REPORT = "test/results/ubuntu/client-reply.json"


def record(raw, lock):
    require(sha256(raw).hexdigest() == lock["reports"][REPORT],
            "Copy the client log exercise from the reviewed revision.")
    readings = parse_json(raw.decode("utf-8"))
    catalog.check_replies(
        dict(pinned="docker.io/library/" + clients.live_pins()["mariadb"]["image"], server_version="11.8.10",
             source_sha256=lock["files"]), readings,
    )
    # The title, the diagram and the example lookup are tied to these three observations.
    require([(row["last_reply"], row["next_on_a"]) for row in readings["runs"]]
            == [(165, 0), (168, 1), (172, 0)], "Update the example and captions together.")
    return readings


def seconds(milliseconds):
    return "%d.%03d" % divmod(milliseconds, 1000)


def trial(lang, run, row):
    def t(ko, en):
        return ko if lang == "ko" else en

    n, k = row["last_reply"], row["next_key"]
    count, total = row["next_on_a"], row["total_per_node"]
    read = row["b_confirmed_keys"]
    delay, after = seconds(row["b_read_ms"]), seconds(row["both_read_ms"])
    label = t(f"실험 {run}", f"Trial {run}")
    key = f"{lang}-{run}"
    headline = t(f"{k}번이 양쪽에 있습니다.", f"Both nodes have {k}.") if count else t(
        f"어느 쪽에도 {k}번이 없습니다.", f"Neither node has {k}."
    )
    outcome = t("새 번호로 요청을 보내면 같은 일을 두 번 처리할 수 있습니다. 기존 요청의 결과를 확인하세요.",
                "Sending the request under a new ID could repeat the work. Check the outcome of the original request.") if count else t(
        "이 실험에서는 다음 행이 없었습니다. 실제 장애라면 원래 거래가 아직 진행 중인지도 확인하세요.",
        "The next row was absent in this trial. In a live incident, check whether the original transaction is still in progress.",
    )
    steps = (
        (t(f"마지막 줄은 {n}번입니다.", f"The log ends at {n}."),
         t(f"A에 한 행씩 넣는 중에 A를 강제로 멈췄습니다. 앱 기록에는 {k}번이 없습니다.",
           f"We stopped A during a series of inserts. The client log has no entry for {k}.")),
        (t(f"B에 {n}번까지 모두 있습니다.", f"B has all {read} recorded keys."),
         t(f"A가 멈춘 지 {delay}초 뒤에 1번부터 {n}번까지만 셌습니다. {k}번은 아직 조회하지 않았습니다.",
           f"We checked keys 1 to {n} on B, {delay} s after stopping A. We have not looked up {k} yet.")),
        (headline, outcome),
    )

    def desk(side):
        stopped = side == "A"
        states = (
            (t("프로세스 중지", "Process stopped") if stopped else t("조회 전", "Awaiting check"), "—"),
            (t("재시작 전", "Still stopped") if stopped else f"id 1 – {n}", "—" if stopped else f"{read}"),
            (f"id = {k}", str(count)),
        )
        cells = "".join(
            f'<div data-state="{idx}"><code>{what}</code><strong>{value}</strong>'
            + (f'<span>{t("행", "row" if value == "1" else "rows")}</span>' if value != "—" else "")
            + "</div>" for idx, (what, value) in enumerate(states, 1)
        )
        return f'''<section class="server" data-side="{side}">
<h4><b aria-hidden="true">{side}</b> {t("서버", "Node")} {side}</h4>{cells}
</section>'''

    status = "".join(
        f'<div class="readout" data-state="{idx}"><h3>{heading}</h3><p>{caption}</p></div>'
        for idx, (heading, caption) in enumerate(steps, 1)
    )
    lines = "".join(f'<li><code>{value}</code><span>{t("응답", "reply")}</span></li>' for value in range(n - 2, n + 1))
    sql = f'SELECT count(*) FROM app.k WHERE id = {k};'
    return f'''<article id="trial-{key}" data-trial="{run}" aria-labelledby="title-{key}">
<h2 id="title-{key}">{label} · {t(f"{k}번을 다시 보내도 될까요?", f"Should we send {k} again?")}</h2>
{status}
<div class="workbench">
<section class="spool">
<h3>{t("앱에 남은 응답", "Client log")}</h3>
<ol>{lines}<li class="missing"><code>{k}</code><span>{t("기록 없음", "no entry")}</span></li></ol>
</section>
<svg class="wire" viewBox="0 0 90 40" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true">
<path d="M5 19H28M60 19H85" stroke-dasharray="5 4"/>
<circle cx="42" cy="17" r="10"/><path d="M49 24L58 33" stroke-width="4"/>
</svg>
<div class="pair">{desk("A")}{desk("B")}</div>
</div>
<div class="record">
<div data-state="1">{t(f"파일에 온전히 남은 마지막 세 줄입니다. 전체 파일은 {row['reply_bytes']}바이트입니다.",
                       f"The file holds {row['reply_bytes']} bytes. These are its last three complete lines.")}</div>
<div data-state="2"><code>SELECT count(*) FROM app.k WHERE id BETWEEN 1 AND {n};</code></div>
<div data-state="3" id="result-{key}" data-key="{k}" data-count="{count}">
<code>{sql}</code>
<span>{t(f"A를 다시 켜고 {after}초 뒤 양쪽에 각각 {total}행이 있었습니다.",
         f"Each node held {total} rows {after} s after restarting A.")}</span></div>
</div></article>'''


def article(lang, data, lock):
    def t(ko, en):
        return ko if lang == "ko" else en

    other = t("en", "ko")
    base = f'{OWNER}/mariaduet/blob/{lock["commit"]}/'
    suffix = t(".ko", "")
    names = (t("앱 기록", "Client log"), t("B 조회", "Check B"), t("양쪽 대조", "Both nodes"))
    tabs = "".join(f'<button type="button" data-step="{i}"><b>{i:02d}</b>{name}</button>'
                   for i, name in enumerate(names, 1))
    runs = "".join(f'<button type="button" data-run="{i}" aria-controls="trial-{lang}-{i}">'
                   + t(f"실험 {i}", f"Trial {i}") + "</button>" for i in (1, 2, 3))
    scenes = "".join(trial(lang, i, row) for i, row in enumerate(data["runs"], 1))
    return f'''<div class="sheet" lang="{lang}" id="read-{lang}">
<header><span class="mark">{cases.LOGO}Duet Lab</span>
<span class="edition">MariaDB 11.8.10</span>
<a data-lang href="#read-{other}" lang="{other}">{t("English", "한국어")}</a></header>
<div class="lead">
<h1>{t("응답이 끊긴 다음 줄", "After the last reply")}</h1>
<div class="trials" hidden role="group" aria-label="{t("기록 선택", "Recorded trial")}">{runs}</div></div>
<div class="track" hidden><nav aria-label="{t("조회 순서", "Reading order")}">{tabs}</nav>
<button class="play" type="button" aria-pressed="false"><span aria-hidden="true">▶</span><b>{t("재생", "Play")}</b></button></div>
<div role="status" aria-atomic="true" class="sr"></div>
<div class="replay">{scenes}</div>
<div class="strip">
<p>{t("가상 머신 한 대에서 MariaDB 서버 두 대를 띄웠습니다. 매번 빈 테이블로 시작했습니다.",
       "Two MariaDB servers in one VM. Each trial started with an empty table.")}</p>
<button class="action" type="button" hidden>{t("B 조회", "Check B")}</button>
</div>
<section class="notes">
<h2>{t("재시도하기 전에", "Before retrying")}</h2>
<div><p>{t("자동 재시도를 멈추고 앱에서 원래 요청 번호를 찾으세요. 그 번호로 두 서버와 앱의 처리 기록을 대조하세요. 한쪽을 읽을 수 없거나 결과가 다르면 두 사본을 보관하고 쓰기 전환을 멈추세요.",
           "Pause automatic retries. Find the original request ID in the application. Check it against both nodes. If one is unavailable or the records differ, keep both copies and stop the handoff.")}</p>
<p>{t("결제라면 승인 내역까지 확인하세요. 처리가 끝났다면 기존 결과를 돌려주세요. 미처리가 확실할 때만 같은 번호로 중복을 막을 수 있는 경로에서 다시 시도하세요.",
      "For payments, check the processor’s record too. If the request succeeded, return the original result. Retry only after ruling out completion, with the same ID and a duplicate check.")}</p>
</div></section>
<details><summary>{t("무엇을 세었나요?", "What did the client count?")}</summary>
<p>{t("B에서 실행한 클라이언트가 1번부터 차례로 A에 INSERT를 보낸 뒤 SELECT로 번호를 읽었습니다. 파일에 온전히 남은 줄을 응답으로 셌습니다. 두 번째 실험에서 마지막 줄은 168번이었고 두 서버에는 169번도 있었습니다.",
      "A client on B sent consecutive IDs to A, starting at 1. Each INSERT was followed by a SELECT of that ID. We counted complete lines in its log. In trial two the file ended at 168 and both nodes held 169.")}</p>
<p>{t("A의 프로세스만 강제로 끝냈습니다. 디스크 유실, 호스트 전원 장애, 실제 결제는 시험하지 않았습니다. 세 번의 결과로 유실 확률이나 복구 시간의 상한을 알 수는 없습니다. 재생 속도는 읽기에 맞췄습니다. 화면의 시간은 측정값입니다.",
      "We killed A’s process. The trial did not cover disk loss, host power loss or real payments. Three runs cannot establish a loss rate or a recovery time limit. Captions show measured times. Playback is paced for reading.")}</p>
<p><a href="{base}docs/reply{suffix}.md">{t("재현 절차", "Repeat the test")} ↗</a> ·
<a href="{base}{REPORT}">{t("세 번의 기록", "Three recordings")} ↗</a> ·
<a href="{base}test/scenarios.sh">t06 · {lock["commit"][:9]} ↗</a></p>
</details>
<footer><a href="receipts.html?lang={lang}" data-local>{t("반대의 경우, 영수증만 남은 결제", "A receipt without a row")} →</a>
<a href="xa.html?lang={lang}" data-local>{t("거래가 아직 끝나지 않았다면", "A transaction still pending")} →</a>
<button class="print-all" type="button" hidden>
<svg viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" fill="none" aria-hidden="true">
<path d="M6 8V2h12v6M6 17H2V8h20v9h-4M6 14h12v8H6zM17 11h2"/>
</svg>{t("세 실험 한 장에 인쇄", "Print all three trials")}</button>
<a class="save" href="reply.html" download="Duet-Reply.html" hidden>{t("실습 파일 저장", "Save offline")}</a></footer>
<div class="print"><p>{t("번호는 1번부터 차례로 보냈습니다. 실무에서는 앱의 원래 요청 번호를 확인하세요.",
       "These keys were consecutive. For a real incident, use the original ID from the application.")}</p>
<a href="{SITE}reply.html?lang={lang}">{SITE}reply.html?lang={lang}</a> ·
<a href="{base}{REPORT}">{t("원본 기록", "Raw observations")} · {lock["commit"][:9]}</a></div></div>'''


def render():
    lock = clients.selection()[0]["mariaduet"]
    data = record((HERE / "reply.json").read_bytes(), lock)
    css = (HERE / "reply.css").read_text(encoding="utf-8")
    js = (HERE / "reply.js").read_text(encoding="utf-8")
    return f'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{sources.policy(js, css)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>After the last reply · 응답이 끊긴 다음 줄 · Duet Lab</title>
<meta name="description" content="Three interrupted writes on MariaDB. Find the first key missing from the client log. 연결이 끊긴 뒤 두 서버에 남은 행을 대조하세요.">
<link rel="canonical" href="{SITE}reply.html">
<meta property="og:title" content="Should we send 169 again? · Duet Lab">
<meta property="og:description" content="The client log ends at 168. Check the next key on both MariaDB servers, then compare three interrupted writes.">
<meta property="og:type" content="article">
<meta property="og:url" content="{SITE}reply.html">
<meta property="og:image" content="{SITE}reply.en.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The client log ends at 168. Node A and node B each have one row for key 169.">
<meta name="twitter:card" content="summary_large_image">
{sources.ICON_LINK}
<style>{css}</style>
</head><body><main>{article("en", data, lock)}{article("ko", data, lock)}</main>
<script>{js}</script></body></html>
'''
