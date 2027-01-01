"""Build language-specific, script-free incident pages from the Wiki and comparison inputs."""

import json
import re
from html import escape as e
from html import unescape

from duet_lab import catalog, comparison
from duet_lab.portable import print_links

from . import clock_order, etcd_space, fieldnotes, receipt_inventory, recovery_records, sources
from .sources import OWNER, ROOT, SITE, WIKI, require

HERE = ROOT / "handbook"
DEMOS = (
    "",
    "flow.html",
    "route.html",
    "xa.html",
    "receipts.html",
    "backup.html",
    "reply.html",
    "shift.html",
    "scans.html",
    "manual.html",
    "pilot.html",
    "download.html",
    "identify.html",
    "order-43.html",
    "orders.html",
    "tools.html",
    "recovery.html",
    "guide.html",
    "compare.html",
)
LANGUAGES = {"en": "cases/", "ko": "cases/ko/"}
ARROW = '<span aria-hidden="true">→</span>'
LOGO = """<svg width="39" height="35" viewBox="0 0 44 36" fill="none" aria-hidden="true">
<path d="M4 5h9C24 5 20 31 31 31H40M4 31h9C24 31 20 5 31 5H40" stroke="#1752ce" stroke-width="6" stroke-linecap="round"/>
<circle cx="4" cy="5" r="4" fill="#132947"/><circle cx="40" cy="5" r="4" fill="#132947"/></svg>"""


def route(lang, name="index"):
    return LANGUAGES[lang] + name + ".html"


def public(lang, name="index"):
    return SITE + route(lang, name).removesuffix("index.html")


def parse_cards(text):
    """Each observation compares precisely two things. Both labels must be visible."""
    rows = json.loads(text)
    require(
        isinstance(rows, dict) and set(rows) == set(catalog.FIELDS), "Match observations to tools."
    )
    for name, pair in rows.items():
        error = "Review the two observations for " + name
        require(isinstance(pair, dict) and pair.keys() == LANGUAGES.keys(), error)
        for record in pair.values():
            require(isinstance(record, list) and len(record) == 3, error)
            caption, first, second = record
            require(all(isinstance(x, list) and len(x) == 2 for x in [first, second]), error)
            require(first[0] != second[0] and first[1] != second[1], error)
            for label in [caption, *first, *second]:
                require(
                    isinstance(label, str)
                    and label.isprintable()
                    and label.strip() == label
                    and 0 < len(label) < 60,
                    error,
                )
        for i in (1, 2):
            a, b = pair["en"][i], pair["ko"][i]
            require(re.findall(r"\d+", a[1]) == re.findall(r"\d+", b[1]), error)
    return rows


def story(name, body):
    """Both the flow and the case use the same stop condition and evidence."""
    items = body.strip().split("\n\n")
    require(len(items) >= 6, f"Check case paragraphs for {name}.")
    _, what, stop, fit, *notes, links, _ = items
    return what, stop, fit, notes, links


class Edition:
    def __init__(self, lang, render_inline):
        self.render_inline = render_inline
        self.lang = lang
        self.other = "en" if lang == "ko" else "ko"
        self.suffix = self.t("-KO", "")
        self.root = self.t("../../", "../")
        self.css = (HERE / "cases.css").read_text(encoding="utf-8")

    def t(self, ko, en):
        return ko if self.lang == "ko" else en

    def guide(self, chapter):
        return f"{self.root}guide.html?lang={self.lang}#{chapter}{self.suffix}"

    def inline(self, text):
        def anchor(m):
            url = unescape(m[1])
            sources.link(url)
            if url == SITE + "xa.html?lang=" + self.lang:
                url = self.root + "xa.html?lang=" + self.lang
            elif url.startswith(WIKI + "/"):
                url = self.root + "guide.html?lang=" + self.lang + "#" + url[len(WIKI) + 1 :]
            return f'<a href="{e(url)}">'

        return re.sub(r'<a href="([^"]+)">', anchor, self.render_inline(text))

    def outer(self, name, title, description, article, identity):
        t = self.t
        css = self.css
        if name == "pgduet":
            css += (HERE / "clock_order.css").read_text(encoding="utf-8")
            css += (HERE / "receipt_inventory.css").read_text(encoding="utf-8")
        elif name == "etcdduet":
            css += (HERE / "etcd_space.css").read_text(encoding="utf-8")
        elif name in ("valkeyduet", "gitduet", "s3duet"):
            css += (HERE / "recovery_records.css").read_text(encoding="utf-8")
            if name == "s3duet":
                css += (HERE / "invoice.css").read_text(encoding="utf-8")
        other_link = self.t("../", "ko/") + name + ".html"
        url = public(self.lang, name)
        en = public("en", name)
        ko = public("ko", name)
        image = SITE + "cases/previews/" + name + "-" + self.lang + ".png"
        home = self.root + "index.html?lang=" + self.lang
        page = f'''<!doctype html>
<html lang="{self.lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{sources.policy(None, css)}">
<meta name="referrer" content="no-referrer">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<meta name="source-sha256" content="{identity}">
{sources.ICON_LINK}
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en" href="{en}">
<link rel="alternate" hreflang="ko" href="{ko}">
<link rel="alternate" hreflang="x-default" href="{en}">
<meta property="og:locale" content="{t("ko_KR", "en_US")}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Duet Lab">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta property="og:image:width" content="1280">
<meta property="og:image:height" content="640">
<meta property="og:image:type" content="image/png">
<meta property="og:image:alt" content="{e(title + " · " + description)}">
<meta name="twitter:card" content="summary_large_image">
<style>{css}</style>
</head>
<body>
<a class="skip" href="#main">{t("본문 바로가기", "Skip to content")}</a>
<header><nav class="wrap" aria-label="{t("페이지 이동", "Site navigation")}">
<a class="brand" href="{home}">{LOGO}Duet Lab</a>
<a class="library" href="index.html">{t("사례 12개", "12 cases")}</a>
<a class="language" hreflang="{self.other}" lang="{self.other}" href="{other_link}">{t("English", "한국어")}</a>
</nav></header>
<main id="main" class="wrap">{article}</main>
<footer><div class="wrap">
<p class="address"><a href="{url}">{url}</a></p>
<strong>{t("두 노드와 수동 복구", "Two nodes, manual recovery")}</strong>
<p>{t("자동 승격은 없습니다. 운영자가 기존 쓰기 경로의 차단을 확인하고 승인한 요청과 실제 데이터를 대조한 뒤 복구를 결정합니다.", "No automatic promotion. An operator verifies that the old writer is isolated, compares stored data against accepted requests and decides how to recover.")}</p>
<div class="refs"><a href="{self.guide("Pilot")}">{t("팀 도입 시험", "Team pilot")}</a><a href="{self.guide("Contributing")}">{t("문서 고치기", "Improve these docs")}</a><a href="{OWNER}/duet-lab">GitHub</a></div>
</div></footer>
</body></html>
'''

        page = print_links(page, url, interactive=False)
        digest = sources.preview_digest(page)
        return page.replace("<style>", f'<meta name="preview-sha256" content="{digest}">\n<style>')

    def questions(self, blocks, name):
        """Keep the Wiki's follow-up questions with the original stop condition."""
        error = f"Review the question and answer paragraphs for {name}."
        groups = []
        for text in blocks:
            if text.startswith("#"):
                match = re.fullmatch(r"### (.+)", text)
                require(match and match[1].strip(), error)
                groups.append((e(match[1]), []))
            else:
                require(groups and text.strip(), error)
                groups[-1][1].append(f"<p>{self.inline(text)}</p>")
        require(all(paragraphs for _, paragraphs in groups), error)
        return "".join(
            f"<details><summary>{title}</summary>{''.join(parts)}</details>"
            for title, parts in groups
        )

    def detail(self, name, row, chapter, record, source, ubuntu):
        t = self.t
        engine = e(row["engine"])
        question, body = chapter
        what, stop, fit, notes, links = story(name, body)
        questions = self.questions(notes, name)
        prefix = t("**중단할 때**", "**When to stop**")
        require(stop.startswith(prefix), f"Include the stop condition for {name}.")
        stop = stop.removeprefix(prefix).strip()
        evidence = re.findall(r"\[([^\]]+)\]\((https://[^)]+)\)", links)
        require(evidence, f"Provide test evidence for {name}.")
        proof_label, proof = evidence[0]
        require(
            re.fullmatch(
                re.escape(OWNER) + r"/(?:" + name + r"|duet-lab)/blob/[a-f0-9]{40}/.+", proof
            ),
            "Link to an exact experiment.",
        )
        caption, first, second = record

        def panel(item):
            label, value = item
            return f"<div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>"

        # The continuous recovery comparison uses different sample orders.
        # Point to the exact 42/43 restore exercise for this observation.
        if name == "sqliteduet":
            proof_label = t("복원 결과 재현", "Reproduce this restore")
            proof = self.guide("First-restore")
        outward = "↗" if proof.startswith("https://") else "→"
        sample = panel(first) + panel(second)
        base = OWNER + "/" + name
        demo = self.root + "tools.html?tool=" + name + "&amp;lang=" + self.lang
        compare = self.root + "compare.html?tool=" + name + "&amp;lang=" + self.lang
        alt = row[self.lang]
        native = e(row["alternative"])
        rejoin = byte = clock = inventory = space = records = ""
        more = ""
        if name == "sqliteduet":
            link = f"{self.root}backup.html?lang={self.lang}"
            label = t("사본 세 개를 복원하면 43번이 어디에 남을까요?", "Which of three copies restores order 43?")
            more = f'<p class="note"><a href="{link}">{label} →</a></p>'
        elif name == "etcdduet":
            space = etcd_space.render(self.lang)
            title = t("경보를 지운 뒤 거부된 주문 세 건", "Three refused orders after the alarm cleared")
            more = f'<p class="note"><a href="#etcd-space">{title} ↓</a></p>'
        elif name in ("valkeyduet", "gitduet", "s3duet"):
            anchor, title, records = recovery_records.render(name, self.lang)
            more = f'<p class="note"><a href="#{anchor}">{title} ↓</a></p>'
        elif name == "pgduet":
            link = f"{self.root}route.html?lang={self.lang}#drain-{self.lang}"
            label = t("쓰기 권한을 회수한 뒤에 커밋하면?", "Can the app commit after we revoke writes?")
            clock = clock_order.render(self.lang)
            inventory = receipt_inventory.render(self.lang)
            check = t("주문은 같지만 영수증이 없을 때", "Matching orders, missing receipts")
            kept = t("같은 키에 두 번 쓴 결과", "Two inserts, one key")
            more = (f'<p class="note"><a href="{link}">{label} →</a></p>'
                    f'<p class="note"><a href="#two-clocks">{kept} ↓</a></p>'
                    f'<p class="note"><a href="#missing-receipt">{check} ↓</a></p>')
        elif name == "mariaduet":
            link = f"{self.root}xa.html?lang={self.lang}"
            label = t("주문 2번이 두 번 들어갔나요?", "Did order 2 go through twice?")
            again = f"{self.root}reply.html?lang={self.lang}"
            retry = t("169번을 다시 보내도 될까요?", "Should we send 169 again?")
            more = (f'<p class="note"><a href="{link}">{label} →</a></p>'
                    f'<p class="note"><a href="{again}">{retry} →</a></p>')
        elif name == "weedduet":
            rejoin = fieldnotes.rejoin(self.lang)
            byte = fieldnotes.one_byte(self.lang)
            pair = f"{self.root}scans.html?lang={self.lang}"
            label = t("반대 방향으로 12개를 보내면?", "Send twelve files in the other direction")
            more = (
                '<p class="note"><a href="#rejoin">' + t("파일 50개를 다시 읽은 결과", "Check all 50 reads")
                + ' ↓</a> · <a href="#one-byte">' + t("한 바이트 차이", "A one-byte change") + ' ↓</a></p>'
                + f'<p class="note"><a href="{pair}">{label} →</a></p>'
            )
        article = f'''
<div class="lead">
<div>
<p class="kicker">{engine}<span aria-hidden="true"> / </span><code>{name}</code></p>
<h1>{e(question)}</h1>
<div class="actions"><a class="primary" href="{demo}">{t("브라우저 실습", "Open the drill")} {ARROW}</a>
<a href="{self.guide("Engine-versions")}">{t("시험한 버전", "Tested versions")}</a></div>
</div>
<figure><figcaption>{e(caption)}</figcaption>
<dl class="pair">{sample}</dl>
<a class="proof" href="{e(proof)}">{e(proof_label)}<span aria-hidden="true"> {outward}</span></a>
</figure>
</div>
<div class="story">
<section><h2>{t("실험에서 확인한 것", "What happened")}</h2>
<p>{self.inline(what)}</p>
<p class="note">{t("합성 데이터로 관측한 한 사례입니다. 같은 결과나 복구 시간을 보장하지 않습니다.", "This is one observation with test data. Results and recovery times can vary.")}
<a href="#ubuntu">{t("두 VM에서 따로 한 시험 보기", "See the separate trial on two VMs")} ↓</a></p>{more}
<a href="{self.root}flow.html?tool={name}&amp;lang={self.lang}">{t("그림으로 네 단계 따라가기", "Walk through the four illustrated steps")} {ARROW}</a></section>
<section class="stop"><h2>{t("중단할 때", "When to stop")}</h2>
<p>{self.inline(stop)}</p>
<a href="{self.guide("Recovery-decisions")}">{t("복구 전 확인 순서", "Review the recovery checks")} {ARROW}</a>{questions}</section>
</div>
<section class="choice">
<h2>{t("어떤 방식이 맞을까요?", "Which approach fits?")}</h2>
<p>{self.inline(fit)}</p>
<dl class="trade">
<div><dt>{native}</dt><dd>{e(alt["native"])}</dd></div>
<div><dt>{name}</dt><dd>{e(alt["fit"])}</dd></div>
</dl>
<p><strong>{t("고려할 제약", "Trade-off")}</strong> {e(alt["cost"])}</p>
<a href="{compare}">{t("기존 방식과 실험 결과 비교", "Compare the alternatives and test results")} {ARROW}</a>
</section>
{clock}{inventory}{space}{records}{rejoin}{byte}{ubuntu}
<div class="refs">
<a href="{base}/blob/main/{t("README.ko.md", "README.md")}">{t("로컬에서 시작하기", "Start locally")}</a>
<a href="{self.guide(name)}">{t("검색 안내서", "Searchable guide")}</a>
<a href="{base}/wiki">{name} Wiki</a>
<a href="{base}/blob/main/{t("CONTRIBUTING.ko.md", "CONTRIBUTING.md")}">{t("프로젝트에 기여하기", "Contribute")}</a>
</div>'''
        title = row["engine"] + " · " + question + " | Duet Lab"
        summary = f"{caption}. {first[0]} {first[1]} · {second[0]} {second[1]}."
        return self.outer(name, title, summary, article, sources.identity({name: source}))

    def index(self, rows, chapters, homes):
        t = self.t

        def group(live, heading):
            links = []
            for name, row in rows.items():
                if row["live"] != live:
                    continue
                topic = chapters[name + self.suffix][0]
                links.append(f'''<li><a href="{name}.html"><span>{e(row["engine"])}</span>
<strong>{e(topic)}</strong>{ARROW}</a></li>''')
            return f'<section class="group"><h2>{heading}</h2><ul>{"".join(links)}</ul></section>'

        title = t("두 노드의 복구 사례 12개", "12 two-node recovery cases")
        summary = t(
            "쓰기 성공부터 백업 복원까지, 두 노드에 실제로 남은 데이터를 대조하세요. 실험 결과와 중단 조건을 도구별로 확인할 수 있습니다.",
            "Compare what two nodes kept after a successful write, a restore or a transfer. Check the experiment and learn when to stop.",
        )
        article = f'''
<div class="lead">
<div>
<p class="kicker">{t("Duet Lab 실험 기록", "Duet Lab field notes")}</p>
<h1>{t("두 노드에 무엇이 남았을까요?", "What did the two nodes keep?")}</h1>
<p>{summary}</p>
</div>
<figure><figcaption>{t("주문 43이 들어오기 전후의 백업", "Backups before and after order 43")}</figcaption>
<dl class="pair"><div><dt>{t("첫 복원", "First restore")}</dt><dd>42</dd></div><div><dt>{t("새 백업 복원", "Fresh restore")}</dt><dd>42, 43</dd></div></dl>
<a class="proof" href="sqliteduet.html">{t("SQLite 사례 읽기", "Read the SQLite case")} {ARROW}</a>
</figure>
</div>
<div class="groups">
{group(True, t("서비스 노드", "Replicated services"))}
{group(False, t("백업과 전송", "Backup and transfer"))}
</div>
<div class="refs"><a href="{self.guide("Choose-a-tool")}">{t("검색과 오프라인 저장", "Search and save offline")}</a>
<a href="{self.root}compare.html?lang={self.lang}">{t("기존 도구와 비교", "Compare alternatives")}</a>
<a href="{self.guide("First-restore")}">{t("주문 두 건 복원하기", "Restore two orders")}</a></div>'''
        return self.outer("index", title + " | Duet Lab", summary, article, sources.identity(homes))


def render(pages, render_inline):
    homes = sources.projects()
    chapters = sources.project_chapters(homes, pages)
    notes, pins, trials = fieldnotes.load()
    cards = parse_cards((HERE / "observations.json").read_text(encoding="utf-8"))
    rows = comparison.compile_rows(
        json.loads(comparison.SOURCE.read_bytes()), json.loads(catalog.TRIALS.read_bytes())
    )
    files = {}
    for lang in LANGUAGES:
        edition = Edition(lang, render_inline)
        files[route(lang)] = edition.index(rows, chapters, homes)
        for name, row in rows.items():
            files[route(lang, name)] = edition.detail(
                name, row, chapters[name + edition.suffix], cards[name][lang], homes[name],
                fieldnotes.render(name, lang, notes[name], pins[name], trials[name]),
            )
    urls = sorted({SITE + n for n in DEMOS} | {SITE + p.removesuffix("index.html") for p in files})
    files["sitemap.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{e(u)}</loc></url>\n" for u in urls)
        + "</urlset>\n"
    )
    return files


def publish(files, *, write):
    docs = ROOT / "docs"
    for name in files:
        path = docs / name
        require(
            docs in path.parents
            and not path.is_symlink()
            and path.resolve() == path
            and (not path.exists() or (path.is_file() and path.stat().st_nlink == 1)),
            f"Refusing unexpected output path {name}.",
        )
    for name, text in files.items():
        path = docs / name
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())
        else:
            require(
                path.is_file() and path.read_bytes() == text.encode(),
                f"Rebuild {name} using python -m handbook.build --write.",
            )
