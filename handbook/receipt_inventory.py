"""Explain which tables a successful verification actually covered."""

import hashlib
import json
from pathlib import Path

from .sources import OWNER, require

SOURCE = Path(__file__).with_suffix(".json")
FINGERPRINT = "4873ebb7ecb0cfda87bf96f395e4d54bac7fdb11050bbe239540968c31225667"


def checked(data):
    error = "Check the order, the missing receipts table and the three verification results."
    require(isinstance(data, dict) and data.get("order_id") == 43, error)
    require(data.get("orders") == {"a": 700, "b": 700}, error)
    require(data.get("receipts") == {"a": None, "b": 700}, error)
    require(data.get("managed") == {"a": ["public.orders"], "b": ["public.orders"]}, error)
    runs = data.get("runs")
    require(isinstance(runs, list) and len(runs) == 4, error)
    expected = {(a, b, mode) for a, b in [("16.16", "19.0"), ("19.0", "16.16")]
                for mode in ("empty-orders", "preloaded")}
    for run in runs:
        require(isinstance(run, dict), error)
        key = (run.get("node_a"), run.get("node_b"), run.get("mode"))
        require(all(isinstance(value, str) for value in key) and key in expected, error)
        expected.remove(key)
        require(run.get("init_exit") == 0 and run.get("heartbeat_unchanged") is True, error)
        require(run.get("exits") == [0, 2, 1] and all(type(n) is int for n in run["exits"]), error)
    # The record includes the client, images and observed outputs. Recheck the
    # evidence before replacing the fingerprint, even if the numbers agree.
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(encoded).hexdigest() == FINGERPRINT, error)
    return runs[0]["exits"]


def render(lang):
    data = json.loads(SOURCE.read_bytes())
    exits = checked(data)

    def t(ko, en):
        return ko if lang == "ko" else en

    checks = [
        ("plain", t("기본 검사", "Default"), "verify", "NOTE",
         t("양쪽에서 관리하는 주문은 같습니다. 영수증이 빠졌다는 안내가 있어도 명령은 성공합니다.",
           "The managed orders agree. The command succeeds even though it mentions the untracked receipts.")),
        ("all", t("전체 목록", "All tables"), "verify --all-managed", "FAIL",
         t("B에 관리하지 않는 테이블이 있습니다. A에는 이 테이블이 없습니다.",
           "B has an unmanaged table. A has no such table.")),
        ("required", t("필수 목록", "Required"),
         "verify --all-managed --require-table public.orders --require-table public.receipts",
         "missing from both managed lists",
         t("B에 테이블이 있어도 두 관리 목록에 이름이 없습니다. 양쪽에서 모두 빠진 테이블도 이 방법으로 찾습니다.",
           "The table exists on B but neither managed list names it. Requiring the name also catches a table missing on both nodes.")),
    ]
    choices, panels = [], []
    for (key, label, command, result, explanation), code in zip(checks, exits):
        selected = " checked" if key == "plain" else ""
        choices.append(
            f'<input type="radio" id="choose-{key}" name="coverage" aria-controls="read-{key}"{selected}>'
            f'<label for="choose-{key}">{label}</label>'
        )
        command_html = " ".join(
            f"<span>{word}</span>" if word.startswith("--") else word
            for word in command.split()
        )
        panels.append(f'''<article id="read-{key}" aria-labelledby="cmd-{key}">
<h3 id="cmd-{key}"><code>pgduet {command_html}</code></h3>
<div class="receipt-outcome"><span>{t("종료 코드", "Exit code")} <strong class="rc">{code}</strong></span>
<code>public.receipts</code></div>
<p class="receipt-line"><code>{result}</code></p>
<p>{explanation}</p></article>''')
    source = OWNER + "/pgduet/blob/" + data["client"] + "/bin/pgduet"
    record = OWNER + "/duet-lab/blob/main/handbook/receipt_inventory.json"
    return f'''<section id="missing-receipt" aria-labelledby="receipt-heading">
<div class="receipt-example">
<p class="receipt-kicker">{t("주문 43번 · PostgreSQL 16.16과 19.0", "Order 43 · PostgreSQL 16.16 and 19.0")}</p>
<h2 id="receipt-heading">{t("주문은 두 곳에 있는데 영수증은요?", "The order is on both nodes. Where is the receipt?")}</h2>
<p>{t("두 노드에 같은 주문을 넣고 B에만 영수증 테이블을 만들었습니다. 이 버전에서", "We loaded the same order on both nodes and created the receipts table only on B. In this version,")}
<code>init --all --assume-synced</code>{t("가 0으로 끝났습니다. 복제 목록에는 주문만 들어갔습니다.", " exited 0. Only the orders table joined replication.")}</p>
<table class="receipt-grid">
<caption>{t("초기화 뒤 읽은 금액", "Amounts read after setup")}</caption>
<thead><tr><th scope="col">{t("테이블", "Table")}</th><th scope="col">A</th><th scope="col">B</th></tr></thead>
<tbody>
<tr><th scope="row"><code>orders</code></th><td>{data["orders"]["a"]}</td><td>{data["orders"]["b"]}</td></tr>
<tr><th scope="row"><code>receipts</code></th><td data-missing>{t("테이블 없음", "No table")}</td><td>{data["receipts"]["b"]}</td></tr>
</tbody></table>
<p class="receipt-key">{t("A에는 영수증 테이블이 없어 금액을 확인할 수 없습니다.", "There is no table to query on A. The amount is unknown there.")}</p>
</div>
<fieldset><legend>{t("같은 상태에서 검사를 바꿔 보세요", "Try three checks on the same data")}</legend>
{"".join(choices)}
<div class="receipt-panels" aria-live="polite" aria-atomic="true">{"".join(panels)}</div></fieldset>
<div class="receipt-next">
<p>{t("하트비트를 기록하는", "We left out")} <code>--wait</code>{t("는 뺐습니다. 두 노드를 따로 읽으므로 복제 지연도 확인하세요.", " because it writes heartbeats. These checks read A and B separately. Check replication progress as well.")}</p>
<p><strong>{t("누락을 발견하면 쓰기 전환을 보류하세요.", "Hold the handoff if a table is missing.")}</strong>
{t("두 사본을 보관하세요. 업무 원장과 필수 테이블 목록을 대조하세요.", "Preserve both copies. Check the application ledger and the list of tables it needs.")}
<code>add-table</code>{t("은 기존 행을 복사하지 않습니다.", " does not copy existing rows.")}</p>
<p class="receipt-key"><a href="{source}">pgduet · {data["client"][:8]} ↗</a> · <a href="{record}">{t("네 번의 검사 기록", "Four runs")} ↗</a></p>
</div>
</section>'''
