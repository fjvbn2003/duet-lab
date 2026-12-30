"""Build bilingual, offline recovery walkthroughs and standalone diagrams from the same scenes."""

import hashlib
import json
import re
from html import escape as e

from duet_lab import catalog, comparison

from . import cases, sources
from .sources import OWNER, ROOT, SITE, require

HERE = ROOT / "handbook"
LANGS = ("ko", "en")
FLOWS = {"send", "return", "local", "receive", "match", "cut", "hold", "digest"}
ICONS = {
    "file": "M5 2h9l5 5v15H5z M14 2v6h5 M9 12h6 M9 16h4",
    "log": "M4 4h16v16H4z M8 9h8 M8 13h8 M8 17h3",
    "table": "M2 4h20v16H2z M2 10h20 M2 15h20 M9 10v10",
    "stream": "M2 6h12l-3-3 M2 12h19l-3-3 M2 18h14l-3-3",
    "key": "M15 13a6 6 0 1 0-4-4L2 18v4h4v-3h3v-3h3z M17 6h.1",
    "folder": "M2 6V4h7l3 3h10v13H2z M2 10h20",
    "box": "M2 7l10-5 10 5v11l-10 5-10-5z M2 7l10 5 10-5 M12 12v11 M7 4.5l10 5",
    "layers": "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
    "branch": "M8 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M5 8v8M8 19a3 3 0 1 1-6 0 3 3 0 1 1 6 0M22 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0M19 8c0 7-14 1-14 8",
}


def example(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_bytes())


def evidence():
    """Cross-check the narrative against source observations, including a held final state."""
    cards = json.loads((HERE / "observations.json").read_bytes())
    pg = next(r for r in example("results")["runs"] if r["engine"] == "postgres")["steps"]
    mariadb = example("confirmations")["mariadb"]["steps"]
    require(
        mariadb[1]["wait"] == -1 and mariadb[1]["yes"] == 2 and mariadb[2]["wait"] == 0,
        "Review the paused SQL thread.",
    )
    click = next(r for r in example("attempts")["pairs"] if r["engine"] == "clickhouse")
    require(
        click["response"] == "UNKNOWN_STATUS_OF_INSERT (319)" and click["first_response"] == "Quorum 2",
        "Review the uncertain insert.",
    )
    valkey = example("valkey-recovery")
    require(
        valkey["readonly_b"]
        and valkey["changed_roles"] == 0
        and valkey["connected"]["WAITAOF"] == [1, 1]
        and valkey["partition"]["WAITAOF"] == [1, 0],
        "Review the two sets of Valkey confirmations.",
    )
    nats = example("mirrors")
    require(
        nats["mirror_lag"] == {"existing": 0, "new": 0}
        and nats["deletions"] == [2, 4]
        and nats["refused"] == ["source_invalid"],
        "Review the two JetStream mirrors and the independent replay.",
    )
    controls = example("controls")
    git = controls["gitduet"]
    require(
        git["duet_kept_branch"] and git["duet_blocked_tag"] and not git["mirror_kept_branch"],
        "Review the Git retention exercise.",
    )
    sqlite = controls["sqliteduet"]
    require(
        sqlite["old_rows"] == 1
        and sqlite["new_rows"] == 2
        and sqlite["new_integrity"] == sqlite["old_integrity"] == "ok"
        and not sqlite["fresh_request_accepted_old"]
        and sqlite["fresh_request_accepted_new"],
        "Review the two snapshot examples.",
    )
    _, accepted, missing = cards["etcdduet"]["en"]
    _, copied, source = cards["weedduet"]["en"]

    def pair(item, convert=str):
        return tuple(convert(item[k]) for k in ("a", "b"))

    first = str(valkey["connected"]["SET_OK"])
    isolated = pair(valkey["isolated"]["set_only"], lambda side: str(side["records"]))
    sql = [pair(step, lambda values: values[-1]) for step in mariadb[:3]]
    ch = [
        pair(sample, lambda values: ", ".join(v.removeprefix("v") for v in values))
        for sample in [click["baseline"], click["samples"][0], click["samples"][2]]
    ]
    before, during, after = map(pair, pg)
    stopped = (accepted[1], str(int(accepted[1]) - int(missing[1])))
    partial = (copied[1], source[1])
    start, current, old, replay = [
        " ".join(map(str, nats[key])) for key in ("approved", "source", "existing", "reviewed")
    ]
    # A scene may be a schematic transition, not an additional observation. Reuse the
    # last known state, e.g. the old row between losing the link and submitting v2.
    # The transfer cases track one named object or ref. D1, D2 and B0 abbreviate digests.
    return {
        "pgduet": ("send cut hold send", (before, before, during, after)),
        "mariaduet": ("send local receive match", (sql[0], sql[0], sql[1], sql[2])),
        "clickduet": ("send cut hold send", (ch[0], ch[0], ch[1], ch[2])),
        "valkeyduet": (
            "send cut hold send",
            (
                (first, first),
                isolated,
                isolated,
                pair(valkey["healed"]["set_only"], lambda side: str(side["records"])),
            ),
        ),
        "etcdduet": ("match cut hold hold", (("1", "0"), (accepted[1], "?"), stopped, stopped)),
        "weedduet": (
            "return cut hold return",
            ((copied[1], copied[1]), partial, partial, (source[1], source[1])),
        ),
        "sqliteduet": (
            "send local hold send",
            (("42", "42"), ("42, 43", "42"), ("42, 43", "42"), ("42, 43", "42, 43")),
        ),
        "natsduet": (
            "send cut send hold",
            ((start, start), (current, start), (current, old), (current, replay)),
        ),
        "gitduet": ("send local hold hold", (("retired", "retired"),) + (("—", "retired"),) * 3),
        "s3duet": ("local hold hold send", (("1", "0"),) * 3 + (("1", "1"),)),
        "couchduet": ("send local hold hold", (("1", "1"),) + (("0", "1"),) * 3),
        "ociduet": ("local local hold digest", (("D1", "B0"),) + (("D2", "B0"),) * 3),
    }


def plain(value, limit=240):
    return (
        isinstance(value, str)
        and 0 < len(value) <= limit
        and value == value.strip()
        and not re.search(r"[<>\x00-\x1f\u202a-\u202e\u2066-\u2069]", value)
    )


def validate(rows):
    observed = evidence()
    require(
        isinstance(rows, dict) and set(rows) == set(catalog.FIELDS) == set(observed),
        "Provide all twelve walkthroughs.",
    )
    for tool, row in rows.items():
        error = f"Check the illustrated case for {tool}."
        require(
            isinstance(row, dict)
            and set(row) == {"en", "ko", "correct", "focus", "icon", "frames"}
            and isinstance(row["icon"], str)
            and row["icon"] in ICONS
            and type(row["correct"]) is int
            and row["correct"] in (0, 1)
            and type(row["focus"]) is int
            and row["focus"] == 2
            and isinstance(row["frames"], list)
            and len(row["frames"]) == 4,
            error,
        )
        for lang in LANGS:
            words = row[lang]
            require(
                isinstance(words, list)
                and len(words) == 6
                and all(map(plain, words))
                and words[3] != words[4]
                and words[2].endswith("?"),
                error,
            )
        for f in row["frames"]:
            require(
                isinstance(f, dict)
                and set(f) == {"flow", "a", "b", "en", "ko"}
                and isinstance(f["flow"], str)
                and f["flow"] in FLOWS
                and plain(f["a"], 12)
                and plain(f["b"], 12),
                error,
            )
            for lang in LANGS:
                text = f[lang]
                require(
                    isinstance(text, list)
                    and len(text) == 3
                    and all(map(plain, text))
                    and len(text[2]) <= 16,
                    error,
                )
        directions, pairs = observed[tool]
        require([f["flow"] for f in row["frames"]] == directions.split(), error)
        require(tuple((f["a"], f["b"]) for f in row["frames"]) == pairs, error)
    return rows


def records():
    return validate(json.loads((HERE / "flows.json").read_bytes()))


def arrow(kind):
    if kind == "cut":
        return '<path d="m-10-10 20 20m0-20-20 20"/>'
    if kind == "hold":
        return '<path d="M-6-10v20m12-20v20"/>'
    if kind == "local":
        return '<circle r="12"/><path d="M0-6V1L6 4"/>'
    if kind == "match":
        return '<path d="m-11 0 7 8 15-17"/>'
    if kind == "receive":
        return '<path d="M-12-9H6L1-14M12 9H-6l5 5M6-9l-5 5M-6 9l5-5"/>'
    return (
        '<path d="M-12 0h24M3-9l9 9-9 9"'
        + (' transform="scale(-1 1)"' if kind == "return" else "")
        + "/>"
    )


def width(text):
    return sum(1.68 if ord(c) >= 0x3000 else 1 for c in text)


def roles(tool, row, lang, step):
    # Voting rights are the subject of the first frame only. Later counts are client writes.
    if tool == "etcdduet" and step == 1:
        return ("투표권", "투표권") if lang == "ko" else ("Votes", "Votes")
    return row[lang][:2]


def question_lines(question):
    """Keep short questions on one line and split longer ones at a word boundary."""
    if width(question) <= 46:
        return (question,)
    splits = [(question[:i], question[i + 1 :]) for i, char in enumerate(question) if char == " "]
    require(splits, "Reword this long question for the diagram.")
    return min(splits, key=lambda pair: max(map(width, pair)))


def diagram(tool, row, caption, lang, *, standalone, prefix=""):
    """Draw two physical endpoints. Text, arrow shapes and line patterns carry the state."""
    ko = lang == "ko"
    frame = row["frames"][row["focus"]]
    heading, detail, route = frame[lang]
    headings = roles(tool, row, lang, row["focus"] + 1)
    label = f"A · {headings[0]} {frame['a']}. B · {headings[1]} {frame['b']}. {detail}"
    description = (
        f'role="img" aria-labelledby="{prefix}title {prefix}description" lang="{lang}"'
        if standalone
        else 'aria-hidden="true" focusable="false"'
    )
    title = (
        f'<title id="{prefix}title">{e(caption)}</title><desc id="{prefix}description">{e(label)}</desc>'
        if standalone
        else ""
    )
    symbol, kind = ICONS[row["icon"]], frame["flow"]
    left = "#174bbf"
    right = "#00695b"

    def node(side, x, accent, highlight):
        name = "A" if side == 0 else "B"
        value = frame[name.lower()]
        role = headings[side]
        size = min(52, int(325 / max(1, len(value))))
        slots = "".join(f'<path d="M{i} 178h13"/>' for i in range(33, 160, 23))
        return f'''<g transform="translate({x} 18)">
<path d="M1 34 19 8Q23 1 36 1H206Q217 1 222 9L239 34" fill="{highlight}" stroke="#112c49" stroke-width="3"/>
<rect y="25" width="240" height="200" rx="20" fill="#112c49"/>
<rect x="2" y="23" width="236" height="192" rx="18" fill="#fff" stroke="#112c49" stroke-width="3"/>
<circle cx="32" cy="55" r="19" fill="{accent}"/>
<text x="32" y="63" fill="#fff" font-size="23" font-weight="750">{name}</text>
<text class="role-{name.lower()}" x="139" y="62" font-size="{min(21, int(273 / width(role)))}" font-weight="650">{e(role)}</text>
<rect x="15" y="87" width="210" height="69" rx="7" fill="#112c49"/>
<text class="node-{name.lower()}" x="120" y="123" dominant-baseline="central" font-size="{size}" fill="{highlight}" font-weight="700" font-family="ui-monospace, Menlo, Consolas, monospace">{e(value)}</text>
<g stroke="#aabbce" stroke-width="6" stroke-linecap="round">{slots}</g>
<g transform="translate(184 167)" fill="none" stroke="{accent}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="{symbol}"/></g>
</g>'''

    caution = kind in ("hold", "cut")
    color = "#92400d" if caution else "#174bbf"
    dash = 'stroke-dasharray="9 10"' if caution else ""
    # On the GitHub copy add the exact observation and a question below the diagram.
    extra = ""
    if standalone:
        question = row[lang][2]
        lines = question_lines(question)
        font = min(26, int(1080 / max(map(width, lines))))
        require(font >= 19, "Shorten the diagram question.")
        y = 301 if len(lines) == 1 else 276
        extra = "".join(
            f'<text x="370" y="{y + i * 31}" font-size="{font}" font-weight="700">{e(line)}</text>'
            for i, line in enumerate(lines)
        )
        extra += f'<text x="370" y="346" font-size="21" fill="#365272">{e(heading)} · {e(tool)}</text>'
    high = 370 if standalone else 264
    marks = "".join(
        f'<g class="sign-{k}" opacity="{int(k == kind)}">{arrow(k)}</g>'
        for k in sorted(FLOWS)
        if not standalone or k == kind
    )
    lang_code = "ko" if ko else "en"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" class="rack" viewBox="0 0 740 {high}" {description}>
{title}<g font-family="Avenir Next, Segoe UI, Apple SD Gothic Neo, Malgun Gothic, sans-serif" text-anchor="middle" fill="#112c49" lang="{lang_code}">
<rect width="740" height="{high}" rx="18" fill="#edf4fc"/>
<g fill="none" stroke-linecap="round">
<path class="cable" d="M239 139H501" stroke="{color}" stroke-width="5" {dash}/>
<path d="M245 120v38m250-38v38" stroke="#112c49" stroke-width="12"/>
</g>
<g class="hub" transform="translate(370 139)" fill="none" stroke="{color}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">
<circle r="27" fill="#fff" stroke-width="3"/>{marks}
</g>
<g class="parcel" opacity="0"><rect x="266" y="126" width="34" height="26" rx="6" fill="#154fc5" stroke="#edf4fc" stroke-width="4"/><path d="M277 139h12" stroke="#fff" stroke-width="3" stroke-linecap="round"/></g>
<text class="route" x="370" y="91" font-weight="700" font-size="{min(23, int(285 / width(route)))}" fill="{color}">{e(route)}</text>
{node(0, 14, left, "#b8ddff")}
{node(1, 486, right, "#90f2d2")}
{extra}</g></svg>'''


def control(icon):
    paths = {
        "play": "M6 4l13 8-13 8z",
        "pause": "M8 5v14m8-14v14",
        "again": "M3 11a9 9 0 1 1 2 7M3 4v7h7",
        "next": "M5 12h14m-7-7 7 7-7 7",
        "prev": "M19 12H5m7-7-7 7 7 7",
        "print": "M6 8V3h12v5M6 17H2V8h20v9h-4M6 14h12v7H6zM17 11h1",
    }
    return (
        f'<svg class="symbol sym-{icon}" width="21" height="21" viewBox="0 0 24 24" '
        'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
        f'stroke-linejoin="round" fill="none" aria-hidden="true"><path d="{paths[icon]}"/></svg>'
    )


def article(tool, engine, row, chapter, lang, page_number):
    def t(ko, en):
        return ko if lang == "ko" else en

    suffix = t("-KO", "")
    title, body = chapter
    _, _, stop, _, links, _ = body.strip().split("\n\n")
    prefix = t("**중단할 때**", "**When to stop**")
    require(
        stop.startswith(prefix) and not re.search(r"[*\x60\[\]]", stop[len(prefix) :]),
        f"Provide a plain-text stop condition for {tool}.",
    )
    stop = stop[len(prefix) :].strip()
    match = re.search(r"\]\((https://[^)]+)\)", links)
    require(match, f"Provide the original record for {tool}.")
    proof = match[1]
    require(
        re.fullmatch(re.escape(OWNER) + r"/(?:" + tool + r"|duet-lab)/blob/[a-f0-9]{40}/.+", proof),
        f"Pin the experiment for {tool}.",
    )
    if tool == "sqliteduet":
        proof = f"guide.html?lang={lang}#First-restore{suffix}"
    if tool == "pgduet":
        proof = OWNER + "/duet-lab/blob/45badc1db227a757ae23b9813bfb127422ad621e/examples/results.json"
    a_label, b_label, prompt, one, two, reason = row[lang]
    stem = f"{lang}-{tool}"
    target = f"?tool={tool}&amp;lang={lang}"
    other = t("en", "ko")
    print_source = proof if proof.startswith("https:") else SITE + proof
    stages, transcript = [], []
    for index, frame in enumerate(row["frames"], 1):
        heading, text, route = frame[lang]
        left, right = roles(tool, row, lang, index)
        stages.append(
            f'<button type="button" data-scene="{index}" aria-label="{index}. {e(heading)}">'
            f"<span>{index}</span>{e(heading)}</button>"
        )
        transcript.append(f'''<li class="frame" data-flow="{frame["flow"]}">
<h3>{e(heading)}</h3>
<p class="facts"><span class="reading">A · <span class="left">{e(left)}</span> <b>{e(frame["a"])}</b></span>
<span class="via">{e(route)}</span> <span class="reading">B · <span class="right">{e(right)}</span> <b>{e(frame["b"])}</b></span></p>
<p class="detail">{e(text)}</p></li>''')
    rack = diagram(tool, row, title, lang, standalone=False)
    scene_source = json.dumps([engine, lang, title, rack, transcript], ensure_ascii=False)
    story = hashlib.sha256(scene_source.encode()).hexdigest()
    clip = f"animations/{tool}{'.ko' if suffix else ''}.gif"
    parts = [e(one), e(two)]
    picks = "".join(
        f'<button type="button" data-answer="{i}" aria-pressed="false">{x}</button>'
        for i, x in enumerate(parts)
    )
    return f'''<article lang="{lang}" id="{stem}" data-story="{story}" data-tool="{tool}" data-focus="{row["focus"] + 1}">
<div class="context">
<p><strong>{e(engine)}</strong> <span aria-hidden="true">/</span> <code>{tool}</code></p>
<p class="imprint"><strong>Duet Lab</strong> {page_number:02} / 12</p>
<a href="flow.html?tool={tool}&amp;lang={other}" lang="{other}" hreflang="{other}" class="switch">{t("English", "한국어")}</a>
</div>
<h1>{e(title)}</h1>
<div class="stage">
<div class="screen">
{rack}
<div class="actions live" role="group" aria-label="{t("장면 조작", "Playback")}">
<button type="button" class="back">{control("prev")}{t("이전", "Back")}</button>
<button type="button" class="playback">
<span class="play">{control("play")}{t("재생", "Play")}</span>
<span class="pause">{control("pause")}{t("멈춤", "Pause")}</span>
<span class="reveal">{control("next")}{t("결과 보기", "Outcome")}</span>
<span class="again">{control("again")}{t("다시 보기", "Replay")}</span></button>
<button type="button" class="next">{t("다음", "Next")}{control("next")}</button>
</div></div>
<div class="narrator live">
<div role="status" aria-atomic="true">
<p class="position">{t("장면", "Step")} <span></span> / 4</p>
<h2 class="now"></h2><p class="narration"></p>
<p class="pair"><span>A · <span class="left">{e(a_label)}</span> <b></b></span><span>B · <span class="right">{e(b_label)}</span> <b></b></span></p></div>
<p class="hint">{t("세 번째 장면에서 멈춥니다. A와 B의 기록을 대조해 보세요.", "Playback pauses at step 3 so you can compare A and B.")}</p>
</div>
</div>
<div class="timeline live" role="group" aria-label="{t("장면 선택", "Choose a step")}">{"".join(stages)}</div>
<section class="question" data-correct="{row["correct"]}">
<h2>{e(prompt)}</h2>
<div class="answers live">{picks}</div>
<div class="response" role="status" aria-atomic="true">
<strong class="yes live">{t("판단 근거", "What the records show")}</strong>
<strong class="no live">{t("이 선택에서 놓친 점", "What this choice misses")}</strong>
<p>{e(reason)}</p></div>
</section>
<section class="record">
<h2>{t("실험 순서", "Experiment log")}</h2>
<ol>{"".join(transcript)}</ol>
</section>
<section class="stop">
<h2>{t("작업을 멈춰야 할 때", "When to stop")}</h2>
<p>{e(stop)}</p>
</section>
<p class="scope">{t("저장한 실험 기록으로 만든 그림입니다. 서비스에 접속하지 않습니다. 두 노드 중 하나를 자동으로 승격하지 않으며 복구는 운영자가 결정합니다.", "Based on a recorded experiment. This page makes no connection to your systems. Recovery requires an operator. Neither node is promoted automatically.")}</p>
<div class="links">
<a href="{e(proof)}">{t("실험 기록", "Source records")}</a>
<a href="{cases.route(lang, tool)}">{t("다른 방식과 비교", "Compare alternatives")}</a>
<a href="tools.html{target}">{t("직접 실습", "Try the drill")}</a>
<a href="guide.html?lang={lang}#{tool}{suffix}">{t("도구 안내서", "Tool guide")}</a>
<a href="pilot.html?lang={lang}">{t("팀 훈련표", "Team worksheet")}</a>
<a href="{clip}">{t("GIF로 보기", "Watch the GIF")}</a>
<a hidden href="flow.html" download="Duet-recovery.html">{t("오프라인 저장", "Save offline")}</a>
<button type="button" class="booklet live">{control("print")}{t("12개 사례 모두 인쇄", "Print all 12 cases")}</button>
<a class="index" href="#contents">{t("목록으로", "All walkthroughs")}</a></div>
<div class="paper"><a href="{SITE}flow.html{target}&amp;step=3">{t("3단계 그림으로 실습하기", "Try step 3 online")}</a>
<a href="{e(print_source)}">{t("실험 기록 읽기", "Read the experiment")}</a>
<span>fjvbn2003.github.io/duet-lab</span></div>
</article>'''


def render():
    rows = records()
    chapters = sources.project_chapters(sources.projects(), sources.read(ROOT / "wiki"))
    products = comparison.compile_rows(
        json.loads(comparison.SOURCE.read_bytes()), json.loads(catalog.TRIALS.read_bytes())
    )
    files, contents, articles, nav = {}, [], [], []
    for lang, other, suffix in (("en", "ko", ""), ("ko", "en", "-KO")):

        def t(ko, en, active=lang):
            return ko if active == "ko" else en

        choices, items = [], []
        for name, data in rows.items():
            engine = products[name]["engine"]
            chapter = chapters[name + suffix]
            art = diagram(name, data, chapter[0], lang, standalone=True)
            files[f"diagrams/{name}{'.ko' if suffix else ''}.svg"] = art + "\n"
            articles.append(article(name, engine, data, chapter, lang, len(items) + 1))
            choices.append(f'<option value="{name}">{e(engine)}</option>')
            items.append(f'<li><a href="#{lang}-{name}">{e(engine)}</a></li>')
        contents.append(
            f'<section lang="{lang}"><h2>{t("그림으로 보는 복구 판단", "Recovery in four steps")}</h2>'
            f"<ul>{''.join(items)}</ul></section>"
        )
        nav.append(f'''<nav class="bar" lang="{lang}" aria-label="{t("도구와 문서", "Tools and documents")}">
<a class="brand" href="index.html?lang={lang}">{cases.LOGO}Duet Lab</a>
<label>{t("도구", "Tool")} <select>{"".join(choices)}</select></label>
<a class="guide" href="guide.html?lang={lang}">{t("안내서", "Guide")}</a>
<button type="button" class="print">{control("print")}{t("인쇄", "Print")}</button>
</nav>''')
    css, js = ((HERE / ("flow." + ext)).read_text(encoding="utf-8") for ext in ("css", "js"))
    files["flow.html"] = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{sources.policy(js, css)}">
<title>Recovery in four steps · 그림으로 보는 복구 판단 · Duet Lab</title>
<meta name="description" content="Follow a write, compare the two copies and decide whether to recover. Illustrated, offline drills for twelve tools. 두 노드의 기록을 비교하고 복구 여부를 결정해 보세요.">
{sources.ICON_LINK}
<link rel="canonical" href="{SITE}flow.html">
<meta property="og:type" content="website">
<meta property="og:title" content="Duet Lab · Recovery in four steps">
<meta property="og:description" content="Start with a missing SQLite order. Compare two copies and practice the recovery decision for 12 tools in English or Korean.">
<meta property="og:image" content="{SITE}animations/preview.png">
<meta property="og:image:width" content="1280">
<meta property="og:image:height" content="640">
<meta property="og:image:alt" content="The first backup passes validation. The original has orders 42 and 43, while the restored copy contains only 42.">
<meta name="twitter:card" content="summary_large_image">
<style>{css}</style>
</head>
<body>
<header class="live"><div class="wrap">{"".join(nav)}</div></header>
<main class="wrap"><div id="contents">{"".join(contents)}</div>
{"".join(articles)}</main>
<script>{js}</script>
</body>
</html>
'''
    return files
