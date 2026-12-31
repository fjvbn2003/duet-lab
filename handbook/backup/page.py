"""Reading copy, including a complete script-free edition and its answer sheet."""

import base64
from html import escape

from ..cases import LOGO
from ..sources import SITE, WIKI, require
from .paper import cover, spread
from .versions import versions

# Keep the links in a saved copy on the same evidence, even when main moves on.
PROOF = "https://github.com/fjvbn2003/duet-lab/blob/dad40f0ac6153cb919324c07df441cecd4b994a2/"
PICKS = ("one", "both", "refused")


def transcript(captions):
    """Read the short text-only cues of this recording for the printed or silent reader."""
    raw = base64.b64decode(captions.split(",", 1)[1], validate=True)
    header, *cues = raw.decode("utf-8").strip().split("\n\n")
    require(header == "WEBVTT" and len(cues) == 5, "Review the SQLite film transcript.")
    output = []
    for cue, start in zip(cues, ["00", "06", "12", "19", "27"]):
        span, text = cue.split("\n", 1)
        require(span.startswith(f"00:00:{start}.000 --> "), "Check the timing of the SQLite film.")
        output.append(f"<li><time datetime=\"PT{int(start)}S\">00:{start}</time> {escape(text)}</li>")
    return "<ol>" + "".join(output) + "</ol>"


def language(lang, rows, film, clients):
    ko = lang == "ko"
    other = "en" if ko else "ko"

    def t(korean, english):
        return korean if ko else english

    options = {
        "one": t("42번만 복원", "Only 42"),
        "both": t("42번과 43번 복원", "Both 42 and 43"),
        "refused": t("복원 거부", "Restore refused"),
    }
    chapters = [
        (
            t("늦게 들어온 주문", "A late order"),
            t("서버 두 대", "Two servers"),
            t("42번을 백업한 직후 43번이 들어왔습니다. 백업 파일은 그 뒤에 다른 서버로 보냈습니다.",
              "Order 43 came in just after we backed up order 42. Then we sent the backup to the other server."),
            t("백업을 마쳤을 때는 42번만 있었습니다. 파일을 나중에 보내도 43번이 추가되지는 않습니다.",
              "The snapshot closed before 43 came in. Sending the file later didn’t add that order."),
            t("앱이 성공으로 기록한 주문과 대조하세요. 이 시험에서는 새로 백업한 뒤 두 건을 모두 복원했습니다.",
              "Compare the rows with the orders the app acknowledged. A fresh backup restored both orders in this trial."),
            t("무결성 검사", "Integrity check") + " · ok",
        ),
        (
            t("DB만 받은 경우", "Database only"),
            t("전송 중단 시험", "Interrupted transfer"),
            t("이번에는 두 주문을 모두 담았습니다. DB 파일을 저장하자마자 전송을 멈췄습니다. 검증 기록은 아직 없습니다.",
              "This copy includes both orders. We stopped the transfer just after the database landed, before the receipt was saved."),
            t("두 주문을 읽을 수 있고 무결성 검사도 통과했습니다. 하지만 DB와 함께 받아야 할 .duet.json이 없어 sqliteduet이 복원을 거부했습니다.",
              "Both rows were readable and the integrity check passed. Without the matching .duet.json receipt, sqliteduet refused to create a new file."),
            t("검증 기록을 직접 만들거나 다른 사본에서 가져오지 마세요. 원본을 확인한 뒤 새 요청 번호로 다른 경로에 다시 받으세요.",
              "Don’t write a receipt or borrow one from another copy. Check the source and request a fresh copy at a new path."),
            "check · receipt_invalid",
        ),
        (
            t("기록까지 받은 경우", "With the receipt"),
            t("별도의 전송 중단 시험", "A separate transfer"),
            t("별도 시험에서 다시 보냈습니다. 이번에는 DB와 검증 기록을 모두 저장한 다음 전송을 멈췄습니다.",
              "We started over and stopped the new transfer after both files had been saved."),
            t("키와 요청 번호로 검증한 뒤 DB의 해시도 대조했습니다. 복원한 파일을 열자 두 주문이 모두 있었습니다.",
              "We verified the receipt with the key and request ID, then checked the database hash. Both rows were present when we opened the new file."),
            t("확인한 범위는 이 두 건입니다. 이후 들어온 요청이 있는지는 앱 기록을 따로 살펴야 합니다.",
              "That accounts for these two orders. Use the app’s own records to look for later writes."),
            "check · healthy",
        ),
    ]

    def section(i):
        return f"copy-{i + 1}-{lang}"

    def link(i):
        return (
            f'<a href="#{section(i)}" data-open="{i}"><span>0{i + 1}</span>'
            f'{chapters[i][0]}</a>'
        )

    def case(i, row):
        title, scope, scene, cause, response, observed = chapters[i]
        key = section(i)
        label = t("검증 기록 있음", "Receipt present") if row.receipt else t("검증 기록 없음", "No receipt")
        orders = ", ".join(map(str, row.orders))
        reply = t("복원하면 어떤 결과가 나올까요?", "What happens when you restore this copy?")
        answer = options[row.answer]
        choices = "".join(
            f'<button type="button" data-pick="{option}" aria-pressed="false">{options[option]}</button>'
            for option in PICKS
        )
        if i < 2:
            another = f'<a class="advance" href="#{section(i+1)}">{t("다음 사본", "Next copy")} →</a>'
        else:
            another = f'<a class="advance" href="#film-{lang}">{t("영상에서 비교하기", "Compare in the film")} ↓</a>'
        return f'''<section class="trial" id="{key}" data-answer="{row.answer}" aria-labelledby="title-{key}">
<figure>
<div class="caption"><b>{t("받은 사본", "Received copy")}</b><span>{scope}</span></div>
{spread(row, i, ko)}
<figcaption><code>orders &nbsp; {orders}</code><span>{label}</span></figcaption>
</figure>
<div class="work">
<h2 id="title-{key}" tabindex="-1"><span>0{i+1}</span>{title}</h2>
<p class="scene">{scene}</p>
<div class="predict" role="group" aria-labelledby="ask-{key}">
<strong id="ask-{key}">{reply}</strong>
<div class="options">{choices}</div>
</div>
<p class="lines">{t("복원 결과와 그 이유를 적으세요.", "Predict the result and explain why.")}<span class="blank"></span><span class="blank"></span></p>
<div class="notice" role="status" aria-atomic="true"></div>
<details class="finding">
<summary><span>{t("복원 결과 보기", "See the result")}</span>
<span>{t("결과 접기", "Hide the result")}</span></summary>
<div class="reveal"><div class="outcome"><b>{answer}</b> <samp>{escape(observed)}</samp></div>
<p>{cause}</p><p>{response}</p>{another}</div>
</details>
</div>
</section>'''

    film_label = t("오른쪽에 파일 하나가 더 생깁니다", "One more file on the right")
    view = t("15초와 22초에 멈춰 보세요. 서로 다른 시험에서 받은 두 사본입니다. 주문 번호는 같은데 하나만 복원됩니다.",
             "Pause at 15 and 22 seconds. These are two separate trials. The order numbers match, yet only one copy restores.")
    captions = film(lang, "vtt")
    cues = [
        (15, t("DB만", "Database only"),
         t("두 주문이 보이지만 검증 기록이 없어 복원은 거부됐습니다.",
           "Both orders are visible. With no receipt, the restore stopped.")),
        (22, t("두 파일", "Both files"),
         t("이번에는 검증을 통과해 새 파일에서 두 주문을 읽었습니다.",
           "This copy passed verification. Both orders came back in the new file.")),
    ]
    shots = "".join(
        f'<button type="button" data-time="{sec}" data-note="{escape(note)}"><span>00:{sec}</span> {label}</button>'
        for sec, label, note in cues
    )
    suffix = "-KO" if ko else ""
    back = t("처음부터", "Start over")
    title = t("43번도 돌아올까요?", "Will order 43 come back?")
    line = t("원본에는 42번과 43번이 있습니다. 아래 세 사본을 각각 새 파일로 복원하면 어떤 주문이 남을까요?",
             "The original contains orders 42 and 43. Which orders will you find when you restore each of these three copies?")
    online = t("온라인 자료", "Online sources")
    sources = [
        (PROOF + "examples/upgrade-rc2.json", t("두 서버 시험 기록", "Two-server trial")),
        (PROOF + "examples/sqlite-stop.json", t("영상 속 시험", "Film evidence")),
        ("https://github.com/fjvbn2003/duet-lab/blob/main/examples/sqlite-stop.json", t("세 버전 비교", "Version comparison")),
        ("https://github.com/fjvbn2003/duet-lab/blob/main/examples/sqlite_stop.py", t("재현 코드", "Reproduction script")),
        (WIKI + "/SQLite-transfer" + suffix, t("실습 명령", "Run the exercise")),
    ]
    refs = "".join(f'<a href="{url}" rel="noreferrer">{name} ↗</a>' for url, name in sources)
    notes = f'''<div class="boundary">
<h2>{t("쓰기 재개는 별도 결정입니다", "Before reopening writes")}</h2>
<p>{t("사본을 복원해도 쓰기 서버는 바뀌지 않습니다. 기존 쓰기 경로를 차단했는지 확인하고, 앱이 성공으로 기록한 주문과 복원본을 대조한 뒤 운영자가 복구를 결정합니다.",
"Restoring a copy leaves the writer unchanged. Confirm that the old write path is blocked. Compare the restored orders with the app’s acknowledgements before the operator decides whether to reopen writes.")}</p>
</div>
<footer><div><h2>{online}</h2><p>{refs}</p></div>
<button type="button" class="reset">{back} ↑</button></footer>
<p class="scope">{t("실습용 주문으로 시험했습니다. 01에서는 가상 머신 두 대 사이에 파일을 보냈고, 02와 03에서는 한 컴퓨터에서 자식 프로세스를 멈췄습니다. 정전과 디스크 고장은 시험하지 않았습니다.",
"Synthetic orders. Copy 01 travelled between two VMs. For 02 and 03 we stopped a child process on one computer. We didn’t simulate power loss or disk failure.")}</p>'''

    def explanation(i, row):
        title, _, _, cause, response, observed = chapters[i]
        return (
            f'<section class="explanation"><h3>0{i+1} &nbsp; {title} · {options[row.answer]}</h3>'
            f'<samp>{escape(observed)}</samp><p>{cause}</p><p>{response}</p></section>'
        )

    return f'''<article lang="{lang}" id="{lang}">
<header><a class="brand" href="{SITE}?lang={lang}" rel="noreferrer">{LOGO}Duet Lab</a>
<span class="section-name">SQLite</span>
<nav aria-label="{t("읽기 설정", "Reading options")}">
<a class="switch" href="#{other}" lang="{other}">{t("English", "한국어")}</a>
<button class="print" type="button">{t("인쇄", "Print")}</button>
<a class="save" download="Duet-43.html" href="backup.html?lang={lang}">{t("파일로 저장", "Save a copy")}</a>
</nav></header>
<div class="intro">
<div><h1>{title}</h1><p>{line}</p></div>
<a class="watch" href="#film-{lang}"><svg width="12" height="14" viewBox="0 0 12 14" aria-hidden="true">
<path d="M1 1L11 7 1 13Z" fill="currentColor"/></svg>{t("36초 영상", "36 s film")}</a>
</div>
<nav class="cases" aria-label="{t("사본 고르기", "Choose a copy")}">{''.join(link(i) for i in range(3))}</nav>
{''.join(case(i, row) for i,row in enumerate(rows))}
<section id="film-{lang}" class="film" aria-labelledby="film-heading-{lang}">
<div class="player">
<video controls playsinline muted preload="none" poster="{cover(rows[1], ko)}" aria-labelledby="film-heading-{lang}" src="{film(lang, "mp4")}">
<track kind="captions" srclang="{lang}" label="{t('한국어', 'English')}" src="{captions}">
</video></div>
<div class="montage"><p class="time">RC2 &nbsp; / &nbsp; {t("무음 영상", "Silent film")} &nbsp; 00:36</p>
<h2 id="film-heading-{lang}" tabindex="-1">{film_label}</h2>
<p>{view}</p>
<div class="seeks">{shots}</div><span class="feedback" role="status" aria-atomic="true"></span>
<a class="version-link" href="#version-{lang}">{t("내 sqliteduet 파일 확인하기", "Check my sqliteduet file")} ↓</a>
<details class="script"><summary>{t("영상 자막 읽기", "Read the captions")}</summary>{transcript(captions)}</details>
</div>
</section>
{versions(clients, lang)}
<section class="print-key">
<h2>{t("주문 43번 · 복원 기록", "Order 43 · Restore results")}</h2>
{''.join(explanation(i, row) for i, row in enumerate(rows))}
<p class="on-paper"><b>{t("작업 폴더가 다를 때", "The working directory in the film")}</b>
{t("영상에 쓴 RC2에는 image 파일이 남았습니다. 775bdcea에서는 SIGTERM이나 SIGHUP을 보내자 작업 폴더가 지워졌습니다. 두 버전 모두 검증 기록 없이는 복원을 거부했습니다.",
"The RC2 film shows a leftover image. Build 775bdcea removed the working directory after SIGTERM or SIGHUP. Both refused to restore a file without a receipt.")}</p>
</section>
{notes}
<p class="address"><b>{t("그림과 영상", "Drawings and film")}</b>
<a href="{SITE}backup.html?lang={lang}">{SITE[8:]}backup.html?lang={lang}</a></p>
</article>'''
