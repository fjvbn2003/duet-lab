"""Reproduce the offline ZIP from a trusted Lab checkout and the twelve pinned Git trees."""

import argparse
import hashlib
import html
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import bundle, catalog, clients, sbom
from .arena import LabError
from .portable import ICON_LINK, prepare
from .protocol import parse_json
from .report import ROOT, atomic_output

MAX_TREE = 16 << 20
MAX_BLOB = 4 << 20
LAB = "duet-lab"

# Cross-check the two client examples and the Lab code they depend on.
# Rehearse the four files together before accepting a new set.
REVIEWED_ROUTES = {
    "duet-lab/examples/approved_route/approval.lua": (
        "567e439a2966afe48dc30358a87c5b510eb0655d84bcc94ab2ea41a03daf4318"
    ),
    "duet-lab/examples/approved_route/config.py": (
        "c9adb4f0afeab7f222d710c81455b68902aa998724debb16d13fc5998ee1460e"
    ),
    "pgduet/examples/routing/haproxy.cfg": (
        "bf5e90f19973405bd8945b9c98905381978a789c651d6bd43cbe7934fe732f56"
    ),
    "weedduet/examples/routing/haproxy.cfg": (
        "2a39301fd7fc549ccb417b46d096045c739da7b6e2aff2706f30e0b6ae626606"
    ),
}


def require(value, msg="Kit verification failed"):
    if not value:
        raise ValueError(msg)


def checked(name):
    parts = name.split("/")
    require("" not in parts and len(name.encode("utf-8")) < 240, name)
    for p in parts:
        require(
            p.casefold() not in {".", "..", ".git", ".work", "__pycache__", "node_modules", ".ds_store"},
            name,
        )
        require(p == p.strip() and p.isprintable() and not p.endswith("."), name)
        require(not re.search(r'[<>:"\\|?*]', p), name)
        require(not re.match(r"(?i)^(?:nul|prn|aux|con|com[1-9]|lpt[1-9])(?:\.|$)", p), name)
    return name


def encode(payload):
    """No compressor, timestamps, platform-dependent modes or duplicate archive paths."""
    files = {"sha256sums"}
    folders = {}
    rows = []
    for name, (mode, data) in sorted(payload.items()):
        parts = checked(name).split("/")
        canon = [unicodedata.normalize("NFC", part).casefold() for part in parts]
        for k in range(1, len(parts)):
            prefix = "/".join(canon[:k])
            raw = "/".join(parts[:k])
            require(prefix not in files and folders.setdefault(prefix, raw) == raw, name)
        path = "/".join(canon)
        require(path not in files and path not in folders, name)
        files.add(path)
        require(mode in (0o644, 0o755))
        rows.append(bundle.sha(data) + "  " + name + "\n")
    output = io.BytesIO()
    complete = dict(payload, SHA256SUMS=(0o644, "".join(rows).encode("utf-8")))
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, (mode, raw) in sorted(complete.items()):
            info = zipfile.ZipInfo("Duet/" + checked(name), date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | mode) << 16
            archive.writestr(info, raw)
    raw = output.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as result:
        require(len(result.infolist()) == len(complete))
        for name, (mode, data) in complete.items():
            info = result.getinfo("Duet/" + name)
            require(info.external_attr >> 16 == stat.S_IFREG | mode and result.read(info) == data, name)
    return raw


def git(repo, *args, stdin=b""):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", repo, *args],
        input=stdin,
        timeout=90,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )


def tree(raw, alias):
    """Validate Git's NUL-delimited index and sizes before requesting blob bytes."""
    require(raw.endswith(b"\x00"))
    items = raw.split(b"\x00")[:-1]
    require(0 < len(items) <= 4096)
    total = 0
    manifest = []
    for item in items:
        meta, path = item.split(b"\t", 1)
        mode, kind, oid, raw_size = meta.split()
        require(kind == b"blob" and mode in (b"100644", b"100755"), alias)
        require(re.fullmatch(b"[a-f0-9]{40}", oid))
        size = int(raw_size)
        total += size
        require(0 <= size <= MAX_BLOB and total <= MAX_TREE)
        name = checked(alias + "/" + path.decode("utf-8"))
        manifest.append((name, int(mode[-3:], 8), oid, size))
    return manifest


def repo_at(repo, commit, alias):
    require(re.fullmatch("[a-f0-9]{40}", commit))
    require(git(repo, "cat-file", "-t", commit) == b"commit\n")
    manifest = tree(git(repo, "ls-tree", "-rlz", commit), alias)
    objects = b"".join(oid + b"\n" for _, _, oid, _ in manifest)
    raw = io.BytesIO(git(repo, "cat-file", "--batch", stdin=objects))
    files = {}
    for name, mode, expected, size in manifest:
        oid, kind, length = raw.readline().rstrip(b"\n").split()
        require(int(length) == size and oid == expected and kind == b"blob")
        data = raw.read(size)
        require(len(data) == size and raw.read(1) == b"\n")
        # Check the Git object ID. The client payload has independent SHA-256 pins.
        require(
            hashlib.sha1(b"blob " + length + b"\x00" + data, usedforsecurity=False).hexdigest().encode()
            == oid
        )
        require(name not in files)
        files[name] = (mode, data)
    required = ("LICENSE", "README.md", "README.ko.md", "CONTRIBUTING.md", "BRANCHING.md")
    require(raw.read() == b"" and all(alias + "/" + f in files for f in required))
    return files


def fetch_tree(name, commit):
    require(name in catalog.FIELDS and re.fullmatch("[a-f0-9]{40}", commit))
    with tempfile.TemporaryDirectory(prefix="duet-source-") as repo:
        git(repo, "init", "--bare", "--quiet", "--object-format=sha1")
        git(
            repo,
            "-c",
            "fetch.fsckObjects=true",
            "fetch",
            "--quiet",
            "--no-tags",
            "--depth=1",
            "--no-recurse-submodules",
            "https://github.com/fjvbn2003/" + name + ".git",
            commit,
        )
        return repo_at(repo, commit, name)


def body(payload, name):
    return payload[LAB + "/" + name][1]


def check_routes(payload):
    """Read only the files destined for the ZIP. Do not execute a client checkout."""
    for name, digest in REVIEWED_ROUTES.items():
        entry = payload.get(name)
        require(
            entry is not None and hashlib.sha256(entry[1]).hexdigest() == digest,
            f"Missing or changed routing example: {name}. Review the approval exercise.",
        )


def check_invoice(payload):
    """The guide and the client replay describe the same two-guest run."""
    example = payload.get(LAB + "/examples/s3-invoice.json")
    replay = payload.get("s3duet/tests/ubuntu/invoice.json")
    tool = payload.get("s3duet/bin/s3duet")
    require(example and replay and tool, "Missing a file for the invoice exercise.")
    require(example[1] == replay[1], "The two copies of the invoice trial differ.")
    try:
        trial = parse_json(example[1].decode("utf-8"))
    except (LabError, UnicodeError) as exc:
        raise ValueError("Invalid invoice trial.") from exc
    require(
        isinstance(trial, dict) and trial.get("source_sha256") == bundle.sha(tool[1]),
        "Check the s3duet executable against the invoice trial.",
    )


class CaseSections(HTMLParser):
    """Match the actual section, ignoring text in styles and comments."""

    def __init__(self):
        super().__init__()
        self.ids = []

    def handle_starttag(self, name, attrs):
        self.ids.extend(value for key, value in attrs if key == "id")


def add_pages(payload, rev):
    for lang, filename in [("ko", "START.html"), ("en", "START.en.html")]:
        page = render(payload, lang, rev)
        payload[filename] = (0o644, page.encode("utf-8"))
    for dest in ("START.html", "START.en.html"):
        page = payload[dest][1].decode("utf-8")
        require(page.count(ICON_LINK) == 1, "Check the embedded icon in " + dest)
        for href in re.findall('href="([^"]+)"', page.replace(ICON_LINK, "")):
            parsed = urlparse(html.unescape(href))
            require(not parsed.scheme and not parsed.netloc)
            require(
                not parsed.path or unquote(parsed.path) in payload or parsed.path == "SHA256SUMS", href
            )
            if parsed.fragment and parsed.path.startswith(LAB + "/docs/cases/"):
                sections = CaseSections()
                sections.feed(payload[unquote(parsed.path)][1].decode("utf-8"))
                sections.close()
                require(sections.ids.count(unquote(parsed.fragment)) == 1, href)


def build(archive, checkouts, *, release):
    require(Path(git(ROOT, "rev-parse", "--show-toplevel").decode().strip()).resolve() == ROOT)
    rev = git(ROOT, "rev-parse", "HEAD").decode().strip()
    payload = repo_at(ROOT, rev, LAB)
    require(
        not git(ROOT, "status", "--porcelain", "--untracked-files=no"),
        "Build from an unmodified Git revision.",
    )
    tools = bundle.inventory(None)
    raw = bundle.read(archive, bundle.MAX_ARCHIVE)
    hashes, _ = bundle.layout(tools)
    packaged = bundle.decode(raw, hashes)
    require(
        body(payload, "examples/duet-tools.sha256") == (bundle.sha(raw) + "  duet-tools.tar\n").encode()
    )
    locks, records = clients.selection()
    for name, lock in sorted(tools.items()):
        commit = lock["commit"]
        print("Reading", name, commit, flush=True)
        if checkouts is None:
            files = fetch_tree(name, commit)
        else:
            files = repo_at(checkouts / name, commit, name)
        for path in lock["files"]:
            require(files[name + "/" + path][1] == packaged[path], name)
        require(lock == clients.driver(locks[name]))
        paths = (*lock["files"], *locks[name]["reports"])
        evidence = {path: files[name + "/" + path][1] for path in paths}
        clients.verify_tree(name, locks[name], records[name], evidence.__getitem__)
        payload.update(files)
    payload["duet-tools.tar"] = (0o644, raw)
    payload["SOURCES.txt"] = (0o644, sbom.sources(rev, tools))
    check_routes(payload)
    check_invoice(payload)
    add_pages(payload, rev)
    blob = encode(payload)
    return sbom.assets(blob, tools, rev) if release else {sbom.KIT: blob}


def kit(archive, checkouts):
    return build(archive, checkouts, release=False)[sbom.KIT]


def publish(destination, outputs):
    """Reserve a new name in a trusted local parent. Never merge into an earlier build."""
    require(set(outputs) == {sbom.KIT, sbom.TAR, *sbom.REPORTS, "SHA256SUMS"})
    require(not os.path.lexists(destination), "Choose a new release directory.")
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".duet-release-") as tmp:
        staged = Path(tmp)
        for name, data in outputs.items():
            with atomic_output(staged / name, binary=True) as stream:
                stream.write(data)
            require(bundle.read(staged / name, len(data)) == data, name)
        destination.mkdir(mode=0o700)
        os.rename(staged, destination)
        fd = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def render(payload, lang, rev):
    choices = json.loads(body(payload, "duet_lab/kit.json"))
    esc = html.escape
    ko = lang == "ko"

    def t(k, e):
        return k if ko else e

    logo = (
        body(payload, "duet_lab/comparison.html")
        .decode()
        .split('id="home">', 1)[1]
        .split("Duet Lab</a>", 1)[0]
        .strip()
    )
    require(logo.startswith("<svg") and logo.endswith("</svg>"))

    def url(name):
        p, _, fragment = name.partition("#")
        return "duet-lab/docs/" + esc(
            p + ("&" if "?" in p else "?") + "lang=" + lang + ("#" + fragment if fragment else "")
        )

    data = json.loads(body(payload, "examples/approved-copies.json"))
    require(len(data["tools"]) == 6)
    outage = data["receipts"]["b_alone"]
    after = data["receipts"]["after_b_restart"]
    counts = [outage["acknowledged"], outage["b"]["records"], after["b"]["records"]]
    require(
        counts == [12, 6, 12]
        and after["matched"]
        and outage["b"]["missing"] == 6
        and data["service_nodes"] == 2
    )
    bars = []
    for i, (title, count) in enumerate(
        zip(
            [
                t("앱에서 성공 확인", "Client confirmations"),
                t("A 중지 후 B에서 확인", "On B with A offline"),
                t("수동 복구와 재시작 후", "After recovery and restart"),
            ],
            counts,
        )
    ):
        cells = "".join("<span" + (' class="gap"' if j >= count else "") + "></span>" for j in range(12))
        bars.append(
            '<div class="labelfield"><span>'
            + esc(title)
            + "</span><b>"
            + str(count)
            + ' / 12</b></div><div class="cells'
            + (" final" if i == 2 else "")
            + '" aria-hidden="true">'
            + cells
            + "</div>"
        )
    topics = [
        (
            "index.html?engine=postgres&step=1",
            t("복제망이 끊긴 순간", "Pause a replication link"),
            t(
                "여섯 엔진에서 성공 응답과 B의 값을 비교합니다.",
                "See what A acknowledged and what B could read across six engines.",
            ),
        ),
        (
            "orders.html?case=new_id_new_order",
            t("응답을 잃은 주문 다시 넣기", "Retry an order after a timeout"),
            t(
                "요청 ID와 주문 ID를 바꾸면서 남은 재고를 확인합니다.",
                "Change the request and order IDs, then check the stock left.",
            ),
        ),
        (
            "recovery.html?engine=postgres",
            t("백업 두 개로 따로 복원하기", "Restore two backups separately"),
            t(
                "같은 주문 기록으로 서로 다른 복구 시점을 대조합니다.",
                "Check two restore points against the same four receipts.",
            ),
        ),
        (
            "manual.html?engine=valkey",
            t("쓰기 서버를 바꿔도 될까요?", "Can B take writes now?"),
            t(
                "이전 서버를 격리하고 빠진 요청을 확인하는 연습입니다.",
                "Practice isolating the old writer and checking for missing requests.",
            ),
        ),
        (
            "compare.html?tool=natsduet",
            t("지연이 0인 미러 두 개 비교하기", "Compare two mirrors reporting zero lag"),
            t(
                "NATS에서 보관 시점에 따라 어떤 메시지가 남았는지 봅니다.",
                "Find a message present in just one JetStream mirror.",
            ),
        ),
        (
            "tools.html?tool=sqliteduet&view=standby",
            t("A 없이 B의 사본 검사하기", "Check a backup with A offline"),
            t(
                "SQLite 백업을 지금 요청한 사본과 대조합니다.",
                "Check whether a SQLite snapshot answers the current request.",
            ),
        ),
    ]
    drills = "".join(
        '<a class="exercise" href="'
        + url(page)
        + '"><span class="num" aria-hidden="true">%02d</span><div><b>' % i
        + esc(title)
        + "</b><p>"
        + esc(note)
        + '</p></div><span class="arr" aria-hidden="true">→</span></a>'
        for i, (page, title, note) in enumerate(topics, 1)
    )
    paper_drills = "".join(
        "<li><b>" + esc(title) + "</b><p>" + esc(note) + "</p></li>"
        for _, title, note in topics
    )
    rows = []
    tools = json.loads(body(payload, "duet_lab/alternatives.json"))
    require(set(tools) == set(choices))
    for key, item in tools.items():
        title, alt_ko, alt_en, reason_ko, reason_en = choices[key]
        cells = (
            '<th scope="row"><a href="'
            + url("compare.html?tool=" + key)
            + '">'
            + esc(title)
            + ' <span aria-hidden="true" class="arrow">→</span></a><b class="paper">'
            + esc(title)
            + "</b><span>"
            + esc(key)
            + "</span></th>"
        )
        for label, n in [(t("기존 방식", "Alternative"), "need"), (t("Duet", "Duet"), "prefer")]:
            text = item[lang][n]
            if key == "valkeyduet" and n == "need":
                text = t(
                    "다수결을 확보할 수 있는 환경에서 자동 전환",
                    "Automatic failover when a majority is available",
                )
            if key == "pgduet" and n == "prefer":
                text = t(
                    "양방향 변경을 허용하고 충돌 이력을 검토",
                    "Accept two-way edits and inspect conflicts",
                )
            strong = '<b class="option">' + esc(t(alt_ko, alt_en)) + "</b>" if n == "need" else ""
            cells += (
                '<td><small aria-hidden="true">'
                + esc(label)
                + "</small><div>"
                + strong
                + esc(text)
                + "</div></td>"
            )
        cells += (
            '<td><small aria-hidden="true">'
            + t("제약", "Limit")
            + "</small><div>"
            + esc(t(reason_ko, reason_en))
            + "</div></td>"
        )
        rows.append("<tr>" + cells + "</tr>")
    # These case pages work from the extracted directory even with scripts disabled.
    cases = "duet-lab/docs/cases/" + t("ko/", "")
    checks = [
        (cases + "index.html", t("도구별 복구 사례 12개", "12 recovery cases")),
        (cases + "etcdduet.html#etcd-space", t("etcd가 43번을 거부한 이유", "Why etcd refused order 43")),
        (cases + "valkeyduet.html#replica-window", t("Valkey가 수락한 208번은 어디에?", "Where did Valkey save 208?")),
        (cases + "s3duet.html#saved-invoice", t("S3에서 사라진 마감 파일 찾기", "Find the missing closing file on S3")),
        (cases + "gitduet.html#saved-refs", t("Git에서 처음 승인한 금액 찾기", "Recover the first amount in Git")),
        (url("route.html"), t("주문 2번에서 3번까지", "From order 2 to order 3")),
        (url("xa.html"), t("주문 2번이 두 번 들어갔나요?", "Did order 2 go through twice?")),
        (url("reply.html"), t("169번을 다시 보내도 될까요?", "Should we send 169 again?")),
        (url("receipts.html"), t("결제 r-003 찾기", "Find payment r-003")),
        (url("shift.html"), t("교대 수첩과 인쇄용 해설", "Shift notes and printable answers")),
        (url("scans.html"), t("A에서 보낸 파일 12개", "Twelve files sent from A")),
        (url("flow.html"), t("그림으로 보는 복구 판단", "Illustrated recovery decisions")),
        (url("pilot.html"), t("두 노드 복구 훈련표", "Two-node recovery worksheet")),
        (url("guide.html"), t("위키 검색과 도구별 사례", "Search the Wiki and tool cases")),
        (
            url("guide.html#Client-rollout" + t("-KO", "")),
            t("B만 새 버전이라면?", "Only B has the new tools. What next?"),
        ),
        (
            "duet-lab/docs/" + t("deployment.ko.md", "deployment.md"),
            t("설치와 롤백", "Install and roll back"),
        ),
        ("SOURCES.txt", t("소스 커밋 13개", "13 source revisions")),
        ("SHA256SUMS", t("파일별 SHA-256", "File checksums")),
        ("duet-lab/" + t("README.ko.md", "README.md"), t("사용법 문서", "Usage guide")),
    ]
    def paper_file(path):
        # A path relative to the extracted kit works on every machine.
        parsed = urlparse(html.unescape(path))
        require(not parsed.scheme and not parsed.netloc and not parsed.path.startswith("/"))
        return esc(parsed.path + ("#" + parsed.fragment if parsed.fragment else ""))

    labels = dict(
        paperstart=t(
            "Duet 폴더에서 START.html을 열고 아래 실습 번호를 선택하세요.",
            "Open START.en.html in the Duet folder and choose an exercise by number.",
        ),
        paperdrills=paper_drills,
        paperfiles="".join(
            "<dt>" + esc(title) + "</dt><dd><code>" + paper_file(path) + "</code></dd>"
            for path, title in checks
        ),
        paperbackup=t(
            "duet-lab/docs/backup.html을 열고 43번 주문이 있는 사본을 찾아보세요.",
            "Open duet-lab/docs/backup.html and find the copy that contains order 43.",
        ),        lang=lang,
        edition=t("오프라인 실험실", "Offline edition"),
        nav=t("언어 선택", "Language"),
        logo=logo,
        altlink=t("START.en.html", "START.html"),
        alt=t("en", "ko"),
        switch=t("English", "한국어"),
        kicker=t("두 노드 복구 실험", "Two-node recovery experiment"),
        headline=t("B에는 몇 건이 남았을까요?", "What survived on B?"),
        lead=t(
            "사본 여섯 개가 모두 검증됐습니다. 그런데 A를 멈춘 뒤 앱의 성공 기록 12건을 대조하니 B에는 절반만 남아 있었습니다.",
            "All six copy checks passed. When we stopped A and checked twelve client receipts, B had only half of the writes.",
        ),
        hero=url("tools.html?tool=s3duet&view=standby#copies"),
        primary=t("누락된 6건 찾아보기", "Find the six missing writes"),
        figcaption=t("성공한 쓰기 12건", "Twelve successful writes"),
        figmeta=t("VM 2대 · 도구 6개", "2 VMs · 6 tools"),
        bars="".join(bars),
        legend=t(
            "빗금은 복사 이후에 성공한 요청 6건입니다.",
            "Hatching marks the six writes accepted after the copies.",
        ),
        investigate=t("기록으로 재현하는 장애 상황", "Explore the recorded incidents"),
        exercises=drills,
        matrix=t("기존 방식과 Duet, 언제 무엇을 쓸까요?", "When should you use Duet?"),
        hint=t(
            "엔진을 누르면 두 방식의 한계와 실험 결과가 열립니다.",
            "Select an engine for the trade-offs and evidence.",
        ),
        tool=t("프로젝트", "Project"),
        native=t("기존 방식이 유리한 요구", "Consider the alternative for"),
        duet=t("Duet이 유리한 요구", "Consider Duet for"),
        rows="".join(rows),
        caution=t("Duet의 제약", "Duet limits"),
        note=t(
            "두 서비스 노드만 사용합니다. 표에서 투표자 세 대나 자동 전환이 필요한 방식은 비교용입니다. 이전 쓰기 서버를 격리하고 누락된 요청을 확인한 뒤에만 운영자가 복구를 결정합니다.",
            "Each Duet pair has two service nodes. Alternatives that need three voters or automatic failover are shown for context. Isolate the old writer and reconcile missing requests before an operator decides how to recover.",
        ),
        heading=t("이 자료를 사용하는 방법", "Using this kit"),
        directions=t(
            "안내서와 훈련표, 브라우저 실습은 인터넷 없이 열립니다. 실제 서비스에 접속하거나 자동으로 승격하지 않습니다. 외부 참고 링크와 컨테이너 이미지 다운로드에는 인터넷이 필요합니다. 각 소스 폴더의 README와 LICENSE를 확인하세요.",
            "The guide, worksheet and browser exercises work offline. They never contact a service or promote a node. External references and image downloads require a network. Check the README and LICENSE in each source directory.",
        ),
        checks="".join('<a href="' + k + '">' + v + "</a>" for k, v in checks),
        version=rev[:10],
        foot=t(
            "실험 결과는 서비스의 복구 시간이나 무손실을 보장하지 않습니다.",
            "The trials do not establish recovery times or guarantee zero loss.",
        ),
    )
    labels.update(
        quick=t("서버 없이 주문 2건 복원하기", "Restore two orders without a server"),
        backup=url("backup.html"),
        predict=t(
            "먼저 그림으로 풀어 보세요. 세 사본 중 어느 것을 복원하면 43번이 나올까요?",
            "Try the drawings first. Which of three copies brings back order 43?",
        ),
        prompt=t(
            "Linux·macOS에서 Python 3.9 이상과 SQLite 3.31 이상을 사용하세요. 터미널에서 이 파일이 있는 Duet 폴더로 이동합니다.",
            "Use Python 3.9+ with SQLite 3.31+ on Linux or macOS. Open a terminal in the Duet directory containing this page.",
        ),
        flag=t(" --lang ko", ""),
        evidence=t(
            "‘두 노드 시험 기록 일치’와 ‘로컬 검사 통과’가 모두 나오면 다음 명령을 실행하세요. "
            "실패하면 같은 묶음의 파일과 로컬 준비 사항을 확인하세요. 서버에 접속하지 않습니다.",
            "Look for ‘Matched archived two-guest trial’ and ‘Local checks passed’ before continuing. "
            "If either is missing, check that the files come from the same kit and review the local prerequisites. "
            "No server is contacted.",
        ),
        outcome=t(
            "첫 백업에는 주문 42만 있습니다. 다시 백업해서 주문 43도 복원해 보세요. 실습이 끝나면 임시 DB를 지웁니다.",
            "The first backup restores only order 42. A new one restores order 43 as well. The demo removes its temporary databases.",
        ),
    )
    template = prepare(body(payload, "duet_lab/kit.html").decode("utf-8"), interactive=False)
    require(set(re.findall(r"@([a-z]+)@", template)) == set(labels))
    return re.sub(r"@([a-z]+)@", lambda m: labels[m[1]], template)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument(
        "--fetch", action="store_true", help="fetch exactly twelve pinned public commits without checkout"
    )
    origin.add_argument("--checkouts", type=Path, help="local parent of twelve Git repositories")
    parser.add_argument("--archive", required=True, type=Path, help="full approved duet-tools.tar")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--out", type=Path, help="fresh ZIP file")
    target.add_argument(
        "--release-dir",
        type=Path,
        help="new directory for both archives, CycloneDX reports and checksums",
    )
    args = parser.parse_args()
    try:
        require(not os.path.lexists(args.out or args.release_dir), "Choose a new output path.")
        if args.release_dir:
            outputs = build(args.archive, args.checkouts, release=True)
            publish(args.release_dir, outputs)
            print(outputs["SHA256SUMS"].decode("ascii"), end="")
        else:
            blob = kit(args.archive, args.checkouts)
            with atomic_output(args.out, binary=True) as output:
                output.write(blob)
            print(bundle.sha(blob) + "  " + args.out.name)
    except (LabError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print("Cannot build offline kit.", exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
