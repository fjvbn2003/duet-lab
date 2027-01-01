"""Compare a successful response with the records an operator needs.

The excerpts describe particular trials. Check the relationships used in
the drawings, then pin even the fields that only appear in the field notes.
"""

import hashlib
import json

from duet_lab.protocol import parse_json

from .sources import OWNER, ROOT, require


EXAMPLES = ROOT / "examples"
LAB = OWNER + "/duet-lab/blob/main/"
VALKEY = "bb6ae29402a186720c7d20a35a621ff26f3804902ab3477a9448849f2995164a"
GIT = "e66b6e9f3aec0f566009ed8219a074e344a091394b59cbba7a8cddd883a37645"
INVOICE = "559a8322a7476e77b94a86deda0db6ffe63a5c2e5d20c026d578fbef413e4950"


def pinned(doc, expected, name):
    canonical = json.dumps(doc, sort_keys=True, separators=(",", ":"), allow_nan=False)
    require(hashlib.sha256(canonical.encode()).hexdigest() == expected,
            f"Review {name} against the original measurements.")


def valkey_rows(doc):
    runs = doc.get("runs") if isinstance(doc, dict) else None
    # The first simultaneous startup stopped before any orders. Keep the
    # original h2 / h3 names for the two completed standalone controls.
    expected = {k + n for k in "cdfpw" for n in "1278"} | {"h2", "h3", "h7", "h8"}
    require(isinstance(runs, dict) and set(runs) == expected, "Expected 24 completed Valkey trials.")
    for key, row in runs.items():
        error = "Inconsistent Valkey trial " + key
        kind, series = key
        polling = kind in "pw"
        cut = kind in "cdfw"
        sent = 8 if polling else 300 if kind in "df" else 40
        build = {"7": "rc2", "8": "lab"}.get(series, "standalone")
        require(isinstance(row, dict) and row.get("build") == build, error)
        accepted = row.get("ok")
        require(type(accepted) is int and 0 < accepted <= sent, error)
        on_b = 0 if cut else accepted
        fields = {
            "link": "cut" if cut else "up", "min_replicas": int(kind != "d"),
            "pace_ms": 250 if polling else 50, "attempts": sent, "on_a": accepted, "on_b": on_b,
            "acknowledged": on_b if polling else None,
        }
        require(all(k in row and type(row[k]) is type(v) and row[k] == v for k, v in fields.items()), error)
        if kind == "f":
            first = row.get("first_refusal_us")
            require(type(first) is int and accepted < sent and accepted * 50000 <= first < 15000000, error)
        else:
            require(accepted == sent and row.get("first_refusal_us") is None, error)
        if polling:
            waits = row.get("wait_us")
            require(isinstance(waits, list) and len(waits) == sent
                    and all(type(w) is int and w > 0 for w in waits), error)
        else:
            require("wait_us" not in row, error)
    pinned(doc, VALKEY, "valkey-receipts.json")
    return runs


def git_trials(doc):
    trials = doc.get("trials") if isinstance(doc, dict) else None
    require(isinstance(trials, list) and len(trials) == 2, "Expected both Git object formats.")
    for fmt, row in zip(("sha1", "sha256"), trials):
        error = "Inconsistent " + fmt + " restore"
        require(isinstance(row, dict) and row.get("format") == fmt, error)
        names = ["refs/heads/main", "refs/tags/cut/43"]
        require(row.get("refused") == names, error)
        for key in ("active", "before"):
            require(isinstance(row.get(key), dict) and set(row[key]) == set(names)
                    and all(isinstance(oid, str) for oid in row[key].values()), error)
        saved = {"refs/gitduet/kept/" + k[5:] + "/" + oid[:12]: oid for k, oid in row["before"].items()}
        require(saved == row.get("saved") and not set(saved.values()) & set(row["active"].values()), error)
        active = {"active": 2, "current": "43 900"}
        require(row.get("restore") == {
            "plain": dict(active, kept=0),
            "both": dict(active, kept=2, previous="43 700", tag_kind="tag"),
        }, error)
    pinned(doc, GIT, "git-kept.json")
    return trials


def bands(t, key, row):
    """In these trials, the successful writes form an exact prefix."""
    total = row["attempts"]
    parts = []
    for label, field in [
        (t("A가 보낸 OK", "A replied OK"), "ok"),
        (t("B에서 읽은 키", "Keys on B"), "on_b"),
        (t("A의 파일 사본에서 읽은 키", "Keys in A’s file copy"), "on_a"),
    ]:
        count = row[field]
        used = 600 * count // total
        token = key + "-" + field
        dividers = ""
        if total <= 40:
            path = "".join(f"M{600 * i // total} 0v19" for i in range(1, total))
            dividers = f'<path d="{path}" stroke="white" stroke-width="2"/>'
        parts.append(f'''<div class="record-line"><span>{label}</span><strong class="record-value">{count} / {total}</strong></div>
<svg aria-hidden="true" viewBox="0 0 600 19" preserveAspectRatio="none" height="19" width="100%">
<defs><pattern id="{token}" width="14" height="14" patternUnits="userSpaceOnUse">
<path d="M-2 2L2 -2M-2 16L16 -2M12 16L16 12" stroke="#a86440" stroke-width="2"/></pattern></defs>
<rect width="600" height="19" fill="#ffe3ce"/><rect width="600" height="19" fill="url(#{token})"/>
<rect class="record-fill" width="{used}" height="19" fill="#184ba7"/>{dividers}</svg>''')
    return '<div class="record-drawing bands">' + "".join(parts) + '</div>'


def valkey(t, data):
    runs = valkey_rows(data)
    last, refused = data["detail"]["f8"]
    wait = data["detail"]["w8"][0]
    ms = f'{(wait["wait_end_us"] - wait["wait_start_us"]) / 1000:,.3f} ms'
    left, right = last["request"], refused["request"]
    first_ms = f'{refused["reply_us"] / 1000:,.3f} ms'
    header = data["engine"] + " · valkeyduet " + data["clients"]["lab"]["commit"][:8]
    title = t("208번 주문은 어디에 남았을까요?", "Where did order 208 survive?")
    lead = t("매번 빈 볼륨에 주문을 쓴 뒤 A의 컨테이너를 강제로 종료했습니다. 읽기 전용인 B와 A의 파일 사본을 대조했습니다. 세 번째 시험에서 208번을 찾아보세요.",
             "Each time we started with empty volumes, wrote orders and killed A’s container. We checked read-only B and a copy of A’s files. Look for 208 in the third run.")
    steps = [
        ("h8", t("정상 연결", "Connected"), t("40건 모두 B에 도착했습니다", "All 40 reached B"),
         t("2초 동안 요청마다 새 키를 썼습니다. A가 성공을 알린 40건 모두 B에서 같은 값으로 읽혔습니다.",
           "We used a fresh key for each write over two seconds. B returned the expected value for every write A accepted.")),
        ("c8", t("단절 2초", "2 s cut"), t("A는 40번 성공을 알렸습니다", "A still said OK 40 times"),
         t("A에서 B로 가는 패킷을 모두 차단했습니다. B에는 새 키가 하나도 없었습니다. A의 파일 사본에는 40개가 모두 있었습니다.",
           "We dropped every packet from A to B on the replication link. B had none of the new keys. A’s file copy held all 40.")),
        ("f8", t("단절 15초", "15 s cut"), t(f"{left}번은 OK, {right}번은 거부", f"OK for {left}, refusal for {right}"),
         t(f"A는 복제본의 최근 응답을 보고 쓰기를 받았습니다. 208번은 A의 파일에만 남았습니다. 단절 후 {first_ms}에 209번이 <code>NOREPLICAS</code>로 거부됐습니다.",
           f"A accepted writes based on recent replica replies. Only A’s file copy held 208. Request 209 got <code>NOREPLICAS</code> at {first_ms} after the cut.")),
        ("w8", t("복제 확인", "WAIT"), t("WAIT가 0을 반환했습니다", "WAIT returned zero"),
         t(f"매번 같은 연결에서 <code>SET</code> 직후 <code>WAIT 1 100</code>을 호출했습니다. 첫 호출에는 {ms}가 걸렸습니다. B의 수신은 확인되지 않았고, A의 파일에는 값이 남았습니다.",
           f"Each <code>SET</code> was followed by <code>WAIT 1 100</code> on the same connection. The first wait took {ms}. We got no replica acknowledgement. The value survived in A’s files.")),
    ]
    scenes = []
    for key, label, h, text in steps:
        row = runs[key]
        rate = 1000 // row["pace_ms"]
        pace = t(f"초당 {rate}건", f"{rate} writes/s")
        link = t("정상", "Connected") if row["link"] == "up" else t("단절", "Cut")
        scenes.append((label, f"{key} · {link} · {pace}", h, text, bands(t, key, row)))
    action = t("<strong>주문을 다시 보내기 전에</strong> 요청 ID로 두 사본과 주문 원장을 대조하세요. WAIT가 0을 반환해도 앞의 쓰기는 취소되지 않습니다. 대조가 끝날 때까지 재시도와 B 승격을 보류하세요.",
               "<strong>Before retrying,</strong> reconcile both copies and the order ledger by request ID. Zero acknowledgements do not undo the write. Hold retries and keep B read-only until the operator resolves the discrepancy.")
    return header, title, lead, t("연결 조건을 골라 보세요", "Choose a run"), scenes, action


def docket(t, trial, show_old):
    def slip(label, amount, commit, note, theme):
        return f'''<div class="slip {theme}"><span>{label}</span>
<strong class="record-value">{amount}</strong><code>{commit}</code>
<span><svg width="19" height="19" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round">
<path d="M3 4h9l10 10-8 8L3 11Z"/><circle cx="8" cy="9" r="1.65"/></svg>{note}</span></div>'''

    initial = t("최초 금액", "Original")
    amounts = trial["restore"]["both"]
    if show_old:
        old = amounts["previous"].split()[1]
        left = slip(initial, old, trial["before"]["refs/heads/main"][:10], "reviewed " + old, "prior")
    else:
        left = slip(initial, "—", t("참조 없음", "No ref"), t("태그 없음", "No tag"), "absent")
    right = slip(t("현재 금액", "Current"), amounts["current"].split()[1],
                 trial["active"]["refs/heads/main"][:10], "cut/43", "today")
    return f'<div class="record-drawing docket">{left}{right}</div>'


def git(t, data):
    trial = git_trials(data)[0]
    header = "Git 2.43 · gitduet " + data["commit"][:8] + t(" · 별도 버전", " · standalone")
    title = t("처음 승인한 금액도 복원됐나요?", "Can you recover the original amount?")
    lead = t("주문 43번의 금액이 700에서 900으로 바뀌었습니다. 감사팀이 찾는 건 처음 승인한 금액과 그때 쓴 태그의 주석입니다. 이 실습에는 RC2와 Lab 묶음보다 나중에 나온 개별 도구를 썼습니다.",
             "Order 43 changed from 700 to 900. An auditor asks for the original amount and its tag annotation. This exercise uses a standalone revision newer than the clients in RC2 and the Lab kit.")
    scenes = [
        (t("교체 직후", "On B"), t("B · 교체 승인 후", "B · after approval"),
         t("교체 전 태그를 B에서 읽었습니다", "B held both versions"),
         t("승인한 브랜치와 태그를 바꾸면서 이전 참조를 <code>refs/gitduet/kept/</code> 아래에 남겼습니다. B에서 <code>git gc</code>를 실행해도 주석을 읽을 수 있었습니다.",
           "The approved replacement saved the previous branch and tag under <code>refs/gitduet/kept/</code>. The annotation was still readable on B after <code>git gc</code>."),
         docket(t, trial, True)),
        (t("기본 번들만", "Active only"), "active.bundle",
         t("검사는 통과했고 700은 없었습니다", "The audit passed without 700"),
         t("기본 번들을 빈 저장소에 풀었습니다. 현재 <code>main</code>과 <code>cut/43</code>이 모두 맞아 <code>audit</code>이 성공했습니다. 이 예제의 이전 커밋은 새 이력에서 찾을 수 없습니다.",
           "We restored into an empty repository. Both <code>main</code> and <code>cut/43</code> matched, so <code>audit</code> passed. The old commit was unreachable from the new history and missing from this restore."),
         docket(t, trial, False)),
        (t("보관본 추가", "Add history"), "+ earlier.bundle",
         t("주석까지 돌아왔습니다", "The original note is back"),
         t("이전 참조로 만든 별도 Git 번들을 검증하고 보관한 이름 그대로 가져왔습니다. 이전 태그의 대상과 주석을 대조했습니다. 현재 금액은 900으로 유지됐습니다.",
           "We verified a separate Git bundle and fetched the two old refs under their saved names. The tag target and annotation matched. The current amount stayed at 900."),
         docket(t, trial, True)),
    ]
    action = t("<strong>교체 전에 전체 객체 ID를 따로 보관하세요.</strong> 그림에는 커밋 ID의 앞 10자만 표시합니다. 이전 승인 기록까지 필요하면 빈 저장소에 복원한 뒤 보관한 참조, 대상과 주석까지 대조하세요.",
               "<strong>Save the full object IDs before replacement.</strong> The drawing shows ten characters of each commit ID. If the original approval matters, restore to an empty repository and check the saved refs, target and annotation.")
    return header, title, lead, t("세 장면에서 700을 찾아보세요", "Find the original 700"), scenes, action


def invoice_rows(doc):
    """Keep the approved state fixed even when both live copies agree."""
    pinned(doc, INVOICE, "the invoice trial")
    sample = doc["result"]
    rows = sample["stages"]
    reviewed = rows[0]["standby"]
    require(doc["guests"] == 2 and doc["observer"] == "b" and sample["source_stopped"],
            "Repeat the last audit on B with A stopped.")
    for row in rows:
        closed = row["close_marker"]
        require(row["equal"] is (row["source"] == row["standby"]),
                "Recheck the two live stores.")
        require(row["saved_match"] is (closed and row["standby"] == reviewed),
                "Keep the first checkpoint throughout the trial.")
        require(row["objects"] == 1 + int(closed) and row["bytes"] == sample["size"],
                "Check the invoice length and the empty object separately.")
    require(sample["standby_only"] == dict(objects=1, bytes=sample["size"], verified=False),
            "The last audit should still flag the missing marker.")
    return rows


def invoice_drawing(t, row, reviewed):
    def copy(node, label):
        changed = " label-changed" if label != reviewed else ""
        present = row["close_marker"]
        marker = t("마감", "Closed") if present else t("마감 파일 없음", "Missing")
        icon = '<path d="m5 10 3 3 7-7"/>' if present else '<path d="m7 7 6 6m0-6-6 6"/>'
        missing = "" if present else " marker-missing"
        return f'''<div class="archive-copy">
<span class="archive-node">{node}</span>
<span class="archive-label{changed}"><svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24">
<path d="M2 2h10l10 10-10 10L2 12Z"/><circle cx="8" cy="8" r="1.8"/></svg>
<strong class="record-value">{label}</strong></span>
<span class="archive-marker{missing}"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20">
<circle cx="10" cy="10" r="8.5"/>{icon}</svg>{marker}</span></div>'''

    def outcome(command, question, ok):
        answer = t("일치", "Match") if ok else t("다름", "Mismatch")
        cls = "pass" if ok else "fail"
        return f'<div><code>{command}</code> {question}<b class="{cls}">{answer}</b></div>'

    saved = t("승인본", "Saved")
    return f'''<div class="archive-slip record-drawing">
<div class="archive-original"><svg aria-hidden="true" width="32" height="38" viewBox="0 0 32 38">
<path d="M3 2h17l9 9v25l-6-3-7 3-7-3-6 3z" fill="white"/>
<path d="M20 2v9h9" fill="#bad5ff"/><path d="M8 11h6m-6 6h16m-16 6h10"/></svg>
<span>{saved} · {reviewed} · {t("마감", "Closed")}</span></div>
{copy("A", row["source"])}{copy("B", row["standby"])}
<div class="archive-verdict">
{outcome("verify", "A ↔ B", row["equal"])}
{outcome("audit", "B ↔ " + saved, row["saved_match"])}
</div></div>'''


def invoice(t, data):
    rows = invoice_rows(data)
    header = "RustFS 1.0.7 · s3duet " + data["source_commit"][:8]
    title = t("28바이트가 그대로인데 마감 파일은 어디 갔을까요?", "Still 28 bytes. Where did the closing file go?")
    lead = t("7번 매장의 청구서 한 장과 빈 파일 <code>daily/closed</code>를 보관했습니다. 이 매장은 빈 파일을 올려 하루를 마감합니다. <code>verify</code>는 지금의 A와 B를, <code>audit</code>은 B와 처음 승인한 기록을 비교합니다.",
             "Store 7 closes its books by uploading an empty file, <code>daily/closed</code>, alongside the invoice. <code>verify</code> compares A and B now. <code>audit</code> compares B with the record we saved at closing time.")
    steps = [
        (t("마감 직후", "At close"), t("두 파일을 확인하고 기록을 남겼습니다", "We saved a record of both objects"),
         t("청구서 43번의 금액은 700입니다. 매장 번호는 본문 밖에 있습니다. 두 사본의 <code>x-amz-meta-label</code>이 모두 <code>store-7</code>입니다.",
           "Invoice 43 shows an amount of 700. The store number lives outside the body. Both copies have <code>store-7</code> in <code>x-amz-meta-label</code>.")),
        (t("B만 변경", "Change B"), t("B의 매장 번호만 바꿨습니다", "B now says store 9"),
         t("청구서 본문은 손대지 않았습니다. B의 매장 번호가 A와도, 마감 때 남긴 기록과도 다릅니다.",
           "We left the invoice body alone. The label on B disagrees with A and with the saved record.")),
        (t("A도 변경", "Change A"), t("두 사본이 똑같이 틀렸습니다", "Both copies name the wrong store"),
         t("A에도 9번 매장을 적었습니다. 두 저장소끼리 비교하면 통과합니다. 이 상태로 기준을 새로 만들면 7번 매장의 기록을 놓칩니다.",
           "We set A to store 9 as well. The live comparison passes. Taking a new checkpoint now would accept the wrong store.")),
        (t("번호 복원", "Restore labels"), t("두 곳 모두 다시 7번입니다", "Both labels are back to 7"),
         t("시험자가 양쪽 매장 번호를 복원했습니다. 마감 파일도 남아 있어 처음 보관한 기록과 일치합니다.",
           "We put the original label back on each copy. The closing file is still present, so B matches the first checkpoint again.")),
        (t("마감 파일 삭제", "Remove file"), t("사라진 파일의 크기는 0입니다", "The lost file was empty"),
         t("양쪽의 마감 파일을 지웠습니다. 청구서와 총 바이트 수는 그대로입니다. A를 멈춘 뒤 B에서 다시 검사해도 승인본과 달랐습니다.",
           "We removed the closing file on both sides. The invoice and byte count stayed the same. After we stopped A, B alone still failed the audit.")),
    ]
    scenes = []
    for row, (label, heading, text) in zip(rows, steps):
        count = row["objects"]
        objects = t(f"객체 {count}개", "1 object" if count == 1 else f"{count} objects")
        marker = t(f'B에서 확인한 {objects} · {row["bytes"]}바이트', f'On B · {objects} · {row["bytes"]} bytes')
        drawing = invoice_drawing(t, row, rows[0]["standby"])
        scenes.append((label, marker, heading, text, drawing))
    action = t("<strong>마감 기록은 따로 보관하세요.</strong> 승인본과 다르거나 <code>x-amz-missing-meta</code>에 누락 건수가 표시되면 멈추세요. 운영자가 마감 대장과 대조할 때까지 B로 쓰기를 넘기지 마세요.",
               "<strong>Keep the original checkpoint separately.</strong> If the audit fails or the response reports omitted metadata (<code>x-amz-missing-meta</code>), keep writes off B until the operator checks the closing ledger.")
    return header, title, lead, t("바이트 수와 파일 수를 비교해 보세요", "Watch the object count and the byte total"), scenes, action


def render(name, lang):
    def t(ko, en):
        return ko if lang == "ko" else en

    anchor, filename, describe = {
        "s3duet": ("saved-invoice", "s3-invoice.json", invoice),
        "gitduet": ("saved-refs", "git-kept.json", git),
        "valkeyduet": ("replica-window", "valkey-receipts.json", valkey),
    }[name]
    data = parse_json((EXAMPLES / filename).read_text(encoding="utf-8"))
    header, title, lead, legend, scenes, action = describe(t, data)
    options, articles = [], []
    for i, (label, marker, heading, text, drawing) in enumerate(scenes, 1):
        selected = " checked" if i == 1 else ""
        options.append(f'''<input id="run-{i}" type="radio" name="record-step" aria-controls="trial-{i}"{selected}>
<label for="run-{i}"><span aria-hidden="true">{i:02d}</span> {label}</label>''')
        articles.append(f'''<article class="record-scene trial-{i}" id="trial-{i}" aria-labelledby="run-title-{i}">
<div><p class="record-marker">{marker}</p><h3 id="run-title-{i}">{heading}</h3><p>{text}</p></div>{drawing}</article>''')
    method = LAB + "docs/validation" + t(".ko", "") + ".md#" + anchor
    body = f'''<section class="records" id="{anchor}" aria-labelledby="record-title">
<p class="record-marker">{header}</p><h2 id="record-title">{title}</h2>
<p class="record-lead">{lead}</p>
<fieldset><legend>{legend}</legend>
<div class="record-picker">{"".join(options)}{"".join(articles)}</div></fieldset>
<p class="record-action">{action}</p>
<p class="record-links"><a href="{method}">{t("시험 방법과 한계", "Method and limits")}</a> ·
<a href="{LAB}examples/{filename}">{t("실험 기록", "Trial records")} (JSON)</a></p>
</section>'''
    return anchor, title, body
