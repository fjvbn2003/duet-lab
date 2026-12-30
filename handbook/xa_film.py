"""Six scenes from the two MariaDB trials. Playback seconds differ from the clock on the hosts."""


def film(lang, report, ledger, ticket):
    def t(ko, en):
        return ko if lang == "ko" else en

    rollback, commit = report["trials"]
    one, two = rollback["pending"], commit["pending"]
    before = t("결정 전", "Before the decision")
    undone = t("취소 뒤", "After rollback")
    kept = t("확정 뒤", "After commit")
    number = report["fixture"]["prepared_order"]

    def slip(label):
        return f'<div class="prop" aria-hidden="true">{ticket(number)}<b>{label}</b></div>'

    def matching():
        pair = "".join(f'<span>{host}{ticket(number)}</span>' for host in "AB")
        return f'<div class="prop" aria-hidden="true"><div class="match">{pair}</div><b>{t("같은 거래 식별자", "Matching transaction IDs")}</b></div>'

    frames = []

    def scene(at, stamp, label, headline, caption, art):
        index = len(frames) + 1
        frames.append(f'''<section data-scene="{index}" data-start="{at}" hidden>
<div class="observed"><span>{label}</span><span>{stamp}</span></div>
<h3>{headline}</h3>
<div class="stage">{art}</div>
<p class="line">{caption}</p></section>''')

    def clock(reading, key="observed_at"):
        stamp = reading[key]
        return f'<time datetime="{stamp}">{stamp[11:19]} UTC</time>'

    first = t("첫 번째 실험", "First trial")
    second = t("두 번째 실험", "Second trial")
    scene(0, clock(one), first,
          t("주문 2번을 A에 한 번 보냈습니다.", "We sent order 2 to A once."),
          t("두 서버에서 주문을 조회했습니다. 아직 1번만 보입니다.",
            "We checked both order lists. Only order 1 was visible."),
          ledger(t, one, before) + slip(t("결정 대기", "Awaiting a decision")))
    scene(6, clock(one, "checked_at"), first,
          t("A도 한 건, B도 한 건. 주문이 두 건일까요?", "One pending on each server. Two orders?"),
          t("거래 식별자를 대조했습니다. 두 서버에서 같은 거래를 본 겁니다.",
            "The transaction IDs matched. Both servers were reporting the same order."),
          ledger(t, one, before) + matching())
    scene(12, clock(rollback["settled"]), first,
          t("A에서 2번을 취소했습니다.", "We rolled back order 2 on A."),
          t("양쪽 모두 대기 건수가 0이 됐습니다. 주문 목록에는 1번만 남았습니다.",
            "Both counts fell to zero. The lists still showed only order 1."),
          ledger(t, rollback["settled"], undone) + slip(t("취소", "Rolled back")))
    scene(17, clock(two), second,
          t("같은 조건에서 새로 시작했습니다.", "We started again with a fresh order."),
          t("다시 A에만 주문을 보냈습니다. 두 서버에 대기 한 건씩이 보입니다.",
            "Again, we sent order 2 only to A. Each server showed one pending transaction."),
          ledger(t, two, before) + slip(t("새 주문 2번", "A new order 2")))
    scene(22, clock(commit["settled"]), second,
          t("이번에는 A에서 2번을 확정했습니다.", "This time we committed order 2 on A."),
          t("복제가 끝난 뒤 B에서도 2번이 보였습니다. 대기 건수는 다시 0입니다.",
            "Once B caught up, it also showed order 2. Both counts returned to zero."),
          ledger(t, commit["settled"], kept) + slip(t("확정", "Committed")))

    # Use one row per host so a reader can compare the two trials without scrolling.
    def orders(trial, node):
        values = trial["settled"]["orders"][node]
        tags = "".join(ticket(v, "kept" if v == number else "") for v in values)
        return f'<td data-orders="{",".join(map(str, values))}"><div class="slips">{tags}</div></td>'

    def compare(node):
        return f'<tr><th scope="row">{node}</th>{orders(rollback, node)}{orders(commit, node)}</tr>'

    final = f'''<table class="ledger comparison" aria-label="{t("실험별 주문 번호", "Order IDs in each trial")}">
<thead><tr><th scope="col">{t("서버", "Node")}</th>
<th scope="col">{undone} {clock(rollback["settled"])}</th>
<th scope="col">{kept} {clock(commit["settled"])}</th></tr></thead>
<tbody>{compare("A")}{compare("B")}</tbody></table>'''

    scene(28, one["observed_at"][:10] + " · UTC", t("두 실험 비교", "Both trials"),
          t("둘 다 대기 0건. 어디에 2번이 남았나요?", "Nothing pending. Did order 2 go through?"),
          t("다시 주문해 달라고 하기 전에 주문 내역과 결제 기록, 고객에게 보낸 답을 대조하세요.",
            "Before suggesting a retry, check the orders, the payment record and the reply the customer received."),
          final)

    other = t("en", "ko")
    return f'''<dialog id="film-{lang}" class="film" lang="{lang}" aria-labelledby="title-{lang}" hidden>
<div class="strip">
<h2 id="title-{lang}">MariaDB · {t("주문 2번", "Order 2")}</h2>
<button data-translate lang="{other}">{t("English", "한국어")}</button>
<button data-close>{t("닫기", "Close")}</button>
</div>
<div class="scenes" aria-live="polite" aria-atomic="true">{"".join(frames)}</div>
<div class="transport">
<div class="position">
<span class="number"></span>
<input type="range" aria-label="{t("재생 위치", "Playback position")}" min="0" max="36" value="0">
<span class="elapsed"></span>
</div>
<div class="buttons">
<button data-prev>{t("이전", "Previous")}</button>
<button data-play data-start-label="{t("재생", "Play")}" data-stop-label="{t("멈춤", "Pause")}"
 data-again-label="{t("다시 보기", "Replay")}">{t("재생", "Play")}</button>
<button data-next>{t("다음", "Next")}</button>
</div></div></dialog>'''
