"""Allow only the scripts and styles shipped in a single-file Duet Lab report."""
import base64
import hashlib
import re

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


def prepare(template, *, interactive=True):
    """Hash trusted code before inserting any recording or user-supplied data."""
    styles = re.findall(r"<style>(.*?)</style>", template, re.DOTALL)
    scripts = re.findall(r"<script>(.*?)</script>", template, re.DOTALL)
    if len(styles) != 1 or len(scripts) != int(interactive) or template.count("@@HEAD@@") != 1:
        raise ValueError("Check the report template, styles and executable script count.")
    if any("@@" in part for part in styles + scripts):
        raise ValueError("Finish assembling the code before inserting report data.")
    rules = policy(scripts[0] if interactive else None, styles[0])
    head = f'<meta http-equiv="Content-Security-Policy" content="{rules}">\n{ICON_LINK}'
    return template.replace("@@HEAD@@", head)
