"""A second observation on the incident pages. Keep the original drill separate."""

import hashlib
import json
import re
from html import escape
from pathlib import Path

from duet_lab import catalog, clients

from .sources import OWNER, require

DATA = Path(__file__).with_suffix(".json")
COLORS = ("#184cb4", "#156051")
INK = "#102644"
FIELDS = {"title", "finding", "action", "caption", "rows"}
LINKS = {
    "two-guest.json": ("두 VM의 기록", "Two-guest log"),
    "first-start.json": ("DNS 검사", "DNS check"),
    "rolling-reboot.json": ("순차 재부팅", "Reboots"),
    "approved-route.json": ("쓰기 경로", "Write route"),
    "prepared-xa.json": ("대기 거래", "Prepared XA"),
    "client-reply.json": ("앱 응답 · VM 한 대", "Client log · one VM"),
    "quadlet-start.json": ("시작과 종료", "Start and stop"),
    "sha1.json": ("Git SHA-1", "Git SHA-1"),
    "sha256.json": ("Git SHA-256", "Git SHA-256"),
}


def label(value):
    return isinstance(value, str) and value.isprintable() and value.strip() == value and bool(value)


def validate(notes, pins):
    require(isinstance(notes, dict) and notes.keys() == pins.keys(), "Match notes to the twelve tools.")
    for tool, item in notes.items():
        error = f"Check the illustrated Ubuntu trial for {tool} in {DATA.name}."
        require(isinstance(item, dict) and set(item) == {"report", "report_sha256", "form", "ko", "en"}, error)
        reports = {Path(k).name: sha for k, sha in pins[tool]["reports"].items()}
        require(reports.keys() <= LINKS.keys() and label(item["report"]), error)
        require(item["report"] in reports and reports[item["report"]] == item["report_sha256"], error)
        kind = item["form"]
        require(kind in ("bars", "branches", "messages", "matrix"), error)
        for entry in (item["ko"], item["en"]):
            require(isinstance(entry, dict) and entry.keys() == FIELDS, error)
            require(all(label(entry[k]) for k in FIELDS - {"rows"}), error)
            rows = entry["rows"]
            require(isinstance(rows, list) and 2 <= len(rows) <= 4, error)
            require(all(isinstance(r, list) and all(label(x) for x in r) for r in rows), error)
            if kind == "matrix":
                require(3 <= len(rows[0]) <= 4 and all(len(r) == len(rows[0]) for r in rows), error)
            else:
                require(len(rows) == 2 and all(len(r) == 2 for r in rows), error)
            if kind == "bars":
                require(all(re.fullmatch(r"[1-9][0-9]{0,2}(?:,[0-9]{3})?(?:\.[0-9])?", r[1]) for r in rows), error)
        ko, en = item["ko"]["rows"], item["en"]["rows"]
        require(list(map(len, ko)) == list(map(len, en)), error)
        for left, right in zip(ko, en):
            if kind in ("bars", "messages"):
                require(left[1] == right[1], error)
            for a, b in zip(left, right):
                require(re.findall(r"[0-9][0-9.,]*", a) == re.findall(r"[0-9][0-9.,]*", b), error)


def load():
    pins, trials = clients.selection()
    notes = json.loads(DATA.read_bytes())
    validate(notes, pins)
    return notes, pins, trials


def text(x, y, value, *, anchor="middle", fill=INK, size=17):
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
        f'text-anchor="{anchor}">{escape(value)}</text>'
    )


def bars(rows):
    values = [float(number.replace(",", "")) for _, number in rows]
    for i, (name, number) in enumerate(rows):
        y = 66 + i * 48
        width = 168 * values[i] / max(values)
        yield text(18, y + 6, name, anchor="start")
        yield f'<rect x="77" y="{y - 10}" width="168" height="20" fill="#dce5f0"/>'
        yield f'<rect x="77" y="{y - 10}" width="{width:.2f}" height="20" fill="{COLORS[i]}"/>'
        yield text(320, y + 6, number, anchor="end", fill=COLORS[i])


def branches(rows):
    for i, (name, outcome) in enumerate(rows):
        y = 66 + i * 48
        yield text(18, y + 6, name, anchor="start")
        yield f'<path d="M146 {y}h30m-7 -7 7 7-7 7" fill="none" stroke="#5d7893" stroke-width="2"/>'
        yield text(320, y + 6, outcome, anchor="end", fill=COLORS[i])


def messages(rows):
    for i, (name, payload) in enumerate(rows):
        y = 66 + i * 48
        yield text(22, y + 6, name)
        for j in range(3):
            x = 42 + j * 47
            yield f'<rect x="{x}" y="{y - 17}" rx="4" width="40" height="34" fill="#dee8f5"/>'
            yield text(x + 20, y + 6, str(j + 1))
        yield f'<rect x="183" y="{y - 17}" rx="4" width="137" height="34" fill="{COLORS[i]}"/>'
        yield text(251, y + 6, "4 · " + payload, fill="#ffffff")


def matrix(rows):
    for i, row in enumerate(rows):
        y = 64 + i * 36
        if i == 0:
            yield '<path d="M14 75h308" stroke="#a6b8cf"/>'
        for j, value in enumerate(row):
            x = round(10 + (j + 0.5) * 316 / len(row))
            yield text(x, y, value, size=16 if i == 0 else 17, fill=COLORS[0] if i == 0 else INK)


DRAW = {"matrix": matrix, "messages": messages, "branches": branches, "bars": bars}


def draw(kind, note):
    rows, title = note["rows"], note["caption"]
    description = ". ".join([title, *(" / ".join(r) for r in rows)])
    height = 88 + (len(rows) - 1) * 36 if kind == "matrix" else 145
    content = "".join(DRAW[kind](rows))
    return (
        f'<svg width="100%" viewBox="0 0 336 {height}" role="img" '
        f'aria-label="{escape(description)}" font-weight="600">'
        f'<rect width="336" height="{height}" rx="10" fill="#f3f7fc"/>'
        + text(16, 30, title, anchor="start", size=16)
        + content
        + "</svg>"
    )


def render(name, lang, item, pin, trial):
    note = item[lang]
    ko = lang == "ko"
    date = trial["observed_at"][:10]
    context = "별도 시험 · Ubuntu VM 2대" if ko else "Separate trial · Two Ubuntu VMs"
    primary = item["report"]
    links = []
    for path in sorted(pin["reports"], key=lambda p: Path(p).name != primary):
        filename = Path(path).name
        if filename == "two-guest.json" and name in catalog.LIVE:
            label = "통신 단절" if ko else "Network cut"
        else:
            label = LINKS[filename][0 if ko else 1]
        href = f'{OWNER}/{name}/blob/{pin["commit"]}/{path}'
        links.append(f'<a href="{escape(href)}">{escape(label)} ↗</a>')
    if name == "natsduet":
        # The log has counts. The fixture gives the two distinct bodies at sequence 4.
        test = f'{OWNER}/{name}/blob/{pin["commit"]}/tests/integration.py#L100-L108'
        payloads = "네 번째 본문" if ko else "Message bodies"
        links.append(f'<a href="{escape(test)}">{payloads} ↗</a>')
    return f'''<section class="story" id="ubuntu" aria-labelledby="ubuntu-title">
<div>
<p class="kicker">{context}</p>
<h2 id="ubuntu-title">{escape(note["title"])}</h2>
<p>{escape(note["finding"])}</p>
<p class="note">{escape(note["action"])}</p>
</div>
<div>
{draw(item["form"], note)}
<p class="note"><time datetime="{date}">{date}</time> · UTC · GitHub JSON</p>
<div class="actions">{"".join(links)}</div>
</div>
</section>'''


# Both records postdate the pinned client kit. Keep them separate from the
# archived two-guest rollout and from the deliberately interrupted transfer.
WEED_RESULTS = f"{OWNER}/weedduet/blob/da8beafd27f796d460e9e60ffeba5067a4bd3dd7/test/results"


def partition_records():
    def read(filename, digest):
        data = (DATA.parents[1] / "examples/weedduet" / filename).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest, f"Check {filename} against {WEED_RESULTS}.")
        return json.loads(data)

    gap = read("partition-rejoin.json", "480c73d1cff2a8234a00b55a1606242e15d5e48f159c325ebaa928fdba2b6bf4")
    pair = read("partition-pair.json", "a56d190662b30b5a08177f1b19d4b8a228c49617723d870d9909d6875cc005b9")
    return gap, pair


def rejoin(lang):
    """Separate, single-host t02. The page also works from the ZIP with scripting disabled."""
    base = f"{WEED_RESULTS}/partition-rejoin"
    gap, _ = partition_records()
    named = gap["reproduction"]["named"]
    missing = set(named["a_get_404_for_b"])
    require(missing == set(named["a_distinct_b_ids_with_lookup_failure"]), "Compare paths before drawing.")
    cells = []
    for i in range(1, 51):
        y, x = divmod(i - 1, 10)
        absent = i in missing
        bg, ink = ("#fff1eb", "#9c3423") if absent else ("#e4f3ef", "#135453")
        mark = '<path d="M7 26h15" stroke="#9c3423" stroke-width="2"/>' if absent else ""
        cells.append(
            f'<g transform="translate({10 + x * 32} {45 + y * 34})">'
            f'<title>b-{i}.txt · HTTP {404 if absent else 200}</title>'
            f'<rect width="28" height="30" rx="3" fill="{bg}"/>'
            f'{text(14, 21, str(i), fill=ink, size=16)}{mark}</g>'
        )
    if lang == "ko":
        context = "별도 시험 · 한 VM의 두 사이트"
        question = "32번을 읽었다면 앞의 파일도 다 왔을까요?"
        lead = (
            "연결을 끊고 A와 B에 서로 다른 파일을 50개씩 썼습니다. 다시 연결한 지 120초 뒤, "
            "B에 쓴 파일을 A에서 하나씩 읽었습니다. 읽을 수 있는 가장 큰 번호는 32번이었습니다."
        )
        reveal = "누락된 번호와 원인 보기"
        finding = (
            "28번이 비었습니다. 29~32번은 읽혔고 33~50번은 없었습니다. A의 동기화 로그에서 "
            "빠진 경로 19개를 찾았습니다. 모두 B의 이름을 조회하다가 실패했습니다."
        )
        action = "새 디렉터리로 열 번 더 시험하자 모두 성공했습니다. 앞서 빠진 파일은 원래 목록으로 다시 확인하세요."
        alt = "B에서 쓴 파일을 A에서 읽은 결과. 28번과 33~50번에서 404가 왔습니다."
        legend = "밑줄은 A에서 404 응답을 받은 파일입니다. B에서는 50개를 모두 읽었습니다."
        how, source = "재현 방법", "측정값"
        suffix = "#한국어"
    else:
        context = "Separate trial · Two sites on one VM"
        question = "File 32 arrived. Did all the earlier files arrive?"
        lead = (
            "We cut the link and wrote 50 different files on each side. "
            "120 seconds after reconnecting, we asked A for every file written on B. "
            "The highest number we could read was 32."
        )
        reveal = "See which files went missing and why"
        finding = (
            "File 28 was missing. Files 29–32 arrived, then 33–50 were missing. "
            "We looked up all 19 paths in A’s sync log. Each download had failed because the worker "
            "could not resolve B’s name."
        )
        action = "Ten more runs on new directories passed. Only a check of the original paths can tell you what happened to those files."
        alt = "Reads from A of the files written on B. File 28 and files 33–50 returned 404."
        legend = "Underlined files returned 404 on A. We could read all 50 on B."
        how, source = "Repeat the test", "Measurements"
        suffix = ""
    return f'''<section class="story" id="rejoin" aria-labelledby="rejoin-title">
<div>
<p class="kicker">{context}</p>
<h2 id="rejoin-title">{question}</h2>
<p>{lead}</p>
<details>
<summary><strong>{reveal}</strong></summary>
<p>{finding}</p>
<p class="note">{action}</p>
</details>
</div>
<div>
<svg width="100%" viewBox="0 0 336 225" role="img" aria-label="{alt}" font-weight="600">
{text(10, 26, "GET /t02/b-{n}.txt", size=16, anchor="start")}
{text(326, 26, "B → A", size=16, anchor="end")}
{"".join(cells)}
</svg>
<p class="note">{legend}</p>
<div class="actions"><a href="{base}.md{suffix}">{how} ↗</a><a href="{base}.json">{source} ↗</a></div>
</div>
</section>'''


def one_byte(lang):
    _, run = partition_records()
    refs = run["references"]
    control = run["negative_control"]
    filename = Path(control["path"]).name
    if lang == "ko":
        context = "고정 주소 · Ubuntu VM 두 대"
        title = "100개, 282바이트. 어디가 다를까요?"
        lead = (
            "통신을 끊고 양쪽에 파일을 50개씩 썼습니다. 다시 연결한 뒤 두 서버에서 읽은 파일 100개는 "
            "내용까지 같았습니다. 그런데 대조 목록 두 개 중 하나를 쓰면 양쪽 모두 검사에 실패했습니다."
        )
        reveal = "어느 파일이 바뀌었는지 보기"
        answer = (
            "서버에 있는 파일은 건드리지 않았습니다. 별도로 보관한 사본에서 "
            f"<code>{filename}</code>의 첫 글자만 바꾸고 대조 목록을 새로 만들었습니다. "
            "처음 쓴 내용과 대조하니 두 서버 모두 검사를 통과했습니다."
        )
        note = "수집에 성공해도 내용이 다를 수 있습니다. 복구 전에는 대조 목록을 언제, 어디서 만들었는지부터 확인하세요."
        names = ("원래 목록", "바꾼 목록")
        caption = "오른쪽 열에는 파일 100개를 담은 목록 전체의 해시를 앞 여덟 자리만 표시했습니다."
        alt = "원래 목록에는 a1, 바꾼 목록에는 x1이 들어 있습니다. 두 목록의 전체 해시도 다릅니다."
        source = "두 목록의 전체 해시와 검사 결과"
    else:
        context = "Fixed addresses · Two Ubuntu VMs"
        title = "100 files, 282 bytes. What changed?"
        lead = (
            "We cut the link and wrote 50 files on each side. After reconnecting we read all 100 files "
            "on both servers. The two servers agreed on every byte. Only one of our two reference lists passed."
        )
        reveal = "Find the byte that changed"
        answer = (
            "We left the servers alone. We changed the first byte of "
            f"<code>{filename}</code> in an offline copy and built a new reference. "
            "Both checks passed with the original record of the writes."
        )
        note = "A successful collection can report a mismatch. Before restoring files, check where and when the reference was made."
        names = ("Original", "Changed")
        caption = "The right column shows the first eight characters of the digest for all 100 files together."
        alt = "The original reference uses a1, the changed one uses x1. Both checks failed only with the changed reference."
        source = "Full digests and both checks"
    rows = []
    for i, key in enumerate(("approved", "negative")):
        y = 69 + 48 * i
        color, background = ("#115650", "#e4f3ef") if i == 0 else ("#9c3423", "#fff1eb")
        rows.append(text(10, y + 5, names[i], anchor="start", size=16))
        value = control["to" if i else "from"]
        for j, letter in enumerate(value):
            x = 117 + 32 * j
            fill = "#e4eaf2" if j else background
            rows.append(f'<rect x="{x}" y="{y - 18}" width="29" height="35" rx="4" fill="{fill}"/>')
            rows.append(text(x + 14, y + 6, letter, fill=INK if j else color, size=21))
        rows.append(text(320, y + 5, refs[key]["tree_sha256"][:8], anchor="end", fill=color))
    return f'''<section class="story" id="one-byte" aria-labelledby="byte-title">
<div>
<p class="kicker">{context}</p>
<h2 id="byte-title">{title}</h2>
<p>{lead}</p>
<details>
<summary><strong>{reveal}</strong></summary>
<p>{answer}</p>
<p><code>duet_collector_success=1</code> · <code>tree_mismatch</code></p>
<p class="note">{note}</p>
</details>
</div>
<div>
<svg width="100%" viewBox="0 0 336 150" role="img" aria-label="{alt}" font-weight="600">
{text(147, 26, filename, size=16)}
{text(320, 26, "목록 SHA-256" if lang == "ko" else "Tree SHA-256", size=16, anchor="end")}
<path d="M10 37h316" stroke="#a6b8cf"/>
{"".join(rows)}
</svg>
<p class="note">{caption}</p>
<div class="actions"><a href="{WEED_RESULTS}/ubuntu/partition-pair.json">{source} ↗</a></div>
</div>
</section>'''
