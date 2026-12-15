"""Check the two Wiki editions and the offline guide without making a network request."""

import argparse
import base64
import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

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
        prose = BLOCK.sub("", text)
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
            commands(text) == commands(pages[other]), f"Reconcile the commands in {slug} and {other}."
        )
    return editions


class Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = set()
        self.commands = {}
        self.article = None
        self.in_code = False
        self.titles = []
        self.csp = []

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
        if "href" in a:
            url = a["href"]
            self.links.add(url)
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
        elif tag == "pre":
            self.in_code = True
            self.commands[self.article].append("")
        elif tag == "h1":
            self.titles.append(self.article)

    def handle_endtag(self, tag):
        if tag == "pre":
            self.in_code = False
        elif tag == "article":
            self.article = None

    def handle_data(self, text):
        if self.in_code:
            self.commands[self.article][-1] += text


def inline_hash(text):
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def policy(js, css):
    return (
        f"default-src 'none';script-src 'sha256-{inline_hash(js)}';style-src 'sha256-{inline_hash(css)}';"
        "object-src 'none';base-uri 'none';form-action 'none';connect-src 'none';frame-src 'none'"
    )


def check_render(pages, html):
    validate(pages)
    require(f'<meta name="wiki-sha256" content="{identity(pages)}">' in html, "Rebuild docs/guide.html.")
    reader = Reader()
    reader.feed(html)
    reader.close()
    code = []
    for tag, filename in [("script", "handbook.js"), ("style", "handbook.css")]:
        part = (ROOT / "handbook" / filename).read_text(encoding="utf-8")
        require(
            re.findall(f"<{tag}>(.*?)</{tag}>", html, re.S) == [part], f"Rebuild the embedded {filename}."
        )
        code.append(part)
    require(reader.csp == [policy(*code)], "Check the guide's content security policy.")
    chapters = pages.keys() - SPECIAL
    require(
        set(reader.commands) == chapters | {"Home", "Home-KO"}
        and sorted(reader.titles) == sorted(reader.commands),
        "Expected one title per article.",
    )
    require(
        all(url[1:] in reader.ids for url in reader.links if url.startswith("#")), "Broken local anchor."
    )
    for name in chapters:
        require(
            reader.commands[name] == [body for _, body in BLOCK.findall(pages[name])],
            f"Rebuild the examples in {name}.",
        )
        for url in re.findall(r"\]\((https://[^)]+)\)", BLOCK.sub("", pages[name])):
            target = "#" + url[len(WIKI) + 1 :] if url.startswith(WIKI + "/") else url
            require(url == WIKI or target in reader.links, f"Missing destination from {name}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compare", type=Path, metavar="WIKI_CHECKOUT", help="also compare a local Wiki clone"
    )
    args = parser.parse_args()
    try:
        source = read(ROOT / "wiki")
        check_render(source, (ROOT / "docs/guide.html").read_text(encoding="utf-8"))
        if args.compare:
            compare(source, args.compare)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Checked {len(source) - 2} pages and the embedded commands. Wiki SHA-256 {identity(source)}")


if __name__ == "__main__":
    main()
