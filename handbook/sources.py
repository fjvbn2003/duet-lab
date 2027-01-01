"""Check the two Wiki editions and the offline guide without making a network request."""

import argparse
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlsplit

from duet_lab import portable

ICON_LINK = portable.ICON_LINK
inline_hash = portable.inline_hash
policy = portable.policy

ROOT = Path(__file__).resolve().parents[1]
WIKI = "https://github.com/fjvbn2003/duet-lab/wiki"
SPECIAL = {"Home", "_Footer", "_Sidebar"}
BLOCK = re.compile(r"^```(sh|text)\n(.+?)\n```$", re.M | re.S)
SLUG = r"[A-Za-z][A-Za-z0-9-]*"
INDEX = re.compile(r"^- \[([^\]\n]+)\]\(" + re.escape(WIKI) + "/(" + SLUG + r")\)$", re.M)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    require(path.is_dir() and not path.is_symlink(), "Expected a directory containing Wiki pages.")
    pages = {}
    for p in sorted(path.iterdir()):
        if p.name == ".git":
            continue
        require(
            p.is_file()
            and not p.is_symlink()
            and p.suffix == ".md"
            and (p.stem in SPECIAL or re.fullmatch(SLUG, p.stem)),
            f"Unexpected Wiki entry {p.name}",
        )
        pages[p.stem] = p.read_bytes().decode("utf-8")
    return pages


def compare(pages, other):
    """List differences only. Never copy files over an edit made on GitHub."""
    theirs = read(other)
    different = sorted(k for k in pages.keys() | theirs.keys() if pages.get(k) != theirs.get(k))
    require(not different, "Wiki differences in " + ", ".join(different))


def projects():
    """The source for each tool lives in its own GitHub Wiki as Home.md."""
    return read(ROOT / "handbook/projects")


def compare_projects(homes, folder):
    require(folder.is_dir() and not folder.is_symlink(), "Expected a directory of Wiki clones.")
    for name, text in homes.items():
        # The GitHub editor sometimes omits the final newline. Ignore only that difference.
        other = read(folder / name).get("Home")
        require(other in (text, text.removesuffix("\n")), f"Wiki differences in {name}/Home.md.")


OWNER = WIKI.removesuffix("/duet-lab/wiki")
SITE = "https://fjvbn2003.github.io/duet-lab/"
GUIDE_SECTION = re.compile(re.escape(SITE + "guide.html") + r"\?lang=(?:en|ko)#(" + SLUG + r")")
TOOL_WIKI = re.compile(re.escape(OWNER) + r"/([a-z][a-z0-9]*duet)/wiki")


def project_chapters(homes, pages):
    """Split each bilingual home into two searchable articles. Keep links local by language."""
    tools = set(json.loads((ROOT / "examples/fieldwork.json").read_bytes()))
    require(tools == homes.keys(), "Match the recorded tools to the project Wikis.")
    chapters = {}
    for name, text in sorted(homes.items()):
        error = f"Review handbook/projects/{name}.md."
        require(
            re.fullmatch("[a-z][a-z0-9]*duet", name)
            and text.endswith("\n")
            and not re.search(r"[\x00\r\u202a-\u202e\u2066-\u2069]|<[/!?A-Za-z]|```", text),
            error,
        )
        sections = text.split("\n\n---\n\n")
        require(len(sections) == 2, error)
        for section, lang, suffix in [(sections[0], "en", ""), (sections[1], "ko", "-KO")]:
            title, _, body = section.partition("\n\n")
            # The public Wiki links one reviewed SVG. The guide embeds the same art locally
            # instead of loading an image over the network. Reject other images or targets.
            fields = body.split("\n\n", 2)
            picture = SITE + "diagrams/" + name + (".ko" if suffix else "") + ".svg"
            walkthrough = SITE + "flow.html?tool=" + name + "&lang=" + lang + "&step=1"
            require(
                section.count("![") == 1 and len(fields) == 3
                and re.fullmatch(
                    r"\[!\[[^\[\]\n]{10,260}\]" + re.escape(f"({picture})]({walkthrough})"),
                    fields[1],
                ), error,
            )
            body = fields[0] + "\n\n" + fields[2]
            repo = OWNER + "/" + name
            require(
                re.fullmatch(r"## [^\n]+", title)
                and body
                and "\n## " not in body
                and "](" + repo + "/wiki)" in pages["Choose-a-tool" + suffix],
                error,
            )
            links = set(re.findall(r"\]\(([^)]+)\)", body))
            required = {
                repo + "/blob/main/README" + (".ko" if suffix else "") + ".md",
                SITE + "tools.html?tool=" + name + "&lang=" + lang,
                SITE + "flow.html?tool=" + name + "&lang=" + lang,
                SITE + "animations/" + name + (".ko" if suffix else "") + ".gif",
                SITE + "compare.html?tool=" + name + "&lang=" + lang,
                SITE + "guide.html?lang=" + lang + "#Pilot" + suffix,
            }
            require(required <= links, error)
            for url in links:
                link(url)
                if url.startswith(WIKI + "/"):
                    slug = url[len(WIKI) + 1 :]
                    require(
                        slug in pages.keys() - SPECIAL and slug.endswith("-KO") == bool(suffix),
                        error,
                    )
            chapters[name + suffix] = title[3:], body
    return chapters


def local_target(url, suffix):
    if url == WIKI:
        return "#Home" + suffix
    if url.startswith(WIKI + "/"):
        return "#" + url[len(WIKI) + 1 :]
    section = GUIDE_SECTION.fullmatch(url)
    if section:
        return "#" + section[1]
    project = TOOL_WIKI.fullmatch(url)
    if project:
        return "#" + project[1] + suffix
    # The Markdown renderer writes Korean heading fragments in percent-encoded
    # UTF-8. Keep the origin, path, query and existing escapes byte-for-byte.
    base, marker, fragment = url.partition("#")
    return base + marker + re.sub(r"[^\x00-\x7f]+", lambda part: quote(part[0]), fragment)


def identity(pages):
    digest = hashlib.sha256()
    for name, text in sorted(pages.items()):
        digest.update((name + ".md\0" + text + "\0").encode("utf-8"))
    return digest.hexdigest()


def commands(text):
    return [
        (kind, re.sub(r" --lang (?:en|ko)(?= |$)", "", content, flags=re.M) if kind == "sh" else "")
        for kind, content in BLOCK.findall(text)
    ]


def link(url):
    parts = urlsplit(url)
    require(
        parts.scheme == "https"
        and parts.netloc == parts.hostname
        and re.fullmatch(r"[a-z0-9.-]+", parts.netloc)
        and not re.search(r'[\s<>"\\]', url),
        "Use a plain HTTPS link without credentials or a port.",
    )


def rollout_link(lang):
    ko = lang == "ko"
    chapter = "Client-rollout-KO" if ko else "Client-rollout"
    alt = (
        "2단계와 4단계 모두 A는 RC2, B는 새 버전입니다. 작업 기록에서 업데이트와 롤백을 구분합니다."
        if ko else
        "A runs RC2 and B runs the new tools at both steps 2 and 4. Check the log for the direction of travel."
    )
    return f"[![{alt}]({SITE}rollout.{lang}.svg)]({SITE}guide.html?lang={lang}#{chapter})"


def client_link(lang):
    alt = (
        "두 파일을 되돌려도 lib/serve.py가 남으면 RC2와 일치하지 않습니다. 새 폴더의 pgduet은 RC1과 RC2가 같습니다."
        if lang == "ko" else
        "An extra lib/serve.py rules out RC2. With a fresh copy the pgduet files match both RC1 and RC2."
    )
    return f"[![{alt}]({SITE}identify.{lang}.svg)]({SITE}identify.html?lang={lang})"


def requests_link(lang):
    ko = lang == "ko"
    chapter = "Same-data-KO" if ko else "Same-data"
    alt = (
        "첫 백업은 저장되지 않습니다. 새 백업은 저장되지만 승인한 해시가 맞아야 복원됩니다."
        if ko else
        "B refuses the old transfer. It saves the new backup and restores it only with the approved digest."
    )
    return f"[![{alt}]({SITE}two-requests.{lang}.svg)]({SITE}guide.html?lang={lang}#{chapter})"


def interrupted_link(lang):
    ko = lang == "ko"
    chapter = "SQLite-stop-KO" if ko else "SQLite-stop"
    alt = (
        "두 주문을 읽을 수 있어도 검증 기록이 없으면 복원이 거부된다. 세 번째 시험에서만 복원됐다."
        if ko else
        "Both orders were visible, but restore refused the file without a receipt. Only the third run restored both orders."
    )
    return f"[![{alt}]({SITE}interrupted.{lang}.svg)]({SITE}guide.html?lang={lang}#{chapter})"


def roles_link(lang):
    ko = lang == "ko"
    chapter = "Pair-roles-KO" if ko else "Pair-roles"
    alt = (
        "A의 역할은 1, B는 0이었다. 수집 대상 a와 b가 모두 A의 응답을 받아 두 곳에 1이 기록됐다."
        if ko else
        "A reported 1 and B reported 0. Both targets a and b got A’s response, so each recorded 1."
    )
    return f"[![{alt}]({SITE}role-flags.{lang}.svg)]({SITE}guide.html?lang={lang}#{chapter})"


def notice_link(lang):
    ko = lang == "ko"
    chapter = "Role-notices-KO" if ko else "Role-notices"
    alt = (
        "불일치 해제와 확인 불가 알림 사이 118.8초 동안 두 노드의 검토 요청은 계속 열려 있었다."
        if ko else
        "Review remained open for the 118.8 seconds between Mismatch closing and Unverified firing."
    )
    return f"[![{alt}]({SITE}notice.{lang}.svg)]({SITE}guide.html?lang={lang}#{chapter})"


def chapter_text(name, text):
    # The offline guide draws this sequence itself and never fetches the Wiki image.
    diagrams = {
        "First-restore": (requests_link,),
        "Client-rollout": (rollout_link, client_link),
        "SQLite-transfer": (interrupted_link,),
        "Operations": (roles_link, notice_link),
    }
    for picture in diagrams.get(name.removesuffix("-KO"), ()):
        link = picture("ko" if name.endswith("-KO") else "en")
        require(text.count(link + "\n\n") == 1, f"Check the illustration and destination in {name}.")
        text = text.replace(link + "\n\n", "")
    return text


def validate(pages):
    require(SPECIAL <= pages.keys(), "Missing Home, _Sidebar or _Footer.")
    index = INDEX.findall(pages["_Sidebar"])
    ordered = [slug for _, slug in index]
    require(
        ordered and len(ordered) == len(set(ordered)) and set(ordered) == pages.keys() - SPECIAL,
        "List every chapter in _Sidebar exactly once.",
    )
    editions = {
        k: [(label, slug) for label, slug in index if slug.endswith("-KO") == ko]
        for k, ko in (("ko", True), ("en", False))
    }
    require(
        [s[:-3] for _, s in editions["ko"]] == [s for _, s in editions["en"]],
        "Keep both editions in the same order.",
    )
    require(len(re.findall(r"^## .+$", pages["Home"], re.M)) == 2, "Home needs both introductions.")
    for name, text in pages.items():
        require(
            text.endswith("\n") and not re.search(r"[\x00\r\u202a-\u202e\u2066-\u2069]", text),
            f"Check line endings or direction controls in {name}.",
        )
        prose = chapter_text(name, BLOCK.sub("", text))
        require(
            "```" not in prose and not re.search(r"<[/!?A-Za-z]|\!\[", prose),
            f"Check fenced commands or raw markup in {name}.",
        )
        for url in re.findall(r"\]\(([^)]+)\)", prose):
            link(url)
            if url.startswith(WIKI + "/"):
                require(url[len(WIKI) + 1 :] in ordered, f"Missing Wiki destination in {name}.")
    for label, slug in index:
        require(WIKI + "/" + slug + ")" in pages["Home"], f"Missing Home link to {slug}.")
        text = pages[slug]
        intro, _, rest = text.partition("\n\n")
        require(
            rest.startswith("## " + label + "\n\n") and rest.count("\n\n---\n\n") == 1,
            f"Check the title or footer of {slug}.",
        )
        other = slug[:-3] if slug.endswith("-KO") else slug + "-KO"
        require(WIKI + "/" + other + ")" in intro, f"Missing language switch on {slug}.")
        require(
            commands(text) == commands(pages[other]),
            f"Reconcile the commands in {slug} and {other}.",
        )
    return editions


class Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = set()
        self.article_links = {}
        self.commands = {}
        self.spans = {}
        self.in_span = False
        self.in_figure = False
        self.project_sources = {}
        self.article = None
        self.in_code = False
        self.titles = []
        self.csp = []
        self.icons = []
        self.canonical = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        require(
            len(a) == len(attrs)
            and not any(key.startswith("on") or key in {"src", "style", "srcset"} for key in a),
            f"Unexpected attribute on {tag}.",
        )
        if tag == "meta" and a.get("http-equiv"):
            require(a["http-equiv"] == "Content-Security-Policy", "Unexpected HTTP equivalent.")
            self.csp.append(a.get("content", ""))
        if "id" in a:
            require(a["id"] not in self.ids, "Duplicate anchor.")
            self.ids.add(a["id"])
        if tag == "link":
            if a.get("rel") == "icon":
                self.icons.append(a)
            else:
                self.canonical.append(a)
        elif "href" in a:
            url = a["href"]
            self.links.add(url)
            if self.article:
                self.article_links[self.article].add(url)
            if not url.startswith("#") and not (
                url == "guide.html" and a.get("download") == "Duet-Wiki.html"
            ):
                link(url)
                require(
                    {"noreferrer", "noopener"} <= set(a.get("rel", "").split()),
                    "Check the external link.",
                )
        if tag == "article":
            self.article = a["id"]
            self.commands[self.article] = []
            self.spans[self.article] = []
            self.article_links[self.article] = set()
            if "data-source" in a:
                self.project_sources[self.article] = a["data-source"]
        elif tag == "figure":
            # The renderer inserts diagrams with generated path labels into the chapter.
            self.in_figure = True
        elif tag == "code" and self.article and not (self.in_code or self.in_figure):
            self.in_span = True
            self.spans[self.article].append("")
        elif tag == "pre":
            self.in_code = True
            self.commands[self.article].append("")
        elif tag == "h1":
            self.titles.append(self.article)

    def handle_endtag(self, tag):
        if tag == "pre":
            self.in_code = False
        elif tag == "figure":
            self.in_figure = False
        elif tag == "code":
            self.in_span = False
        elif tag == "article":
            self.article = None

    def handle_data(self, text):
        if self.in_code:
            self.commands[self.article][-1] += text
        elif self.in_span:
            self.spans[self.article][-1] += text


def preview_digest(page):
    """Only style, navigation and the lead through the result figure appear in the image."""
    _, start, rest = page.partition("<style>")
    cover, end, _ = rest.partition("</figure>")
    require(start and end and "<h1>" in cover, "Missing case preview.")
    return hashlib.sha256((start + cover + end).encode()).hexdigest()


def check_render(pages, html, *, homes=None):
    validate(pages)
    homes = projects() if homes is None else homes
    extra = project_chapters(homes, pages)
    require(
        f'<meta name="projects-sha256" content="{identity(homes)}">' in html,
        "Rebuild the tool guides.",
    )
    require(
        f'<meta name="wiki-sha256" content="{identity(pages)}">' in html, "Rebuild docs/guide.html."
    )
    reader = Reader()
    reader.feed(html)
    reader.close()
    require(reader.icons == [{"rel": "icon", "href": portable.ICON}], "Check the embedded guide icon.")
    require(reader.canonical == [{"rel": "canonical", "href": SITE + "guide.html"}], "Check the canonical guide URL.")
    code = []
    for tag, filename in [("script", "handbook.js"), ("style", "handbook.css")]:
        part = (ROOT / "handbook" / filename).read_text(encoding="utf-8")
        require(
            re.findall(f"<{tag}>(.*?)</{tag}>", html, re.S) == [part],
            f"Rebuild the embedded {filename}.",
        )
        code.append(part)
    require(reader.csp == [policy(*code)], "Check the guide's content security policy.")
    chapters = {k: pages[k] for k in pages.keys() - SPECIAL}
    chapters.update({name: body for name, (_, body) in extra.items()})
    require(
        reader.project_sources
        == {slug: OWNER + "/" + slug.removesuffix("-KO") + "/wiki" for slug in extra},
        "Check the original Wiki for each project.",
    )
    require(
        set(reader.commands) == chapters.keys() | {"Home", "Home-KO"}
        and sorted(reader.titles) == sorted(reader.commands),
        "Expected one title per article.",
    )
    require(
        all(url[1:] in reader.ids for url in reader.links if url.startswith("#")),
        "Broken local anchor.",
    )
    for name in chapters:
        require(
            reader.commands[name] == [body for _, body in BLOCK.findall(chapters[name])],
            f"Rebuild the examples in {name}.",
        )
        # The central Wiki includes GitHub navigation outside the chapter body.
        body = chapters[name]
        if name not in extra:
            body = body.split("\n\n", 2)[2].rsplit("\n\n---\n\n", 1)[0]
        body = chapter_text(name, body)
        inline = BLOCK.sub("", body)
        require(
            reader.spans[name] == re.findall(r"`([^`\n]+)`", inline),
            f"Rebuild the inline examples in {name}.",
        )
        for url in re.findall(r"\]\((https://[^)]+)\)", inline):
            target = local_target(url, "-KO" if name.endswith("-KO") else "")
            require(target in reader.article_links[name], f"Missing destination from {name}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compare", type=Path, metavar="WIKI_CHECKOUT", help="also compare a local Wiki clone"
    )
    parser.add_argument(
        "--compare-projects",
        type=Path,
        metavar="DIR",
        help="read project Wiki clones in DIR/<tool>",
    )
    args = parser.parse_args()
    try:
        source = read(ROOT / "wiki")
        homes = projects()
        check_render(source, (ROOT / "docs/guide.html").read_text(encoding="utf-8"), homes=homes)
        if args.compare_projects:
            compare_projects(homes, args.compare_projects)
        if args.compare:
            compare(source, args.compare)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Checked {len(source) - 2} pages, {len(homes)} project Wikis and the embedded commands.")
    print("Wiki SHA-256", identity(source))
    print("Cases SHA-256", identity(homes))


if __name__ == "__main__":
    main()
