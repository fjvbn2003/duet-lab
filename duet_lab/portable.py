"""Allow only the scripts and styles shipped in a single-file Duet Lab report."""
import base64
import hashlib
import re
from html import escape, unescape
from pathlib import Path
from urllib.parse import urljoin

# Supplying the mark inline keeps a browser from looking up /favicon.ico.
ICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E"
    "%3Cpath d='M3 6h6C24 6 20 34 37 34M3 34h6C24 34 20 6 37 6' fill='none' "
    "stroke='%231752ce' stroke-width='6' stroke-linecap='round'/%3E%3C/svg%3E"
)
ICON_LINK = f'<link rel="icon" href="{ICON}">'


def inline_hash(text):
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def policy(js, css):
    script = f"'sha256-{inline_hash(js)}'" if js is not None else "'none'"
    return (
        f"default-src 'none'; script-src {script}; style-src 'sha256-{inline_hash(css)}'; "
        "img-src data:; object-src 'none'; base-uri 'none'; form-action 'none'; "
        "connect-src 'none'; frame-src 'none'"
    )


SITE = "https://fjvbn2003.github.io/duet-lab/"


def print_links(template, url=SITE, *, interactive=True):
    """Give static links a public destination on paper without changing offline navigation."""
    # Operate only on the opening markup of our own templates, before recordings are added.
    markup, marker, rest = template.partition("<script")
    blocks = re.split(r"(<noscript>.*?</noscript>)", markup, flags=re.DOTALL)

    def pair(match):
        attrs, label = match.groups()
        href = re.search(r' href="([^"]+)"', attrs)
        if not href or not label or href[1].startswith(("https:", "#")):
            return match[0]
        style = re.search(r' class="([^"]+)"', attrs)
        if style and style[1] in ("language", "library", "primary"):
            return match[0]
        dest = urljoin(url, unescape(href[1]))
        if not dest.startswith(SITE) or " id=" in label:
            raise ValueError("Expected a link within the guide with no nested IDs.")
        paper = f'<a{style[0] if style else ""} data-paper href="{escape(dest)}">{label}</a>'
        if interactive and not in_noscript:
            paper = f"<noscript>{paper}</noscript>"
        return match[0] + paper

    for i, block in enumerate(blocks):
        in_noscript = i % 2
        blocks[i] = re.sub(r"<a( [^>]*)>(.*?)</a>", pair, block, flags=re.DOTALL)
    return "".join(blocks) + marker + rest


def printable(js, css):
    """Keep links relative on disk and make PDF annotations independent of the local folder."""
    script = Path(__file__).with_name("print-links.js").read_text(encoding="utf-8")
    # With scripts disabled Chromium still turns a relative anchor box into a file: annotation.
    fallback = """
@media not print {
  a[data-paper] { display: none !important; }
}
@media print {
  a[href]:not([href^="https:"]):not([href^="http:"]):not([href^="#"]) { display: none; }
}
"""
    return js + "\n" + script, css + fallback


def prepare(template, *, interactive=True, portable_links=False):
    """Hash trusted code before inserting any recording or user-supplied data."""
    styles = re.findall(r"<style>(.*?)</style>", template, re.DOTALL)
    scripts = re.findall(r"<script>(.*?)</script>", template, re.DOTALL)
    if len(styles) != 1 or len(scripts) != int(interactive) or template.count("@@HEAD@@") != 1:
        raise ValueError("Check the report template, styles and executable script count.")
    if any("@@" in part for part in styles + scripts):
        raise ValueError("Finish assembling the code before inserting report data.")
    if portable_links:
        if not interactive:
            raise ValueError("Print link handling needs an interactive template.")
        template = print_links(template)
        js, css = printable(scripts[0], styles[0])
        template = template.replace(f"<style>{styles[0]}</style>", f"<style>{css}</style>")
        template = template.replace(f"<script>{scripts[0]}</script>", f"<script>{js}</script>")
        scripts, styles = [js], [css]
    rules = policy(scripts[0] if interactive else None, styles[0])
    head = f'<meta http-equiv="Content-Security-Policy" content="{rules}">\n{ICON_LINK}'
    return template.replace("@@HEAD@@", head)
