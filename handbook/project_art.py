"""Read-only comparison of the reviewed diagrams with 12 separate GitHub projects."""

import argparse
import re
from pathlib import Path

from duet_lab import catalog

from .sources import ROOT, SITE, require


def check(projects):
    count = 0
    projects = projects.resolve()
    for name in sorted(catalog.FIELDS):
        for lang, suffix in (("en", ""), ("ko", ".ko")):
            target = f"docs/recovery{suffix}.svg"
            repo = projects / name
            readme = repo / f"README{suffix}.md"
            image = repo / target
            for path in (readme, image):
                require(
                    path.is_file() and path.resolve() == path,
                    f"Expected a regular file at {name}/{path.relative_to(repo)}.",
                )
            master = ROOT / "docs/diagrams" / (name + suffix + ".svg")
            require(
                image.read_bytes() == master.read_bytes(),
                f"Compare {name}/{target} to {master.relative_to(ROOT)}.",
            )
            body = readme.read_text(encoding="utf-8")
            url = f"{SITE}flow.html?tool={name}&lang={lang}&step=1"
            linked = r"\[!\[[^\n\]]+\]" + re.escape(f"({target})]({url})")
            text = r"(?<!!)\[[^\[\]\n]+\]" + re.escape(f"({url})")
            require(
                len(re.findall(linked, body)) == 1
                and re.search(text, body)
                and f"]({SITE}animations/{name}{suffix}.gif)" in body,
                f"Check the linked diagram, its alternative text and text link in {name}/{readme.name}.",
            )
            count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "projects", type=Path, help="Directory containing one checkout per project name"
    )
    args = parser.parse_args()
    try:
        print(f"Checked {check(args.projects)} diagrams and their README links.")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
