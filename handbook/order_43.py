"""Build a two-receipt exercise from the SQLite restores and the checked Lab archives."""

import json
import re
from pathlib import Path

from duet_lab.portable import prepare
from duet_lab.protocol import parse_json
from duet_lab.recovery_view import exact

from .sources import ROOT, SITE, require

HERE = Path(__file__).resolve().parent
REVISION = "0dbd058c6678de1c3097d1298b2adc56c0c70132"
CLOSE = "b.at-close"
AFTER = "b.after"
OPTIONS = [[CLOSE], [AFTER], [AFTER, CLOSE], [CLOSE, AFTER]]
RELEASES = {
    "v0.1.0-rc.1": "de9d1a7a29aacecb562f5dab1e92b6d0aa213a2a9c8efb6157c43d66b9d04e0d",
    "v0.1.0-rc.2": "f5b8e68e8b069fb6ad26aea69864a7309596a5ae66c68e449dbf6436ba6be5a1",
}


def readings(data):
    """A successful integrity check admits both copies. Only one holds order 43."""
    try:
        require(
            data["synthetic"] is True and data["through"] == REVISION and data["prereleases"] == RELEASES,
            "Check the two releases and the date of this comparison.",
        )
        order_ids = [42, 43]
        expected = {
            "client": order_ids,
            "a": order_ids,
            CLOSE: order_ids,
            AFTER: [42],
            "b.rollback": order_ids,
        }
        require(exact(data["order_ids"], expected), "Use the two independent restores.")
        for name in ("local", "guests"):
            trial = data["restores"][name]
            require(
                trial["integrity"] == ["ok", "ok"]
                and len(set(trial["sha256"])) == 2
                and all(re.fullmatch("[a-f0-9]{64}", h) for h in trial["sha256"]),
                "Check both SQLite backups.",
            )

        codes = {}
        for label, expected_codes in (("earlier", [0, 1, 0, 1]), ("checked", [0, 1, 2, 2])):
            runs = data["runs"][label]
            require([run["b"] for run in runs] == OPTIONS, "Use the recorded argument order.")
            codes[label] = [run["code"] for run in runs]
            require(exact(codes[label], expected_codes), "Check the four exit codes.")
            for run in runs:
                if run["code"] == 2:
                    require(run["refused"] == "--b" and run["details"] is None, "Expect a refusal.")
                else:
                    missing = ["r-043\tack\tmatch\tmissing\tdifferent"] if run["code"] else []
                    require(run["details"] == missing, "Check the exception list for order 43.")

        seen = {"checked": set(), "earlier": set()}
        for item in data["archives"]:
            group = "checked" if item["source"] == REVISION else "earlier"
            require(
                re.fullmatch("[a-f0-9]{64}", item["archive"])
                and item["archive"] not in seen["earlier"] | seen["checked"]
                and exact(item["exits"], codes[group]),
                "Confirm the four outcomes for each archive.",
            )
            seen[group].add(item["archive"])
        require(
            len(seen["earlier"]) == 55
            and len(seen["checked"]) == 2
            and set(RELEASES.values()) <= seen["earlier"],
            "Review which archives the illustration covers.",
        )
        return codes
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Incomplete restore exercise.") from exc


def article(lang, inputs, codes):
    ko = lang == "ko"

    def say(left, right):
        return left if ko else right

    opp = say("en", "ko")
    title = say("43번 주문이 돌아왔을까요?", "Is order 43 back?")

    def slip(key):
        paid = key == "b.at-close"
        label = say("마감 때의 B", "B at close") if paid else say("복원한 B", "Restored B")
        entries = inputs[key]

        def line(x):
            found = x in entries
            return f"""<div class="line {"present" if found else "absent"}"><span class="mark" aria-hidden="true">{"✓" if found else "×"}</span><strong>{x}</strong><span>{say("있음", "Present") if found else say("누락", "Missing")}</span></div>"""

        return f'''<section class="slip {"complete" if paid else "incomplete"}" data-file="{key}">
<header><code>{key}</code><h3>{label}</h3></header>
{line(42)}{line(43)}
<p class="state">{say("두 건", "Two orders") if paid else say("한 건", "One order")}</p>
</section>'''

    labels = [say("일치", "Match"), say("43번 누락", "43 missing"), say("검사 중단", "Stopped")]

    def answer(n):
        return f'<td class="rc{n}"><b>{n}</b> {labels[n]}</td>'

    def option(names):
        return " ".join("<code>--b " + name + "</code>" for name in names)

    def table():
        return "".join(
            f'<tr data-index="{i}"><th scope="row">{option(names)}</th>{answer(codes["earlier"][i])}{answer(codes["checked"][i])}</tr>'
            for i, names in enumerate(OPTIONS)
        )

    root = f"index.html?lang={lang}"
    refs = "https://github.com/fjvbn2003/duet-lab/blob/main"
    suffix = say(".ko", "")
    return f'''<article id="{lang}" lang="{lang}" class="lab" aria-labelledby="q-{lang}">
<header class="bar">
<a href="{root}" class="home"><svg aria-hidden="true" width="30" height="24" viewBox="0 0 30 24"><path fill="currentColor" fill-rule="evenodd" d="M1 1h8a11 11 0 0 1 0 22H1zm5 5v12h3a6 6 0 0 0 0-12z"/><path fill="#174cca" d="M17 1h2a11 11 0 0 1 0 22h-2a14 14 0 0 0 0-22Z"/></svg>Duet Lab</a>
<span class="print-brand">Duet Lab &nbsp; / &nbsp; {say("복원 기록 대조", "Recovery checks")}</span>
<div class="nav"><a class="language" href="#{opp}" lang="{opp}">{say("English", "한국어")}</a><button type="button" class="print widget">{say("인쇄", "Print")}</button></div>
</header>
<h1 id="q-{lang}">{title}</h1>
<p class="intro">{say("앱과 A에는 42번과 43번이 있습니다. 마감 때 두 주문을 모두 갖고 있던 B를 이전 백업으로 복원하자 42번만 남았습니다.", "The app and A have orders 42 and 43. B had both at close. After a restore from an older backup, B has only 42.")}</p>
<section class="work" aria-label="{say("두 장부 대조", "Compare B’s two exports")}">
<div class="trial widget">
<fieldset class="switch"><legend>{say("검사한 Lab 버전", "Lab version")}</legend>
<div class="versions">
<label><input type="radio" name="version-{lang}" value="earlier" checked><span>{say("RC1·RC2", "RC1 and RC2")}</span></label>
<label><input type="radio" name="version-{lang}" value="checked"><span>{REVISION[:7]}</span></label>
</div></fieldset>
<div class="invocation"><h2>{say("reconcile에 넣은 B 파일", "B files passed to reconcile")}</h2>
<div class="args"></div></div>
<div class="actions">
<button type="button" data-act="swap"><svg aria-hidden="true" viewBox="0 0 20 20" width="19" height="19"><path fill="none" stroke="currentColor" stroke-width="1.8" d="M2 6h15l-4-4m5 12H3l4 4"/></svg>{say("순서 바꾸기", "Swap order")}</button>
<button type="button" data-act="split">{say("한 파일씩 대조", "Check one at a time")}</button>
</div></div>
<section class="tray" aria-label="{say("두 시점의 주문 내역", "Order records at two points in time")}">
<div class="track">
{slip("b.after")}{slip("b.at-close")}
</div>
</section>
<div class="reading widget" role="status" aria-live="polite" aria-atomic="true"></div>
</section>
<section class="reason">
<h2>{say("교대 전에 남길 기록", "Before the next shift")}</h2>
<p>{say("두 장부에 적힌 마감 구간은 같습니다. 파일을 하나씩 대조하고 파일명, 수집 시각, 종료 코드를 각각 남기세요. <code>--details</code>에는 서로 다른 새 경로를 씁니다.", "Both exports use the same window label. Check each separately. Record its filename, capture time and exit code. Give each run a new <code>--details</code> path.")}</p>
<p>{say("별도 검사인 <code>audit-window</code>가 인수 오류로 멈추면 이전 성공 지표가 남을 수 있습니다. 표본 시각을 확인하세요. A의 격리를 확인하고 운영자가 승인할 때까지 B의 쓰기를 막아 두세요.", "If a separate <code>audit-window</code> run stopped at an argument error, check the timestamp of any success metric. Keep B read-only until you confirm A is fenced and an operator approves recovery.")}</p>
</section>
<section class="log">
<h2>{say("파일을 바꾸지 않고 얻은 네 가지 결과", "Four runs with unchanged files")}</h2>
<table><caption>{say("명령에서 B를 지정한 부분과 종료 코드", "B options in command order and resulting exit codes")}</caption><thead><tr><th scope="col">{say("입력한 순서", "Arguments")}</th><th scope="col">{say("RC1·RC2", "RC1 and RC2")}</th><th scope="col">{REVISION[:7]}</th></tr></thead>
<tbody>{table()}</tbody></table>
<p>{say("RC1·RC2를 포함한 ZIP 55개에서 마지막 <code>--b</code>만 반영됐습니다. 0dbd058의 설치용 ZIP과 소스 ZIP은 두 번째 <code>--b</code>에서 멈췄습니다.", "In 55 ZIPs, including RC1 and RC2, only the last <code>--b</code> took effect. Both the kit and the source ZIP at 0dbd058 stopped at the second <code>--b</code>.")}</p>
<p class="basis">{say("SQLite에서 가상 주문 42번을 받고 한 번, 43번을 받은 뒤 한 번 더 백업했습니다. 두 백업을 각각 복원했습니다. 둘 다 무결성 검사는 통과했습니다.", "We backed up SQLite after order 42 and again after order 43. Both restores passed integrity checks. The orders are synthetic.")}</p>
</section>
<aside class="repeat">
<h2>{say("같은 결과를 내 컴퓨터에서 확인하기", "Repeat the exercise locally")}</h2>
<p>{say("이 화면은 저장해 둔 실행 결과를 보여 줍니다. 현재 Lab 소스의 루트에서 Python 3.9 이상으로 아래 명령을 실행하면 임시 백업 두 개를 직접 만들고 네 줄을 다시 확인할 수 있습니다.", "This page replays recorded results. From the root of the current Lab source tree, run this with Python 3.9 or later to create two temporary backups and check all four rows.")}</p>
<code>python3 -B examples/order_43.py</code>
</aside>
<section class="paper-record">
<h2>{say("교대 기록용 빈칸", "Shift record")}</h2>
<p>{say("시각에 시간대를 적으세요. 파일은 내부 식별자로 남기고, 키나 주문 원문은 적지 마세요.", "Include the time zone. Use internal file references. Leave out keys and customer data.")}</p>
<table><thead><tr><th scope="col">{say("시점", "Copy")}</th><th scope="col">{say("파일 식별자", "File reference")}</th><th scope="col">{say("수집 시각", "Captured at")}</th><th scope="col">{say("종료 코드", "Exit code")}</th></tr></thead>
<tbody><tr><th scope="row">{say("마감본", "At close")}</th><td></td><td></td><td></td></tr>
<tr><th scope="row">{say("복원본", "Restored")}</th><td></td><td></td><td></td></tr></tbody></table>
<p class="hand">{say("다음 확인 사항", "Next check")}</p>
</section>
<footer><a href="guide.html?lang={lang}#Verify-data{say("-KO", "")}">{say("데이터 확인 안내", "Guide to checking data")}</a>
<a href="{refs}/docs/reconciliation{suffix}.md" rel="noreferrer">{say("대조 명령 전체", "Full commands")}</a>
<a href="{refs}/monitoring/window{suffix}.md" rel="noreferrer">{say("표본 시각 읽기", "Sample timestamps")}</a>
<a class="extra" href="{refs}/examples/order_43.py" rel="noreferrer">{say("SQLite 실습 코드", "SQLite exercise")}</a>
<a class="extra" href="{refs}/examples/order-43.json" rel="noreferrer">{say("시험 기록", "Test records")}</a></footer>
</article>'''


def render():
    data = parse_json((ROOT / "examples/order-43.json").read_bytes())
    codes = readings(data)
    style = (HERE / "order_43.css").read_text(encoding="utf-8")
    script = (HERE / "order_43.js").read_text(encoding="utf-8")
    require(script.count("/*OBSERVED*/{}") == 1, "Check the recorded results in the script.")
    script = script.replace("/*OBSERVED*/{}", json.dumps(codes, separators=(",", ":")))
    pages = [article(lang, data["order_ids"], codes) for lang in ("ko", "en")]
    html = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
@@HEAD@@
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light">
<title>43번 주문이 돌아왔을까요? · Is order 43 back? · Duet Lab</title>
<meta name="description" content="Compare a restored SQLite backup with the orders at close. Swap two exports of B and follow order 43 in both Lab versions.">
<link rel="canonical" href="{SITE}order-43.html">
<meta property="og:title" content="43번 주문이 돌아왔을까요? · Is order 43 back?">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE}order-43.html">
<meta property="og:description" content="전표 두 장의 순서를 바꿔 보세요. Swap two exports of B to see which one the command read.">
<meta property="og:image" content="{SITE}order-43.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The closing copy has orders 42 and 43. The restored copy has only 42.">
<meta name="twitter:card" content="summary_large_image">
<style>{style}</style>
</head>
<body>
<main>
{pages[0]}
{pages[1]}
</main>
<script>{script}</script>
</body>
</html>
"""
    return prepare(html)
