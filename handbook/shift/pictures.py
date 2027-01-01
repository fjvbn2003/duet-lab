"""Inline, printable SVG diagrams. Rendering reads only the selected trial records."""

from html import escape

INK = "#163b36"
GREEN = "#006752"
MINT = "#c7e6d6"
PALE = "#eef4ec"
MUTED = "#4d655a"
RUST = "#a93816"
PEACH = "#ffdfca"
GOLD = "#ffda7b"
WHITE = "#fffef8"
EDGE = "#86a59a"
SHEET = "#eff2e9"


def box(x, y, w, h, bg, stroke="none", r=3, width=1.6, add=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" stroke="{stroke}" fill="{bg}" stroke-width="{width}" {add}/>'


def txt(x, y, s, z=18, c=INK, a="middle", w=600, m=False, extra=""):
    return f'<text x="{x}" y="{y}" text-anchor="{a}" font-size="{z}" font-weight="{w}" fill="{c}" class="{"fixed" if m else "label"}" {extra}>{escape(str(s))}</text>'


def path(d, c=INK, width=1.75, bg="none", extra=""):
    return f'<path d="{d}" fill="{bg}" stroke="{c}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'


def circ(x, y, r, bg, stroke="none", w=1.5):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{bg}" stroke="{stroke}" stroke-width="{w}"/>'


def group(s, anim="rise", delay=0):
    return f'<g class="{anim} d{delay // 10}">' + s + "</g>"


def rule(x, y, x2, y2, c=EDGE, w=1.6, dash=False):
    return path(f"M{x} {y}L{x2} {y2}", c, w, extra='stroke-dasharray="5 5"' if dash else "")


def choose(ko):
    return lambda a, b: a if ko else b


def shelf(x, target, new, ko, record):
    t = choose(ko)
    b = GREEN if new else INK
    source = record["tools_tar_sha256"]["candidate" if new else "RC2"][:8]
    s = box(x + 6, 70, 198, 192, "#d7e1d7", r=8)
    s += path(f"M{x + 1} 76l21 -31h154l21 31", INK, 2, "#dce7dd")
    for row in range(4):
        a = x + 45
        s += rule(a - row * 2, 54 + row * 4, x + 106 + row * 2, 54 + row * 4, EDGE, 1.8)
    s += box(x, 74, 198, 179, WHITE, INK, 8, 2.3)
    s += box(x + 13, 86, 172, 39, PALE, INK, 3, 1.6)
    for i in range(10):
        s += rule(x + 26 + 7 * i, 99, x + 26 + 7 * i, 112, MUTED, 2.7)
    for i in range(3):
        s += circ(x + 140 + i * 15, 106, 3.3, (GREEN, MINT, GOLD)[i], INK, 1)
    s += box(x + 13, 136, 172, 67, b, INK, 3)
    s += txt(x + 99, 160, t("새 도구", "New tools") if new else "RC2", 21, WHITE, w=750)
    s += txt(x + 99, 190, source, 19, "#e6f3d9", m=True)
    s += bolt(x + 19, 228) + bolt(x + 179, 228)
    s += txt(x + 99, 234, "pgduet 0.1.0", 16.6, INK, w=650, m=True)
    s += box(x + 13, 253, 25, 8, INK) + box(x + 160, 253, 25, 8, INK)
    s += path(f"M{x + 61} 269h76v41l-5 4h-71z", INK, 1.6, GOLD if new else WHITE)
    s += txt(x + 99, 299, t("서버 ", "Host ") + target, 18, INK, w=750)
    s += rule(x + 65, 273, x + 133, 273, MUTED, 1.4, True)
    return s


def bolt(x, y):
    return circ(x, y, 5, PALE, MUTED) + rule(x - 2, y + 2, x + 2, y - 2, MUTED)


def version(ko, revealed, record):
    t = choose(ko)
    if not revealed:
        return (
            shelf(46, "A", False, ko, record)
            + shelf(296, "B", True, ko, record)
            + rule(270, 44, 270, 321, EDGE, 1.4, True)
        )
    s = (
        txt(50, 35, record["date_kst"][5:].replace("-", "/") + " · KST", 17, MUTED, "start", 650, True)
        + txt(292, 35, "A", 19)
        + txt(435, 35, "B", 19)
    )
    for i, (stamp, a, b) in enumerate(record["selected_kst"]):
        y = 52 + 58 * i
        diff = i in (1, 3)
        r = box(27, y, 485, 47, GOLD if diff else WHITE, INK if diff else EDGE, 4, 1.65 if diff else 1.1)
        r += txt(50, y + 30, stamp, 19, INK, "start", 700, True) + rule(194, y + 7, 194, y + 40, EDGE, 1)
        for x, c in [(292, a), (435, b)]:
            n = c == "candidate"
            r += box(x - 60, y + 6, 120, 35, GREEN if n else (WHITE if diff else SHEET), r=2)
            r += txt(x, y + 30, t("새 도구", "New tools") if n else c, 17.5, WHITE if n else INK, w=700)
        s += group(r, "rise", i * 100)
    return s


def orders(ko, revealed, record):
    t = choose(ko)
    if not revealed:
        s = txt(142, 40, t("앱에서 확인", "Accepted"), 18) + txt(
            394, 40, t("B에서 복원", "Restored on B"), 18
        )
        for x in (37, 288):
            s += box(x + 6, 66, 213, 224, "#d3dfd4", r=4)
            s += box(x, 59, 213, 224, WHITE, INK, 4, 1.8)
            s += rule(x + 18, 93, x + 195, 93, EDGE, 1.4, True)
            for i in range(3):
                s += circ(x + 26 + 14 * i, 77, 3.5, (GOLD, MINT, EDGE)[i], INK, 1)
            for row in (0, 1):
                y = 116 + 79 * row
                missing = x > 100 and row
                s += box(
                    x + 16,
                    y,
                    181,
                    63,
                    PALE if not missing else "#fff6ee",
                    RUST if missing else GREEN,
                    3,
                    1.7,
                    'stroke-dasharray="6 4"' if missing else "",
                )
                s += txt(
                    x + 106,
                    y + 41,
                    "?" if missing else "#" + str(record["acknowledged"][row]),
                    29,
                    RUST if missing else INK,
                    m=True,
                )
        return (
            s
            + txt(394, 321, "integrity   ok", 19, GREEN, m=True)
            + txt(142, 321, t("주문 2건", "2 orders"), 18, MUTED)
        )
    s = rule(66, 40, 66, 304, GREEN, 3)
    for i, lab in enumerate(
        (
            t("주문 42번 도착", "Order 42 arrives"),
            t("첫 백업", "Backup 1"),
            t("주문 43번 도착", "Order 43 arrives"),
            t("둘째 백업", "Backup 2"),
        )
    ):
        y = 53 + i * 80
        c = RUST if i == 2 else GREEN
        row = circ(66, y, 17, GOLD if i == 2 else WHITE, c, 2) + txt(
            66, y + 6, i + 1, 17, INK, w=750, m=True
        )
        row += txt(102, y + 7, lab, 20, c, "start", 700)
        if i % 2:
            row += box(243, y - 31, 274, 62, WHITE, INK, 4, 1.7)
            row += txt(
                263,
                y + 7,
                "  ".join("#" + str(v) for v in record["restored"][i // 2]),
                21,
                INK,
                "start",
                700,
                True,
            )
            row += box(433, y - 18, 65, 36, MINT, r=3) + txt(465, y + 7, "ok", 20, GREEN, w=700, m=True)
        s += group(row, "rise", i * 105)
    return s


def route(ko, revealed, record):
    t = choose(ko)
    s = box(25, 120, 106, 84, WHITE, INK, 4, 2) + box(38, 133, 80, 57, PALE, INK, 2, 1.6)
    s += path("M20 204h116l-7 8H27Z", INK, 2, WHITE) + txt(78, 168, t("앱", "App"), 20)
    s += rule(132, 163, 196, 163, INK, 3) + path("M184 155l12 8-12 8", INK, 2.7)
    s += box(200, 115, 142, 97, WHITE, INK, 5, 2) + txt(271, 147, "HAProxy", 19)
    s += box(215, 158, 112, 38, PEACH, r=3) + txt(271, 184, "HELD", 21, RUST, "middle", 700, True)
    s += rule(342, 163, 408, 163, EDGE, 2, True)
    s += circ(377, 163, 16, WHITE, RUST, 2) + path("M370 156l14 14m0 -14l-14 14", RUST, 3)
    s += box(411, 109, 102, 109, WHITE, INK, 4, 2) + txt(462, 156, "A", 35)
    s += txt(462, 185, t("응답함", "Healthy"), 16, GREEN)
    s += rule(423, 198, 501, 198, EDGE, 2)
    if revealed:
        s += group(
            path("M78 120V68H462V104", GREEN, 3.8, extra='class="trace"')
            + path("M453 95l9 10 9 -10", GREEN, 3),
            "fade",
        )
        s += group(
            box(115, 21, 307, 45, MINT, GREEN, 5, 1.4)
            + txt(269, 51, "INSERT + ROLLBACK", 20, GREEN, m=True),
            "rise",
            370,
        )
    else:
        s += txt(270, 65, t("A 재시작 직후", "Just after A restarted"), 21, INK)
    for i in range(record[0]["connections_closed"]):
        x = 37 + i * 13.7
        s += group(box(x, 251, 7.4, 22, RUST, r=1), "fade", i * 12)
    s += txt(270, 311, t("프록시 경유 35회 중 35회 차단", "Via HAProxy · 35 of 35 closed"), 18, RUST)
    return s


def files(ko, revealed, record):
    t = choose(ko)
    missing = record["a_get_404_for_b"]
    s = ""
    for i in range(record["expected"] // 2):
        x, y = 22 + (i % 10) * 50, 36 + (i // 10) * 52
        state = (2 if i + 1 in missing else 1) if (revealed or i + 1 == 32) else 0
        c = (MUTED, GREEN, RUST)[state]
        b = (WHITE, MINT, PEACH)[state]
        cell = path(f"M{x} {y}h32l10 10v31h-42z", c if state else EDGE, 1.4, b)
        cell += path(f"M{x + 32} {y}v10h10", c if state else EDGE, 1.15)
        if state == 2:
            cell += path(f"M{x + 4} {y + 4}l6 6m0 -6l-6 6", RUST, 2.1)
        if state == 1:
            cell += path(f"M{x + 4} {y + 6}l3 3 5 -6", GREEN, 1.9)
        cell += txt(x + 21, y + 30, str(i + 1).rjust(2, "0"), 17.7, c, w=680 if state else 500, m=True)
        if i + 1 == 32:
            cell += box(x - 3, y - 3, 48, 47, "none", INK, 3, 2.4)
        s += group(cell, "rise" if revealed else "still", i * 10)
    if revealed:
        s += txt(142, 327, t("읽음 31개", "31 found"), 19, GREEN) + txt(
            401, 327, t("404 응답 19개", "19 returned 404"), 19, RUST
        )
    else:
        s += txt(270, 327, t("32번 확인  ·  나머지는 미확인", "File 32 read  ·  49 unchecked"), 18, INK)
    return s


def receipts(ko, revealed, record):
    t = choose(ko)
    if not revealed:
        s = txt(110, 44, t("번호", "ID"), 18, MUTED) + txt(260, 44, "A", 21) + txt(413, 44, "B", 21)
        for j, i in enumerate((1, 2, 4, 5)):
            y = 61 + j * 70
            s += box(35, y, 470, 58, WHITE, EDGE, 3, 1.3) + txt(
                110, y + 36, "r-00" + str(i), 20, INK, m=True
            )
            for x in (260, 413):
                changed = i == 4 and x == 413
                empty = i == 5 and x == 413
                a = "—" if empty else "other" if changed else "unknown" if i == 5 else "charge-" + str(i)
                s += box(x - 66, y + 8, 132, 42, (PEACH if i >= 4 else PALE), r=2)
                s += txt(x, y + 35, a, 18, RUST if i >= 4 else GREEN, m=True)
        return s
    row = record["rows"][0]
    s = rule(203, 170, 249, 170, INK, 2) + path("M249 83V266M249 83h45M249 266h45", INK, 2)
    s += path("M285 76l9 7-9 7m0 169l9 7-9 7", INK, 2)
    s += rule(398, 121, 398, 227, GREEN, 2)
    for lab, yy in (("A", 47), ("B", 227)):
        s += box(299, yy, 203, 73, WHITE, INK, 4, 1.8) + txt(329, yy + 44, lab, 21, INK)
        s += box(350, yy + 17, 140, 40, PEACH, RUST, 2, 1.4, 'stroke-dasharray="5 4"')
        s += txt(420, yy + 43, row[2], 19, RUST, m=True)
    s += group(
        box(298, 145, 204, 58, MINT, GREEN, 3, 1.5)
        + txt(400, 181, "A vs B  " + row[4], 19, GREEN, m=True),
        "rise",
        310,
    )
    card = path("M34 58H205V272" + "l-9 8 -10 -8" * 9 + "Z", INK, 1.7, "#ffecb1")
    card += txt(119, 99, t("고객 영수증", "Receipt"), 20) + rule(51, 117, 187, 117, MUTED, 1.4, True)
    card += txt(119, 157, row[0], 25, INK, w=750, m=True) + txt(119, 187, "charge-3", 18, INK, m=True)
    card += rule(51, 207, 187, 207, MUTED, 1.4, True) + txt(119, 245, row[1], 21, GREEN, m=True)
    return s + group(card, "rise")


def draw(ko, idx, revealed, record):
    s = (version, orders, route, files, receipts)[idx](ko, revealed, record)
    return (
        '<svg aria-hidden="true" focusable="false" viewBox="0 0 540 356" xmlns="http://www.w3.org/2000/svg">'
        + s
        + "</svg>"
    )
