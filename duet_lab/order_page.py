"""Build a self-contained retry demonstration from three checked PostgreSQL recordings."""

import argparse
import json
import sys

from .arena import LabError
from .portable import prepare
from .recovery_view import exact
from .report import ROOT, publish, read_recording
from .reservations import validate

PAGE = ROOT / "docs/orders.html"


def html():
    observed = []
    for suffix in ("", ".linux", ".guests"):
        data = read_recording(ROOT / "examples" / f"reservations{suffix}.json")
        validate(data)
        observed.append(
            dict(
                before=data["interrupted"]["before"]["b"],
                budget=data["interrupted"]["budget_ms"],
                final=data["final"]["a"],
                transactions=data["transactions"],
                requests=data["requests"],
            )
        )
    if any(not exact(covered, observed[0]) for covered in observed[1:]):
        raise LabError("Reservations disagree across the three recordings.")
    template = (ROOT / "duet_lab/orders.html").read_text(encoding="utf-8")
    for marker in ("@@GUIDE_CSS@@", "@@OBSERVATIONS@@"):
        if template.count(marker) != 1:
            raise LabError("Missing or repeated order template marker.")
    css = (ROOT / "duet_lab/guide.css").read_text(encoding="utf-8")
    page = prepare(template.replace("@@GUIDE_CSS@@", css), portable_links=True)
    data = json.dumps(observed[0], ensure_ascii=False).replace("<", "\\u003c")
    return page.replace("@@OBSERVATIONS@@", data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--build", action="store_true", help="replace docs/orders.html from the checked observations"
    )
    args = parser.parse_args()
    result = html()
    if args.build:
        publish(PAGE, result, replace=True, mode=0o644)
    elif not PAGE.is_file() or PAGE.read_text(encoding="utf-8") != result:
        raise LabError("Review the reservation results and regenerate orders.html with --build.")
    print("Checked five reservation scenarios against three PostgreSQL recordings.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, LabError, ValueError) as error:
        sys.exit(str(error))
