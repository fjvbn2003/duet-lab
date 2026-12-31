"""Read the same order on two nodes. No SQL, live counters or sample IDs."""
import json
from hashlib import sha256
from html import escape

from duet_lab import catalog, clients
from duet_lab.portable import print_links, printable
from . import prepared, sources, xa_film
from .sources import OWNER, ROOT, SITE, require

HERE = ROOT / "handbook"
REPORT = "test/results/ubuntu/prepared-xa.json"


def record(raw, lock):
    require(sha256(raw).hexdigest() == lock["reports"][REPORT],
            "Copy the verified MariaDB order recording from the pinned client.")
    report = json.loads(raw)
    require(report["source_sha256"] == lock["files"], "Check the recorded client.")
    require(report["engine"] == "mariadb" and report["server_version"] == "11.8.10",
            "Review the MariaDB example before changing the version.")
    # The kit verifies the image against two-guest.json. Here we have only
    # the pinned bytes and still want the same strict field and order checks.
    catalog.check_xa_order(dict(report, pinned=report["image"]), report)
    return report


def ticket(number, mark=""):
    # A notched edge keeps the number legible in monochrome and forced colors.
    return f'''<span class="ticket {mark}">
<svg aria-hidden="true" viewBox="0 0 74 50" fill="none">
<path d="M2 2H72V18a7 7 0 0 0 0 14V48H2V32a7 7 0 0 0 0-14Z" stroke-width="2"/>
<path d="M53 4V46" stroke-dasharray="3 3"/>
<path d="M59 12h6m-6 3h6m-6 2h6m-6 5h6m-6 4h6m-6 2h6m-6 5h6m-6 3h6"/>
</svg><b>{number}</b></span>'''


def ledger(t, reading, outcome):
    def row(node):
        orders = reading["orders"][node]
        stamps = "".join(ticket(n, "kept" if n == 2 else "") for n in orders)
        count = reading["prepared"][node]
        name = t(f"{node} 서버", f"Server {node}")
        wait = t(f"{count}건", str(count))
        return f'''<tr><th scope="row" aria-label="{name}">{node}</th>
<td data-orders="{','.join(map(str, orders))}"><div class="slips">{stamps}</div></td>
<td class="waiting" data-count="{count}">{wait}</td></tr>'''

    return f'''<table class="ledger" aria-label="{outcome}">
<thead><tr><th scope="col">{t("서버", "Node")}</th>
<th scope="col">{t("조회한 주문 번호", "Visible orders")}</th>
<th scope="col">{t("결정 대기", "Prepared")}</th></tr></thead>
<tbody>{row("A")}{row("B")}</tbody></table>'''


def article(lang, maria, lock, versions, pg):
    def t(ko, en):
        return ko if lang == "ko" else en

    trials = {entry["decision"].lower(): entry for entry in maria["trials"]}
    branch = {
        "pending": (
            t("결정 전", "Before"),
            t("주문은 한 건이었습니다.", "Both servers saw the same transaction."),
            t("A와 B에서 읽은 거래 식별자가 같았습니다. 두 수치를 더하면 2번을 두 번 세게 됩니다.",
              "We compared the transaction IDs on A and B. They matched. Adding the two counts would count this order twice."),
        ),
        "rollback": (
            t("취소한 기록", "Rolled back"),
            t("1번만 남았습니다.", "Only order 1 remained."),
            t("A에서 2번을 취소했습니다. 복제가 끝난 뒤에도 목록은 처음과 같았습니다. A에도 B에도 1번뿐입니다.",
              "We rolled back order 2 on A. Once B caught up, both servers still listed just order 1."),
        ),
        "commit": (
            t("확정한 기록", "Committed"),
            t("1번 옆에 2번이 생겼습니다.", "Order 2 appeared beside order 1."),
            t("이번에는 A에서 2번을 확정했습니다. 복제가 끝난 뒤 B에서도 2번이 보였습니다.",
              "In a separate run we committed order 2 on A. Once B caught up, we could read order 2 on both servers."),
        ),
    }

    def sheet(key, label, heading, note):
        pending = key == "pending"
        run = trials["rollback" if pending else key]
        reading = run["pending" if pending else "settled"]
        status = {
            "pending": t("결정 대기", "Waiting"),
            "rollback": t("취소", "Rolled back"),
            "commit": t("확정", "Committed"),
        }[key]
        return f'''<section id="{key}-{lang}" data-step="{key}">
<h3 class="state">{label}</h3>
{ledger(t, reading, label)}
<div class="result"><div class="stamp" aria-hidden="true">{ticket(2)}<b>{status}</b></div>
<div><h3>{heading}</h3><p>{note}</p></div></div>
</section>'''

    def clock(row):
        return f'<time datetime="{row}">{row[11:19]}</time>'

    def trace(key):
        run = trials[key]
        return f'''<tr><th scope="row">{branch[key][0]}</th>
<td>{clock(run["pending"]["observed_at"])}</td>
<td>{clock(run["decided_at"])}</td>
<td>{clock(run["settled"]["observed_at"])}</td></tr>'''

    before = trials["rollback"]["pending"]
    count = before["prepared"]
    excerpt = before["checks"]["A"]
    reasons = ", ".join(excerpt["reasons"])
    metrics = excerpt["metrics"]
    fields = ("local_prepared_xa", "peer_prepared_xa")
    results = ", ".join(f"{name}={metrics[name]}" for name in fields)
    other = pg["commit"]["before"]["prepared"]
    book = OWNER + "/mariaduet/blob/" + lock["commit"] + "/"
    alt = t("en", "ko")
    buttons = "".join(f'<button type="button" data-outcome="{key}" aria-controls="{key}-{lang}">{label}</button>'
                      for key, (label, *_) in branch.items())
    sheets = "".join(sheet(key, *items) for key, items in branch.items())
    return f'''<article id="read-{lang}" lang="{lang}">
<header><a href="index.html?lang={lang}">Duet Lab</a>
<span>MariaDB {maria["server_version"]}</span>
<a class="language" lang="{alt}" hreflang="{alt}" href="#read-{alt}">{t("English", "한국어")}</a></header>
<h1>{t("주문 2번이 두 번 들어갔나요?", "Did order 2 go through twice?")}</h1>
<p class="lead">{t("주문 2번은 A에 딱 한 번 보냈습니다. 결제를 기다리는 동안 목록엔 1번만 보였죠. 그런데 두 서버에 똑같이 ‘대기 1건’이 찍혔습니다.",
"We sent order 2 to A once. While we waited for the payment decision, the order list showed only order 1. Yet A and B each reported one transaction awaiting a decision.")}</p>
<button class="watch" hidden aria-haspopup="dialog" aria-controls="film-{lang}">
<span aria-hidden="true">▶</span> {t("36초로 보는 두 실험", "Watch both trials · 36 s")}</button>
<div class="bench">
<div class="record">
<h2>{t("두 서버에서 읽은 값", "Readings from both servers")}</h2>
<div class="choices" role="group" aria-label="{t("시험 기록 선택", "Choose a recording")}" hidden>{buttons}</div>
<div class="sheets" aria-live="polite" aria-atomic="true">{sheets}</div>
<p class="caption">{t("취소와 확정은 같은 조건에서 따로 시험했습니다. 버튼을 누르면 그때 읽은 값이 보입니다.",
"Two independent trials. Choosing a reading only changes this page.")}</p>
</div>
<aside>
<h2>{t("그럼 고객에게 뭐라고 답할까요?", "What can we tell the customer?")}</h2>
<p>{t("확정 뒤에도 취소 뒤에도 대기 건수는 양쪽 모두 0이었습니다. 두 결과를 가른 건 주문 목록의 2번이었습니다.",
"Both trials ended with zero prepared transactions on A and B. The difference was order 2 in the list.")}</p>
<p>{t("결제 기록과 앱이 보낸 응답까지 맞춰 보세요. 결과가 불분명하면 재주문을 권하거나 쓰기를 다시 열지 마세요.",
"Check the payment record and the reply the app sent. If they disagree or either is missing, keep writes closed and hold off on retries.")}</p>
<h2>{t("앱 연결은 이미 0개였습니다", "The app had already disconnected")}</h2>
<p>{t("앱은 결제 결과에 따라 2번을 확정하거나 취소할 수 있게 준비한 뒤 연결을 끊었습니다. 양쪽 다 새 주문을 거절했고 복제 지연도 0초였지만 2번은 남아 있었습니다.",
"The app left order 2 ready to commit or roll back once payment was settled. It then disconnected. Both servers refused order 3 and reported zero lag. Order 2 was still waiting.")}</p>
<code>bin/mariaduet check --writer none --check-xa --json</code>
<p class="small">{t("기본 이름으로 설치했다면 두 호스트에서 각각 확인하세요. 조회에 실패하면 건수를 알 수 없습니다. 이 옵션은 RC2 이후 main에 추가됐습니다.",
"For the default installation, check from each host. A missing count is unknown. This option was added on main after RC2.")}</p>
</aside>
</div>
<section class="evidence">
<h2>{t("PostgreSQL에서도 두 곳에 보였을까요?", "Did PostgreSQL also report it twice?")}</h2>
<p>{t("별도로 진행한 PostgreSQL 시험에서는 A에만 준비된 거래가 보였습니다. 아래 숫자는 두 실험에서 직접 읽은 값입니다.",
"In a separate PostgreSQL trial only A reported a prepared transaction. These counts describe the two test setups.")}</p>
<table class="pair"><thead><tr><th scope="col">{t("결정 전", "Before the decision")}</th>
<th scope="col">{t("A 대기", "A pending")}</th><th scope="col">{t("B 대기", "B pending")}</th></tr></thead>
<tbody><tr><th scope="row">MariaDB {maria["server_version"]}</th><td>{count["A"]}</td><td>{count["B"]}</td></tr>
<tr><th scope="row">PostgreSQL {escape(versions)}</th><td>{other["A"]}</td><td>{other["B"]}</td></tr></tbody></table>
<a class="pg" href="route.html?lang={lang}#prepared-{lang}">{t("PostgreSQL에서 2번 따라가기", "Follow order 2 on PostgreSQL")} →</a>
</section>
<details>
<summary>{t("명령을 실행했더니 종료 코드가 1입니다", "The command returned exit code 1")}</summary>
<p>{t("결정 전에 A에서 읽은 값입니다. 오류 원인과 수치만 발췌했습니다.",
"Selected reasons and counts from A before the decision.")}</p>
<code>{escape(reasons)}<br>{escape(results)}</code>
<p>{t("이때 --writer none만 지정한 검사는 통과했습니다. 쓰기를 닫아도 준비된 거래는 남을 수 있습니다. _xa_unknown으로 끝나는 항목이 있다면 그쪽은 확인하지 못했습니다. 두 서버에 다시 접속해 확인할 때까지 전환을 보류하세요.",
"The writer policy passed without --check-xa. Blocking writes can leave prepared work outstanding. A reason ending in _xa_unknown means the check could not establish a count. Keep the route closed until you can verify both servers.")}</p>
<a href="{book}docs/xa{t(".ko", "")}.md">{t("다른 결과를 읽는 방법", "Interpret other results")} ↗</a>
</details>
<details>
<summary>{t("MariaDB 두 실험의 시각과 원본", "MariaDB timestamps and source records")}</summary>
<p>{before["observed_at"][:10]} · UTC · {t("Ubuntu VM 두 대", "Two Ubuntu VMs")}</p>
<table class="times"><thead><tr><th scope="col">{t("실험", "Trial")}</th>
<th scope="col">{t("처음 조회", "First read")}</th><th scope="col">{t("A에서 결정", "Decision on A")}</th>
<th scope="col">{t("다시 조회", "Read again")}</th></tr></thead>
<tbody>{trace("rollback")}{trace("commit")}</tbody></table>
<a href="{book}{REPORT}">{t("두 서버의 측정 기록", "MariaDB readings")} · JSON ↗</a>
<a href="{prepared.RECORDS}prepared.json">{t("PostgreSQL 측정 기록", "PostgreSQL readings")} · JSON ↗</a>
</details>
<footer>
<a href="{book}docs/xa{t(".ko", "")}.md">{t("MariaDB에서 확인하는 순서", "Check a MariaDB pair")} ↗</a>
<a href="cases/{t("ko/", "")}mariaduet.html">{t("두 노드 재시작 기록", "Reboot both nodes in turn")} →</a>
<a class="save" href="xa.html" download="Duet-MariaDB.html" hidden>{t("이 페이지 저장", "Save this page")}</a>
<button class="print" type="button" hidden>{t("세 장면을 한 장에 인쇄", "Print all three readings")}</button>
<a href="reply.html?lang={lang}">{t("169번을 다시 보내도 될까요?", "Should we send 169 again?")} →</a>
</footer>
<p class="paper"><a href="{SITE}xa.html?lang={lang}">fjvbn2003.github.io/duet-lab/xa.html?lang={lang}</a></p>
</article>'''


def render():
    lock = clients.selection()[0]["mariaduet"]
    maria = record((HERE / "xa.json").read_bytes(), lock)
    data = json.loads((prepared.EXAMPLE / "observed.json").read_bytes())
    pg = prepared.validate(data, json.loads((prepared.EXAMPLE / "prepared.json").read_bytes()))
    versions = " · ".join(run["version"] for run in data["runs"])
    pages = "".join(article(lang, maria, lock, versions, pg) for lang in ("en", "ko"))
    films = "".join(xa_film.film(lang, maria, ledger, ticket) for lang in ("en", "ko"))
    css = (HERE / "xa.css").read_text(encoding="utf-8") + (HERE / "xa_film.css").read_text(encoding="utf-8")
    js = (HERE / "xa.js").read_text(encoding="utf-8")
    js, css = printable(js, css)
    return print_links(f'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{sources.policy(js, css)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Did order 2 go through twice? · 주문 2번이 두 번 들어갔나요? · Duet Lab</title>
<meta name="description" content="Read the same prepared order on two nodes. MariaDB와 PostgreSQL에서 주문 2번을 따라갑니다.">
{sources.ICON_LINK}
<link rel="canonical" href="{SITE}xa.html">
<meta property="og:title" content="Did order 2 go through twice? · Duet Lab">
<meta property="og:description" content="One order, two servers. Read the ledgers before and after the decision on MariaDB, then compare PostgreSQL.">
<meta property="og:type" content="article">
<meta property="og:url" content="{SITE}xa.html">
<meta property="og:image" content="{SITE}xa-mariadb.en.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Both servers list only order 1 after rollback. Both list orders 1 and 2 after commit.">
<meta name="twitter:card" content="summary_large_image">
<style>{css}</style>
</head><body><main>{pages}</main>{films}
<script>{js}</script></body></html>
''')
