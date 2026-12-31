"""One recorded, operator-approved handoff. Rendering requires no database or network."""
import json
import re
from hashlib import sha256
from html import escape as e

from . import cases, drain, prepared, sources
from .sources import OWNER, ROOT, SITE, require

HERE = ROOT / "handbook"
EXAMPLE = ROOT / "examples" / "approved_route"
REPO = OWNER + "/duet-lab"
ROUTE = ("A", "A", "A", "A", "A", "B", "B", "B")
PERMISSION = ("A", "A", "-", "A", "B", "B", "B", "-")
SAMPLES = (0, None, 1, 2, 3, 4, None, None)


def check_images(images):
    require(len(images) == 2 and images[0] != images[1] and
            all(re.fullmatch(r"sha256:[a-f0-9]{64}", value) for value in images),
            "Expected distinct image IDs for the two versions.")


def compare(data, reports):
    """Compare results across architectures. The two local image IDs may differ."""
    validate(data)
    require(len(reports) == len(data["runs"]), "Expected a report from each PostgreSQL version.")
    check_images([r["image_id"] for r in reports])
    common = {k: data[k] for k in ("driver", "haproxy", "lua", "pgduet", "sources")}
    for expected, report in zip(data["runs"], reports):
        actual = {k: v for k, v in report.items() if k != "image_id"}
        target = dict(common, result=expected)
        changed = [key for key in sorted(set(target) | set(actual))
                   if key not in actual or key not in target or
                   json.dumps(target[key], sort_keys=True) != json.dumps(actual[key], sort_keys=True)]
        require(not changed, "Review PostgreSQL " + expected["version"] + " · " + ", ".join(changed))


def validate(data):
    runs = data["runs"]
    require([r["version"] for r in runs] == ["16.16", "19.0"], "Review the two PostgreSQL versions.")
    require(data["pgduet"] == "7c43941ca9c91937f35e6e56a7ef3ead306cbf7b", "Check the pgduet revision.")
    require((data["haproxy"], data["lua"]) == ("3.2.31", "5.4.9"), "Check the proxy and Lua versions.")
    check_images(data["images"])
    require(data["driver"] == "3.3.11", "Check the Psycopg version.")
    names = ("config.py", "approval.lua", "rehearse.py", "postgres.py")
    require(set(data["sources"]) == set(names), "Unexpected exercise sources.")
    for name in names:
        digest = sha256((EXAMPLE / name).read_bytes()).hexdigest()
        require(data["sources"][name] == digest, "Repeat the two-node test after changing " + name)
    for run in runs:
        expected = {
            "version": run["version"], "writers": ["A", "B"], "closed": [35] * 5,
            "states": ["HELD", "OPEN", "HELD", "HELD", "HELD", "HELD", "OPEN", "HELD"],
            "direct_rejections": ["42501"] * 5, "direct_rollbacks": ["A", "B"],
            "orders_a": [1, 2, 3], "orders_b": [1, 2, 3],
            "moves_a": 0, "moves_b": 0, "foreign_keys_ok": True,
        }
        require(json.dumps(expected, sort_keys=True) == json.dumps(run, sort_keys=True),
                "Check orders, attempts, privileges and route transitions against the two-node run.")


# A caption for the timeline, an observation and the decision it informed.
TEXT = {
    "ko": [
        ("시작", "A와 B가 정상이면 바로 쓸 수 있을까?",
         "주문 1번은 양쪽에 있습니다. 앱은 A에만 쓸 권한이 있지만, 처음 시작한 프록시는 운영자가 열기 전까지 연결을 받지 않습니다.",
         "연결 종료"),
        ("주문 2", "A가 주문 2번을 받았다",
         "운영자가 A의 주소와 권한을 확인하고 연결을 열었습니다. 앱이 주문 2번의 성공 응답을 받았고, B에도 같은 주문이 복제됐습니다.",
         "주문 2번 저장"),
        ("A 중단", "A가 멈췄다",
         "A를 끄자 프록시가 장애를 감지하고 연결을 닫았습니다. B에는 주문 2번이 있지만 앱이 직접 접속해도 쓰기 권한이 없습니다.",
         "연결 종료"),
        ("A 복귀", "A가 돌아와도 연결은 닫혀 있다",
         "상태 검사는 통과했지만 프록시는 연결을 닫아 뒀습니다. 같은 앱 계정으로 A에 직접 접속하자 쓰기가 됐습니다. 이 시험 값은 즉시 롤백했습니다.",
         "연결 종료"),
        ("권한 이동", "B에 권한을 줘도 목적지는 A",
         "운영자가 A를 잠시 다시 열고 닫았습니다. 두 서버 모두 쓰기를 거부하는지 확인하고 주문을 대조한 뒤 B에만 권한을 줬습니다. 프록시에는 A가 지정돼 있어 연결이 열리지 않았습니다.",
         "연결 종료"),
        ("B 대기", "B를 지정해도 승인은 다시 필요하다",
         "이전 프록시를 종료하고 B를 지정한 새 프로세스를 시작했습니다. A에 내린 승인은 B에 적용되지 않았습니다. B에 직접 쓴 시험 값은 롤백했습니다.",
         "연결 종료"),
        ("주문 3", "B가 주문 3번을 받았다",
         "운영자가 B의 주소와 권한을 다시 확인하고 연결을 열었습니다. 앱은 B에서 주문 3번의 성공 응답을 받았습니다. 이제 A의 기록과 맞춰 봅니다.",
         "주문 3번 저장"),
        ("대조", "두 서버에 1·2·3번이 남았다",
         "경로를 닫고 B의 쓰기 권한도 거뒀습니다. 양쪽에서 주문 번호를 직접 읽고 외래 키까지 검사했습니다. 연결 시험에 쓴 moves 테이블은 두 곳 다 비어 있었습니다.",
         "양쪽 대조 완료"),
    ],
    "en": [
        ("Start", "Both nodes look healthy. Can the app write?",
         "Both nodes have order 1. The app has write privileges on A only. The proxy starts with the route closed until an operator approves it.",
         "Connections closed"),
        ("Order 2", "A accepts order 2",
         "The operator checks A’s address and privileges, then opens the route. The app gets a receipt for order 2. The same order reaches B.",
         "Order 2 saved"),
        ("A stops", "A goes offline",
         "The proxy detects the failure and closes the route. B has order 2. The app still lacks permission to insert there, even on a direct connection.",
         "Connections closed"),
        ("A returns", "A can write again. The route stays closed.",
         "The probe passed. The proxy still refused new connections. With the same app login we could insert directly into A. We rolled that test write back immediately.",
         "Connections closed"),
        ("Grants", "B has the grant. The proxy still points to A.",
         "The operator briefly reopens A, closes the route and revokes A’s grant. After checking that neither node accepts writes and comparing the orders, the operator grants writes on B alone.",
         "Connections closed"),
        ("B waits", "A new process selects B",
         "We stopped the previous proxy and started a new one pointing to B. Approval for A did not carry over. A direct insert on B succeeded and was rolled back.",
         "Connections closed"),
        ("Order 3", "B accepts order 3",
         "The operator checks B’s address and privileges and opens the route. The app gets a receipt from B for order 3. It’s time to check A’s copy.",
         "Order 3 saved"),
        ("Compare", "Both copies have orders 1, 2 and 3",
         "The operator closes the route and revokes writes on B. Reading both order lists and checking foreign keys confirms the result. Neither copy of the test table moves contains a row.",
         "Copies checked"),
    ],
}


def pick(lang):
    return lambda ko, en: ko if lang == "ko" else en


def event(run, index, lang):
    sample = SAMPLES[index]
    if sample is not None:
        n = run["closed"][sample]
        return f"{n} / {n} {TEXT[lang][index][3]}"
    if index == 7:
        return TEXT[lang][index][3] + " · moves = 0"
    order = 2 if index == 1 else 3
    return run["writers"][order - 2] + " · " + TEXT[lang][index][3]


def database(run, lang, index, node, y):
    t = pick(lang)
    offline = index == 2 and node == "A"
    allowed = PERMISSION[index] == node
    tone = "lost" if offline else "writer" if allowed else "reader"
    caption = t("접속 불가", "Offline") if offline else (
        t("쓰기 허용", "Can write") if allowed else t("쓰기 차단", "No grant")
    )
    # Only show a copy after it has been observed. At step seven the
    # app has a receipt from B; the final read of A is still outstanding.
    count = 1 if index == 0 else 3 if index == 7 or index == 6 and node == "B" else 2
    orders = run["orders_" + node.lower()][:count]
    if offline or (index == 6 and node == "A"):
        labels = f'<text class="unknown" x="536" y="22">{t("확인 전", "To check") if not offline else "—"}</text>'
        ids = t("확인 불가", "unverified")
    else:
        labels = "".join(
            f'<g class="receipt" transform="translate({536 + n * 33} 0)">'
            f'<rect y="-1" width="28" height="32" rx="4"/><text x="14" y="22">{order}</text></g>'
            for n, order in enumerate(orders)
        )
        ids = ", ".join(map(str, orders))
    name = f"{node} · {caption} · {t('주문', 'Orders')} {ids}"
    return f'''<g class="db {tone}" transform="translate(0 {y})">
<path class="base" d="M413 31v12c0 30 102 30 102 0V31z"/>
<ellipse class="top" cx="464" cy="31" rx="51" ry="21"/>
<path class="casing" d="M422 -32v59c0 24 84 24 84 0v-59z"/>
<path class="shine" d="M489 -25v59l8 -4v-59z"/>
<ellipse class="top" cx="464" cy="-32" rx="42" ry="17"/>
<ellipse class="inner" cx="464" cy="-32" rx="29" ry="10"/>
<path class="rib" d="M422 15c0 24 84 24 84 0"/>
<circle cx="493" cy="25" r="3" class="led"/>
<text class="node" x="464" y="15">{node}</text>
<text class="role" x="536" y="-13">{caption}</text>{labels}
</g>''', name


def diagram(run, lang, index):
    t = pick(lang)
    mode, target = run["states"][index], ROUTE[index]
    active = mode == "OPEN"
    y = 75 if target == "A" else 242
    offset = 1 if target == "A" else -1
    dest = f"M290 158H324Q341 158 341 {158 - 17 * offset}V{y + 17 * offset}Q341 {y} 358 {y}H409"
    a, desc_a = database(run, lang, index, "A", 75)
    b, desc_b = database(run, lang, index, "B", 242)
    status = t("연결 허용", "Open") if active else t("연결 차단", "Closed")
    desc = f"{t('앱에서', 'App to')} {target} · {status}. {desc_a}. {desc_b}."
    direct = ""
    if index in (3, 5):
        # One test transaction bypassed the proxy and was rolled back.
        node = run["direct_rollbacks"][0 if index == 3 else 1]
        require(node == target, "The direct test must name the selected server.")
        path, tip, label_y = (
            ("M102 106H116Q132 106 132 90V67Q132 49 150 49H408", 49, 35)
            if node == "A" else
            ("M115 185H124Q142 185 142 203V272Q142 290 160 290H374Q397 290 397 269V266H408", 266, 276)
        )
        label = t("직접 쓰기 후 롤백", "Direct write rolled back")
        desc += t(f" {node}에 직접 쓴 시험 행은 롤백했습니다.", f" A direct write to {node} was rolled back.")
        direct = f'''<g class="direct" data-node="{node}">
<path class="track" pathLength="1" d="{path}"/><path class="end" d="M405 {tip - 7}l13 7-13 7z"/>
<text x="267" y="{label_y}">{e(label)}</text></g>'''
    gate = ("M235 158l12 12 24-26" if active else "M235 158h34")
    network = ('''<path d="M464 153v26"/><path d="M456 159l16 16m-16 0 16-16"/>''' if index == 2 else
               '''<path d="M456 148v32m-6-6 6 6 6-6M472 180v-32m-6 6 6-6 6 6"/>''')
    name = f"{lang}-{index + 1}"
    return f'''<svg class="scene {mode.lower()}" viewBox="0 0 650 320" role="img" aria-labelledby="art-{name}" lang="{lang}">
<title id="art-{name}">{e(desc)}</title>
<g class="wire"><path d="M123 158H209"/><path class="out" d="{dest}"/></g>
<g class="pulse"><path d="M123 158H203"/><path class="out" d="{dest}"/></g>
<path class="tip" d="M403 {y - 6}l9 6-9 6"/>
<g class="sync {'broken' if index == 2 else ''}">{network}</g>
{direct}<g class="client">
<rect class="frame" x="25" y="114" width="100" height="76" rx="9"/>
<rect x="33" y="122" width="84" height="58" rx="3"/>
<path class="frame" d="M67 190h16v12l12 3v3H55v-3l12-3z"/>
<path class="slip" d="M52 163V95l6-5 6 5 6-5 6 5 6-5 6 5 6-5 6 5v68l-6-5-6 5-6-5-6 5-6-5-6 5-6-5z"/>
<path class="lines" d="M62 110h26m-26 11h19m-19 11h26m-26 12h12"/>
<circle cx="75" cy="185" r="2"/>
<text x="75" y="240">{t('주문 앱', 'Order app')}</text>
</g>
<g class="gate">
<text class="target" x="252" y="92">HAProxy</text>
<circle cx="252" cy="158" r="45"/><circle class="ring" cx="252" cy="158" r="36"/>
<path class="mark" d="{gate}"/>
<text class="mode" x="252" y="236">{mode} · {target}</text>
</g>{a}{b}</svg>'''


def article(data, lang, stages, decisions):
    t = pick(lang)
    run = data["runs"][0]
    lesson = t("A가 돌아오면 주문은 어디로 갈까?", "Where does the next order go when A returns?")
    intro = t("주문 2번을 저장한 직후 A가 멈췄습니다. 다음 주문을 받기까지 앱과 두 서버에 무슨 일이 있었는지 따라가 보세요.",
              "A stopped just after saving order 2. Follow the app and both servers until the next order gets a receipt.")
    readme = REPO + "/blob/main/examples/approved_route/" + t("README.ko.md", "README.md")
    frames, choices, trace = [], [], []
    for i, (short, heading, text, _) in enumerate(TEXT[lang]):
        n = i + 1
        target = ROUTE[i]
        mode = run["states"][i]
        label = event(run, i, lang)
        hold = mode == "HELD"
        type_ = "done" if i == 7 else ("held" if hold else "open")
        icon = '<path d="M5 5l12 12M5 17 17 5"/>' if type_ == "held" else '<path d="M3 11l6 6L19 5"/>'
        choices.append(f'''<li><button type="button" data-step="{n}" aria-controls="step-{lang}-{n}" aria-label="{n:02} {e(short)}">
<span>{n:02}</span> <b>{e(short)}</b></button></li>''')
        frames.append(f'''<section id="step-{lang}-{n}" class="stage {type_}" data-index="{n}" aria-labelledby="title-{lang}-{n}">
<div class="drawing">{diagram(run, lang, i)}</div>
<div class="caption">
<p class="counter">{t("기록", "Step")} {n:02} <span>/ 08</span></p>
<h2 id="title-{lang}-{n}">{e(heading)}</h2>
<p>{e(text)}</p>
<p class="outcome"><svg viewBox="0 0 22 22" aria-hidden="true">{icon}</svg>{e(label)}</p>
</div></section>''')
        trace.append(f'<tr><th scope="row">{n:02} · {e(short)}</th><td><code>{mode} · {target}</code></td><td>{e(label)}</td></tr>')
    total = sum(run["closed"])
    sample = run["closed"][0]
    other = t("en", "ko")
    result = REPO + "/blob/main/examples/approved_route/observed.json"
    evidence = t(
        f"PostgreSQL 16.16과 19.0에서 각각 다섯 구간에 {sample}번씩 연결을 시도했습니다. 버전마다 {total}번 모두 연결이 끊겼고, 시험용 moves 테이블에는 한 줄도 남지 않았습니다.",
        f"On PostgreSQL 16.16 and again on 19.0, we made {sample} connection attempts in each of five closed intervals. All {total} connections closed on each version. Neither copy of the test table moves had a row.",
    )
    warning = t(
        "주문 1번은 미리 넣은 값입니다. 성공 응답을 받은 주문은 A의 2번과 B의 3번입니다. 차단 시험은 별도 테이블에 쓰기를 시도했습니다.",
        "Order 1 was already there. The app received two confirmations, order 2 from A and order 3 from B. The connection tests targeted a separate table.",
    )
    limit = t(
        "프록시가 장애를 감지하기 전의 쓰기와 DB에 직접 연결한 세션은 별도로 확인하세요. 연결이 끊겨 응답을 놓친 주문은 주문 번호로 조회한 뒤 재시도 여부를 결정합니다.",
        "Check writes made before detection and any sessions that bypassed the proxy. If a connection closed before the app got a reply, look up the order by ID before deciding whether to retry.",
    )
    # A duplex sheet. Stop at step four and let a partner explain why A is still closed.
    frames.insert(4, f'''<aside class="paper pause">
<h2>{t("다음 주문을 받기 전에", "Before taking the next order")}</h2>
<p>{e(limit)}</p>
<p><strong>{t("둘이서 연습할 때", "With a partner")}</strong> {t("한 사람은 주문을 받은 앱을, 다른 사람은 DB를 맡습니다. 뒷장을 보기 전에 각자 확인할 주문 번호와 닫아 둘 연결을 말해 보세요.", "One person runs the app and the other runs the database. Before turning the page, name the orders you need to check and the connections to keep closed.")}</p>
<p class="source">{t("그림의 숫자는 주문 번호입니다. 쓰기 권한은 앱 계정 기준입니다.", "Numbers are order IDs. Grants refer to the app account.")} <b>1 / 2</b></p></aside>
<div class="paper turn">
<p class="kicker">pgduet <span>/</span> PostgreSQL 16.16 · 19.0</p>
<h2>{t("주문 3번을 B가 받으려면?", "What has to change before B accepts order 3?")}</h2>
<p class="intro">{t("앱 계정의 쓰기 권한과 프록시가 가리키는 서버를 한 줄씩 비교해 보세요.", "Compare the app’s write grants with the proxy destination in each drawing.")}</p></div>''')
    return f'''<article lang="{lang}" id="story-{lang}" data-title="{e(lesson)}">
<header><div class="width bar">
<a class="brand" href="index.html?lang={lang}">{cases.LOGO}Duet Lab</a>
<nav aria-label="{t('도구와 문서', 'Tools and documents')}">
<a class="guide" href="guide.html?lang={lang}">{t("안내서", "Guide")}</a>
<a class="language" href="?lang={other}#story-{other}" hreflang="{other}" lang="{other}">{t("English", "한국어")}</a>
<a class="save" href="route.html" download="Duet-PostgreSQL.html" hidden><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5"/></svg>{t("저장", "Save")}</a>
</nav></div></header>
<div class="width copy">
<p class="kicker">pgduet <span>/</span> PostgreSQL 16.16 · 19.0</p>
<h1>{e(lesson)}</h1>
<p class="intro">{e(intro)}</p>
<div class="player" role="region" aria-label="{t("두 노드의 주문 기록", "Order history across two nodes")}">
<ol class="seeker controls" aria-label="{t("단계 선택", "Select a step")}" hidden>{"".join(choices)}</ol>
<div class="scenes">{"".join(frames)}</div>
<div class="deck controls" hidden>
<div class="arrows">
<button class="previous" type="button" aria-label="{t("이전 단계", "Previous step")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12H4m7-7-7 7 7 7"/></svg></button>
<button type="button" class="play" data-play="{t('재생', 'Play')}" data-pause="{t('멈춤', 'Pause')}" data-replay="{t('다시 보기', 'Replay')}"><svg aria-hidden="true" viewBox="0 0 20 20"><path class="go" d="M4 2l13 8L4 18z"/><path class="stop" d="M4 3h4v14H4zm8 0h4v14h-4z"/></svg><span>{t("재생", "Play")}</span></button>
<button class="next" type="button" aria-label="{t("다음 단계", "Next step")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h16m-7-7 7 7-7 7"/></svg></button>
</div>
<span class="hint">{t("← →  한 단계씩", "← →  Step through")}</span>
<a class="jump" href="#record-{lang}" aria-label="{t('시험 기록 보기', 'View test log')}">
<span class="long">{t("시험 기록 보기", "View test log")}</span><span class="short">{t("기록", "Log")}</span> <span aria-hidden="true">↓</span></a>
</div>
<p class="sr" role="status" aria-atomic="true"></p></div>
<p class="context">{t("그림 속 숫자는 주문 번호입니다. 쓰기 권한은 앱 계정 기준이며, 재생 속도는 실제 경과 시간과 다릅니다.",
"Numbers on the diagram are order IDs. Grants apply to the app account. Playback is not real time.")}</p>
<section id="record-{lang}" class="record">
<div><h2>{t("연결을 닫은 동안 쓰기가 성공했을까?", "Did any test writes get through?")}</h2>
<p>{e(warning)}</p><p>{e(evidence)}</p>
<p class="detail">HAProxy {e(data['haproxy'])} · Lua {e(data['lua'])}<span>{e(data['environment'])} · {e(data['date'])}</span></p>
</div><table>
<caption class="sr">{t("한 버전에서 확인한 연결과 주문", "Observed connections and orders per version")}</caption>
<thead><tr><th scope="col">{t("시점", "Step")}</th><th scope="col">{t("경로", "Route")}</th><th scope="col">{t("확인한 결과", "Observation")}</th></tr></thead>
<tbody>{"".join(trace)}</tbody>
</table></section>
<section class="notes"><h2>{t("응답을 못 받은 주문이 있다면", "What if the app lost a receipt?")}</h2>
<p>{e(limit)}</p>
<p>{t("이 실습은 두 노드를 쓰는 별도 HAProxy 예제입니다. Duet Lab RC2에는 포함되지 않습니다.",
"This is a separate HAProxy exercise for a two-node pair. It was added after Duet Lab RC2.")}</p>
<p class="links"><a href="{readme}">{t("직접 따라 하기", "Run the exercise")} ↗</a>
<a href="{result}">{t("측정값 JSON", "Recorded JSON")} ↗</a>
<a href="flow.html?tool=pgduet&amp;lang={lang}&amp;step=1">{t("주문 개수만 같다면?", "When counts agree but IDs differ")}</a></p></section>
{drain.render(lang, stages, readme)}
{prepared.render(lang, decisions, readme)}
<p class="paper source"><a href="{SITE}route.html?lang={lang}">fjvbn2003.github.io/duet-lab/route.html?lang={lang}</a><b>2 / 2</b></p>
</div></article>'''


def render():
    data = json.loads((EXAMPLE / "observed.json").read_bytes())
    validate(data)
    stages = drain.validate(data, json.loads((EXAMPLE / "drain.json").read_bytes()))
    decisions = prepared.validate(data, json.loads((EXAMPLE / "prepared.json").read_bytes()))
    css = "\n".join((HERE / name).read_text(encoding="utf-8") for name in ("route.css", "prepared.css"))
    js = (HERE / "route.js").read_text(encoding="utf-8")
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{sources.policy(js, css)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Where does the next order go? · A가 돌아오면 주문은 어디로 갈까? · Duet Lab</title>
<meta name="description" content="Follow two orders through a PostgreSQL outage and an operator-approved handoff. PostgreSQL 두 노드에서 주문 두 건으로 살펴본 수동 전환.">
{sources.ICON_LINK}
<link rel="canonical" href="{SITE}route.html">
<meta property="og:title" content="A is back. Can it take the next order? · Duet Lab">
<meta property="og:description" content="Two PostgreSQL nodes, two receipts and five intervals with the route closed. Replay the eight observations or read the test log.">
<meta property="og:type" content="article">
<meta property="og:url" content="{SITE}route.html">
<meta property="og:image" content="{SITE}route-postgres.en.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Orders 1 and 2 are on both servers. A still allows writes. The proxy is closed.">
<meta name="twitter:card" content="summary_large_image">
<style>{css}</style>
</head>
<body><main>{article(data, "en", stages, decisions)}{article(data, "ko", stages, decisions)}</main>
<script>{js}</script>
</body></html>
'''

if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Compare fresh test results with the illustrated order history.")
    parser.add_argument("pg16", type=Path)
    parser.add_argument("pg19", type=Path)
    args = parser.parse_args()
    try:
        observed = json.loads((EXAMPLE / "observed.json").read_bytes())
        compare(observed, [json.loads(p.read_bytes()) for p in (args.pg16, args.pg19)])
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        parser.error(str(error))
    print("PASS · PostgreSQL 16.16 and 19.0 match all eight steps")
