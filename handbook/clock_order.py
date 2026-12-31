"""Compare request order with the row timestamps from a single paused subscription pair."""

import hashlib
import json
from pathlib import Path

from .sources import OWNER, require

SOURCE = Path(__file__).with_suffix(".json")
FINGERPRINT = "41d7314cd62e97f9f02a0b7215ab9e3bf9642409f2c06ef2813a581c18bd913c"


def checked(data):
    error = "Review the two inserts, final reads and both conflict logs in clock_order.json."
    require(isinstance(data, dict) and type(data.get("verify_exit")) is int and data["verify_exit"] == 0, error)
    rows = data.get("rows")
    require(isinstance(rows, list) and len(rows) == 2, error)
    for key, row in zip((52, 53), rows):
        require(isinstance(row, dict) and row.get("key") == key, error)
        delay, delta = row.get("after_ack_us"), row.get("stamp_gap_us")
        require(type(delay) is int and delay >= 100_000 and type(delta) is int and 0 < abs(delta) < 5000, error)
        kept, lost = ("a", "b") if delta < 0 else ("b", "a")
        for node in ("a", "b"):
            action = "kept_local" if node == kept else "applied_remote"
            require(row.get(node) == {"read": kept, "resolution": action, "lost": lost}, error)
    # The two examples are observations. A self-consistent edit still needs fresh evidence.
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(encoded).hexdigest() == FINGERPRINT, error)
    return rows


def panel(row, t):
    key = row["key"]
    pause = f'{row["after_ack_us"] / 1000:.3f}'
    delta = row["stamp_gap_us"]
    offset = f'{delta / 1000:+.3f}'.replace("-", "−")
    position = 200 + delta * 28 / 1000
    kept, lost = row["a"]["read"], row["a"]["lost"]
    desc = t(
        f"{key}번. A를 0으로 두면 B의 행 시각은 {offset}ms입니다. 복제 후 두 노드 모두 {kept}를 읽었습니다.",
        f"Key {key}. Relative to A, B stamped its row at {offset} ms. Both nodes then read {kept}.",
    )
    return f'''<article id="key-{key}" aria-labelledby="key-title-{key}">
<h3 id="key-title-{key}">{t(f"주문 {key}번", f"Order {key}")}</h3>
<div class="request">
<span>{t("A 성공 응답", "A replied")}</span>
<span><b aria-hidden="true">→ </b>{pause} ms<b aria-hidden="true"> →</b></span>
<span>{t("B 요청 시작", "Sent to B")}</span>
</div>
<p class="stamps"><span>{t("행 시각 차이", "Row timestamps")} <bdi>B − A</bdi></span><strong>{offset} ms</strong></p>
<svg role="img" aria-label="{desc}" viewBox="0 0 368 128" xmlns="http://www.w3.org/2000/svg">
<path d="M60 26H340 M60 76H340" stroke="#8499b3" stroke-width="1.5"/>
<path d="M60 15V90 M130 15V90 M270 15V90 M340 15V90" stroke="#b5c4d6" stroke-dasharray="3 4"/>
<path d="M200 10V91" stroke="#445d78" stroke-width="1.5"/>
<path d="M200 76H{position:.3f}" stroke="#096853" stroke-width="5"/>
<path d="M200 14l12 12-12 12-12-12Z" fill="#154fc5" stroke="white" stroke-width="2"/>
<circle cx="{position:.3f}" cy="76" r="11" stroke="white" stroke-width="2" fill="#096853"/>
<g text-anchor="middle" fill="#102644" font-size="17">
<text x="60" y="116">−5 ms</text><text x="200" y="116">0</text><text x="340" y="116">+5 ms</text>
<g font-size="19" font-weight="700"><text x="17" y="32">A</text><text x="17" y="82">B</text></g></g></svg>
<div class="reads">
<div>{t("두 서버의 최종값", "Both nodes read")} <code>{kept}</code></div>
<div>{t("충돌 기록", "In conflict log")} <code>{lost}</code></div>
</div>
<p class="resolutions"><span>A <code>{row["a"]["resolution"]}</code></span> <span>B <code>{row["b"]["resolution"]}</code></span></p>
</article>'''


def render(lang):
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    rows = checked(data)

    def t(ko, en):
        return ko if lang == "ko" else en

    source = f'{OWNER}/pgduet/blob/{data["client"]}/sql/pgduet.sql#L394-L410'
    panels = "\n".join(panel(row, t) for row in rows)
    if lang == "ko":
        opening = """두 VM에서 복제를 잠시 멈췄습니다. A에 주문 52번을 <code>a</code>로 저장했습니다.
성공 응답을 받고 약 100ms 뒤, B에 같은 번호를 <code>b</code>로 저장했습니다. 53번도 같은 순서로 보냈습니다."""
        answer = """그림에서 A의 행 시각을 0으로 두었습니다. B가 찍은 시각은 52번에선 왼쪽, 53번에선 오른쪽입니다.
두 서버의 시계가 서로 달랐습니다. 이때 pgduet은 더 늦은 시각(<code>pgduet_ts</code>)이 찍힌 행을 남겼습니다."""
        action = """복제를 다시 켜자 양쪽 값이 같아졌고 <code>verify</code>는 0으로 끝났습니다.
<strong>52번의 두 번째 값은 충돌 기록에만 남았습니다.</strong> 양쪽 쓰기를 멈추고 두 서버의 <code>pgduet.conflict_log</code>와
앱의 성공 응답을 주문별로 대조하세요. 운영자가 확인한 뒤 한 곳에서만 쓰기를 재개합니다."""
    else:
        opening = """We paused replication between two VMs. We inserted order 52 with value <code>a</code> on A.
About 100 ms after A acknowledged it, we inserted the same key with value <code>b</code> on B. We repeated this for order 53."""
        answer = """Each plot puts A’s timestamp at zero. B’s timestamp falls to the left for order 52 and to the right for 53.
The clocks were out of sync. For these conflicting inserts, pgduet kept the row with the later timestamp (<code>pgduet_ts</code>)."""
        action = """After replication resumed, both nodes read the same values. <code>verify</code> exited 0.
<strong>For order 52, only the conflict log kept the second value.</strong> Pause writes on both sides.
Match each node’s <code>pgduet.conflict_log</code> against the app’s receipts by order ID. An operator must confirm a single writer before resuming."""
    return f'''<section id="two-clocks" aria-labelledby="clock-title">
<div class="clock-copy">
<p class="clock-kicker">PostgreSQL · A {data["version_a"]} / B {data["version_b"]}</p>
<h2 id="clock-title">{t("나중에 쓴 값이 남았을까요?", "Did the second write survive?")}</h2>
<p>{opening}</p>
</div>
<fieldset>
<legend>{t("같은 순서로 보낸 두 주문", "Two orders, same request sequence")}</legend>
<input id="pick-52" name="clock-key" type="radio" checked><label for="pick-52">{t("52번", "Order 52")}</label>
<input id="pick-53" name="clock-key" type="radio"><label for="pick-53">{t("53번", "Order 53")}</label>
<div class="clock-panels" aria-live="polite" aria-atomic="true">
{panels}
</div>
</fieldset>
<div class="clock-copy clock-answer">
<p>{answer}</p>
<p>{action}</p>
<p class="clock-link"><a href="{source}">{t("두 행을 비교한 코드", "How pgduet compared the rows")} ↗</a> · <code>{data["client"][:8]}</code></p>
</div>
</section>'''
