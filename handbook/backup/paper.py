"""A database page and its companion receipt. The same artwork is used on paper."""

import base64
from html import escape

INK = "#152f48"
BLUE = "#154bb8"
TEAL = "#076457"
RED = "#a03721"


def number(x, y, label, size, *, ink=INK, fixed=False, weight=650, align="middle"):
    font = ' font-family="monospace"' if fixed else ""
    return (
        f'<text x="{x}" y="{y}" fill="{ink}" font-size="{size}" text-anchor="{align}"'
        f' font-weight="{weight}"{font}>{escape(str(label))}</text>'
    )


def database(rows, key):
    # The open space below the last row is intentional. It is not a missing-record marker.
    entries = "".join(
        number(126, 121 + i * 60, row, 46, fixed=True)
        for i, row in enumerate(rows)
    )
    label = number(128, 59, "orders", 27, ink="white", fixed=True)
    holes = "".join(f'<circle cx="18" cy="{y}" r="4.8"/>' for y in [63, 108, 153, 198])
    return f'''<g class="ledger" transform="translate(13 4)">
<rect x="12" y="26" width="245" height="216" fill="url(#{key})"/>
<path fill="#e9edf9" stroke="{INK}" stroke-width="2.5" d="M9 24h241v211H9z"/>
<path fill="#fffefa" stroke="{INK}" stroke-width="2.5" d="M1 15h241v211H1z"/>
<path fill="{BLUE}" d="M2 16h239v58H2z"/>{label}
<path stroke="#7893b4" stroke-width="1.5" d="M2 135h239M2 195h239M34 75v150"/>
<path stroke="{INK}" stroke-width="2" d="M2 75h239"/>
<g fill="#dadfe3" stroke="{INK}" stroke-width="2">{holes}</g>
{entries}
</g>'''


def receipt(row, title, missing, key):
    path = "M1 4H192V211" + "l-9.55 -8 -9.55 8" * 10 + "V4Z"
    if not row.receipt:
        return f'''<g class="stub" transform="translate(318 26)">
<path d="{path}" fill="none" stroke="#67787e" stroke-dasharray="9 6" stroke-width="2.5"/>
{number(96,49,title,23)}<path stroke="{RED}" stroke-width="4" d="M76 102h40"/>
{number(96,163,missing,22,ink=RED)}</g>'''
    # This is the existence of a receipt. The operator still has to choose and verify a copy.
    return f'''<g class="stub" transform="translate(318 26)">
<path d="{path}" fill="url(#{key})" transform="translate(8 9)"/>
<path d="{path}" fill="#fffefa" stroke="{INK}" stroke-width="2.5"/>
{number(96,49,title,23)}
<path d="M14 66H179M14 158H179" stroke="#557c74" stroke-dasharray="6 4" stroke-width="2"/>
<g transform="rotate(-6 96 112)" stroke="{TEAL}" fill="none">
<circle cx="96" cy="112" r="33" stroke-width="3"/>
<path d="m78 111 13 13 23-26" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>
</g>{number(96,187,".duet.json",19,ink=TEAL,fixed=True)}
</g>'''


def spread(row, num, ko):
    key = f'hatch-{num}-{"ko" if ko else "en"}'
    companion = receipt(row, '검증 기록' if ko else 'Receipt', '없음' if ko else 'Missing', key)
    # A plain text caption immediately below the image carries all of the data.
    return f'''<svg class="copy" viewBox="0 0 540 264" aria-hidden="true">
<defs><pattern id="{key}" width="7" height="7" patternUnits="userSpaceOnUse">
<path d="M-1 1L1 -1M0 7L7 0M6 8L8 6" stroke="#61717b" stroke-width="1.5"/>
</pattern></defs>
{database(row.orders, key)}
<path d="M282 132h21" stroke="#536b77" stroke-dasharray="3.5 4" stroke-width="2.5"/>
{companion}</svg>'''


def cover(row, ko):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540"
font-family="system-ui, sans-serif">
<rect width="960" height="540" fill="#e8eee6"/>
<path d="M32 73h896M32 452h896" stroke="{INK}" stroke-width="3"/>
{number(32,51,"Duet Lab   /   SQLite",26,align="start",fixed=True)}
{number(928,51,"00:36",26,align="end",fixed=True)}
<g transform="translate(84 119) scale(1.18) rotate(-6 125 126)">
<defs><pattern id="shadow" width="7" height="7" patternUnits="userSpaceOnUse">
<path d="M0 7L7 0" stroke="#566872" stroke-width="2"/>
</pattern></defs>{database(row.orders,"shadow")}</g>
<g transform="translate(214 138) scale(1.27) rotate(5 415 125)">
{receipt(row,'검증 기록' if ko else 'Receipt','없음' if ko else 'Missing','shadow')}</g>
</svg>'''
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode('ascii')
