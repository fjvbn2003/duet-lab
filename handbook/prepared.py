"""Read the two recorded outcomes of a prepared order. Never issue database commands."""
import json
import re
from hashlib import sha256
from pathlib import Path

from .sources import OWNER, ROOT, SITE, require

EXAMPLE = ROOT / "examples/approved_route"
RECORDS = OWNER + "/duet-lab/blob/main/examples/approved_route/"


def expected(pending, orders):
    return {
        "sessions": {"A": 0, "B": 0}, "prepared": {"A": int(pending), "B": 0},
        "writer_none_healthy": True, "drain_reasons": ["a_prepared_transactions"] if pending else [],
        "orders": {"A": orders, "B": orders}, "order_3_sqlstate": {"A": "42501", "B": "42501"},
    }


def same(a, b):
    # In Python, False == 0. In a report, a flag cannot stand in for a count.
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def validate(proxy, stored):
    require(isinstance(stored, dict), "Expected prepared order records.")
    names = ("postgres.py", "check_drain.py", "check_prepared.py", "rehearse.py")
    require(stored.get("sources") == {
        name: sha256((EXAMPLE / name).read_bytes()).hexdigest() for name in names
    }, "Run check_prepared.py after changing the example.")
    runs = stored.get("runs")
    require(isinstance(runs, list) and len(runs) == len(proxy["runs"]) == 2,
            "Expected two PostgreSQL versions.")
    branches = {
        "commit": {"before": expected(True, [1]), "after": expected(False, [1, 2]), "foreign_keys": True},
        "rollback": {"before": expected(True, [1]), "after": expected(False, [1]), "foreign_keys": True},
    }
    pin = json.loads((ROOT / "clients.lock.json").read_bytes())["pgduet"]["files"]["bin/pgduet"]
    for report, server, image in zip(runs, proxy["runs"], proxy["images"]):
        require(same(report, {
            "version": server["version"], "driver": proxy["driver"], "image": image,
            "pgduet": proxy["pgduet"], "pgduet_sha256": pin, "decisions": branches,
        }), "Check the prepared order trial on PostgreSQL " + server["version"])
    return runs[0]["decisions"]


def compare(proxy, stored, fresh):
    validate(proxy, stored)
    require(len(fresh) == 2 and all(isinstance(v, dict) for v in fresh), "Supply both reports.")
    ids = [r.get("image") for r in fresh]
    require(all(isinstance(v, str) and re.fullmatch("sha256:[0-9a-f]{64}", v) for v in ids)
            and ids[0] != ids[1], "Expected distinct image IDs for each release.")
    for actual, record in zip(fresh, stored["runs"]):
        # Allow a platform-specific image ID, but no change in versions or observations.
        require(same(dict(actual, image=record["image"]), record),
                "Different prepared order results on PostgreSQL " + record["version"])


def render(lang, decisions, readme):
    def t(ko, en):
        return ko if lang == "ko" else en

    choices = [
        ("pending", t("결정 전", "Waiting"), decisions["commit"]["before"],
         t("2번은 아직 어느 장부에도 없습니다. A에서 준비된 거래가 한 건 보입니다.",
           "Order 2 is waiting on A. Neither ledger shows it yet.")),
        ("commit", t("확정한 경우", "Committed"), decisions["commit"]["after"],
         t("다른 연결에서 2번을 확정했습니다. 복제를 기다렸다가 읽으니 양쪽 모두 두 건입니다.",
           "Another session committed order 2. After replication, both ledgers showed two orders.")),
        ("rollback", t("취소한 경우", "Rolled back"), decisions["rollback"]["after"],
         t("새 DB 두 대에서 같은 순서로 진행하고 2번을 취소했습니다. 양쪽에 1번만 남았습니다.",
           "On a fresh pair, another session rolled back order 2. Only order 1 remained.")),
    ]
    picks, views = [], []
    for state, label, row, text in choices:
        ref = f"choice-{lang}-{state}"
        checked = " checked" if state == "pending" else ""
        picks.append(f'<input class="sr view-{state}" id="{ref}" name="outcome-{lang}" type="radio" value="{state}" autocomplete="off"{checked}>'
                     f'<label for="{ref}">{label}</label>')
        pages = []
        for node in "AB":
            ids = "".join(f'<span>{number}</span>' for number in row["orders"][node])
            pages.append(f'<div class="ledger"><b>{node}</b><span class="tickets">{ids}</span></div>')
        held = bool(row["drain_reasons"])
        result = t("보류", "Hold") if held else t("통과", "Pass")
        check = t("앱 연결", "App sessions")
        waiting = t("준비된 거래", "Prepared")
        sessions = " · ".join(str(row["sessions"][n]) for n in "AB")
        prepared = " · ".join(str(row["prepared"][n]) for n in "AB")
        views.append(f'''<div class="entry" data-outcome="{state}">
<h3 class="paper-label">{label}</h3>
<div class="order-line"><span class="sr">{t("다른 연결에서 읽은 주문 번호", "Order IDs read by another session")}</span>
{"".join(pages)}</div>
<dl class="reading">
<div><dt>{check}<small> A · B</small></dt><dd>{sessions}</dd></div>
<div><dt>{waiting}<small> A · B</small></dt><dd>{prepared}</dd></div>
<div><dt>--check-drain</dt><dd>{result}</dd></div>
</dl><p>{text}</p></div>''')
    return f'''<section class="notes pending" id="prepared-{lang}" aria-labelledby="waiting-{lang}">
<div>
<p class="print-caption">Duet Lab <span>/</span> pgduet <span>/</span> PostgreSQL 16.16 · 19.0</p>
<h2 id="waiting-{lang}">{t("앱 연결이 0개인데도 주문이 늘어날까?", "Can an order appear after the last app session closes?")}</h2>
<p>{t("A와 B에 주문 1번만 보입니다. 앱은 A에서 2번을 입력하고 거래를 ‘준비됨’ 상태로 남긴 뒤 연결을 닫았습니다. 관리자가 쓰기 권한도 거뒀습니다.",
"Both copies show only order 1. The app inserted order 2 on A, prepared the transaction and disconnected. We revoked its write access.")}</p>
<p>{t("A에는 결정을 기다리는 거래가 한 건 남았습니다.", "One transaction on A is still waiting for a decision.")}
{t("<code>--check-drain</code>으로 검사한 결과는 <code>a_prepared_transactions</code>입니다.", "The <code>--check-drain</code> option reported <code>a_prepared_transactions</code>.")}</p>
<p class="try-both">{t("여기까지는 두 실험이 같습니다. 확정한 쪽과 취소한 쪽을 번갈아 보세요. 둘 다 검사를 통과했는데 주문도 같을까요?",
"Both trials started here. Compare the two outcomes. Both passed the final check. Did we end up with the same orders?")}</p>
</div>
<fieldset class="decisions">
<legend>{t("다른 연결에서 읽은 주문 번호", "Orders seen from another session")}</legend>
<div class="view-switch">{"".join(picks)}
<div class="outcomes" aria-live="polite" aria-atomic="true">{"".join(views)}</div>
</div>
</fieldset>
<div class="caveat">
<p>{t("실험에서 기록한 값입니다. 실제 장애라면 트랜잭션 관리자가 내린 결정과 앱이 보낸 응답을 대조하세요. 거래를 임의로 끝내지 마세요.",
"These results come from a drill. In a live incident, check the transaction manager’s decision against the app’s receipts. Never guess how to resolve a pending transaction.")}</p>
<p class="links">
<button type="button" class="print-orders" hidden>{t("세 결과를 한 장에 인쇄", "Print all three readings")}</button>
<a href="{readme}#{t("설치-zip에서-2번-주문만-따라-해-보기", "follow-order-2-from-the-installation-zip")}">{t("실습 명령", "Run it from the ZIP")} ↗</a>
<a class="xa" href="xa.html?lang={lang}">{t("MariaDB에서는 양쪽에 1건씩 보였습니다", "Why MariaDB showed one on each server")} →</a>
<a href="{RECORDS}prepared.json">{t("두 번의 측정값", "Both results")} · JSON ↗</a>
<a href="https://www.postgresql.org/docs/current/sql-prepare-transaction.html">PostgreSQL · PREPARE TRANSACTION ↗</a></p></div>
<div class="print-question">
<h3>{t("앱은 2번 주문에 뭐라고 답했나요?", "What did the app tell the customer about order 2?")}</h3>
<p>{t("이 표만으로는 알 수 없습니다. 고객이 주문을 다시 보내기 전에 확인할 내용을 적어 보세요.",
"These readings don't tell us. What would you check before asking the customer to try again?")}</p>
<p class="blank">{t("응답 기록을 찾을 곳", "Where to look for the reply")}</p>
<p class="blank">{t("같은 주문인지 알아볼 단서", "How to identify a duplicate")}</p>
<a href="{SITE}route.html?lang={lang}#prepared-{lang}">fjvbn2003.github.io/duet-lab/route.html?lang={lang}#prepared-{lang}</a>
</div>
</section>'''


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs=2, metavar="REPORT")
    args = parser.parse_args()
    try:
        compare(json.loads((EXAMPLE / "observed.json").read_bytes()),
                json.loads((EXAMPLE / "prepared.json").read_bytes()),
                [json.loads(p.read_bytes()) for p in args.reports])
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("PostgreSQL 16.16 and 19.0 matched both outcomes on fresh pairs.")
