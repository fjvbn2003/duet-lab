"""Build a private, offline worksheet from the two reviewed Pilot tables."""

import json
import re

from duet_lab import catalog
from duet_lab.portable import prepare

from .sources import ROOT, require

HERE = ROOT / "handbook"
ROW = re.compile(r"^\| `([a-z0-9]+duet)` \| ([^|]+) \| ([^|]+) \|$")


def scenarios(pages):
    result = {}
    for lang, page in (("en", "Pilot"), ("ko", "Pilot-KO")):
        seen = set()
        for line in pages[page].splitlines():
            if not line.startswith("| `"):
                continue
            match = ROW.fullmatch(line)
            require(match is not None, f"Check the table in {page}.")
            name, event, stop = match.groups()
            require(name in catalog.FIELDS and name not in seen, f"Unexpected row in {page}.")
            for cell in (event, stop):
                require(
                    0 < len(cell) <= 160
                    and cell == cell.strip()
                    and not re.search(r"[\x00-\x1f<>`\u202a-\u202e\u2066-\u2069]", cell),
                    f"Use plain text in the {name} row of {page}.",
                )
            result.setdefault(name, {})[lang] = [event, stop]
            seen.add(name)
        require(seen == set(catalog.FIELDS), f"Cover all tools in {page}.")
    return result


def render(pages):
    def read(ext):
        return (HERE / ("pilot." + ext)).read_text(encoding="utf-8")

    data = json.dumps(scenarios(pages), ensure_ascii=True, separators=(",", ":"))
    template = read("html")
    for key, value in (("STYLE", read("css")), ("SCRIPT", read("js"))):
        token = "@@" + key + "@@"
        require(template.count(token) == 1, "Review the worksheet template.")
        template = template.replace(token, value)
    require(template.count("@@SCENARIOS@@") == 1, "Review the worksheet data block.")
    return prepare(template, portable_links=True).replace("@@SCENARIOS@@", data.replace("<", "\\u003c"))
