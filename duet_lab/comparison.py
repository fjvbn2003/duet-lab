"""Build the two-language choice guide and its offline interactive companion."""

import argparse
import hashlib
import json
import re
import sys
from urllib.parse import urlsplit

from . import catalog, controls
from .arena import LabError
from .portable import prepare
from .protocol import parse_json
from .report import ROOT, publish, read_recording
from .sources import fetch, read_pins

SOURCE = ROOT / "duet_lab" / "alternatives.json"
GUIDE = ROOT / "docs" / "compare"
SITE = "https://fjvbn2003.github.io/duet-lab/"
GITHUB = "https://github.com/fjvbn2003/"
CONTROL = GITHUB + "duet-lab/blob/main/examples/controls.json"
FIELDS = {"question", "need", "prefer", "native", "fit", "cost", "outcome", "existing_step", "duet_step"}
# Reviewed links are restricted to the correct project. Local controls
# are included in the same checkout as the generated pages.
EVIDENCE = {
    "pgduet": (
        "paired",
        "test/results/paired-benchmark.md",
        {"www.postgresql.org", "patroni.readthedocs.io"},
    ),
    "mariaduet": ("paired", "test/results/replication-modes.md", {"mariadb.com"}),
    "valkeyduet": ("paired", "test/results/acknowledgements.md", {"valkey.io"}),
    "weedduet": ("paired", "test/results/conflict-repair.md", {"github.com/seaweedfs/seaweedfs"}),
    "clickduet": ("paired", "test/results/verify-scope.md", {"clickhouse.com"}),
    "etcdduet": ("paired", "test/results/quorum.md", {"etcd.io"}),
    "sqliteduet": ("paired", "controls.json", {"www.sqlite.org", "litestream.io"}),
    "gitduet": ("paired", "controls.json", {"git-scm.com"}),
    "couchduet": ("paired", "tests/replicator.json", {"docs.couchdb.org"}),
    "natsduet": ("paired", "tests/mirror.json", {"docs.nats.io"}),
    "s3duet": ("paired", "tests/rclone.json", {"docs.aws.amazon.com", "rclone.org"}),
    "ociduet": (
        "paired",
        "tests/skopeo.json",
        {"github.com/containers/skopeo", "github.com/opencontainers/image-spec", "oras.land"},
    ),
}


RAW = {
    "pgduet": {"ordered-benchmark.json"},
    "mariaduet": {"replication-modes.json", "galera.json"},
    "valkeyduet": {"acknowledgements.json", "roles.json"},
    "weedduet": {"conflict-repair.json", "volumes.json", "restore-missing.json"},
    "clickduet": {"insert-receipts.json", "keeper-votes.json"},
    "etcdduet": {"quorum.json"},
}


def require(condition):
    if not condition:
        raise LabError("Check the comparison inventory, sources and both translations.")


def readable(text):
    return (
        isinstance(text, str)
        and 0 < len(text) <= 720
        and text == text.strip()
        and text.isprintable()
        and not re.search(r"[][<>|`\\]", text)
    )


def check_table(table):
    """Validate the dimensions, row labels and cells before either rendering."""
    require(isinstance(table, list) and 3 <= len(table) <= 7)
    require(isinstance(table[0], list) and len(table[0]) in (3, 4))
    width = len(table[0])
    for row in table:
        require(isinstance(row, list) and len(row) == width)
        require(all(readable(cell) and len(cell) <= 54 for cell in row))
    require(len(set(table[0])) == width)
    require(len({row[0] for row in table[1:]}) == len(table) - 1)
    return len(table), width


def measurements(table):
    """Keep numeric fields in order within each translated cell, including IDs and signs."""
    return [[re.findall(r"[+−-]?\d+(?:,\d{3})*(?:\.\d+)?%?", cell) for cell in row] for row in table]


def markdown_table(rows):
    header = ["---"] * len(rows[0])
    return ["| " + " | ".join(row) + " |" for row in (rows[0], header, *rows[1:])]


def commit_tables(revision):
    from .postgres_control import check_recording, outcomes

    pin = read_pins(ROOT / "engines.lock.json")["postgres"]
    require(pin["commit"] == revision)
    rows = []
    for suffix in ("", ".linux", ".guests"):
        recording = read_recording(ROOT / "examples" / ("postgres" + suffix + ".json"))
        check_recording(recording, pin, guests=suffix == ".guests")
        require(recording["schema"] == 3)
        rows.append(outcomes(recording))
    require(rows[0] == rows[1] == rows[2])
    tables = {}
    for lang in ("en", "ko"):
        ko = lang == "ko"
        labels = {
            "async": "기본 비동기" if ko else "Async streaming",
            "remote_apply": "동기 remote_apply" if ko else "Sync remote_apply",
            "local_override": "동기 + 거래별 local" if ko else "Sync + local override",
            "pgduet": "pgduet",
            "cancel_wait": "동기 대기 취소" if ko else "Sync wait cancelled",
            "statement_timeout": "동기 + 쿼리 제한 5초" if ko else "Sync + 5 s statement limit",
        }
        table = [
            ["조건", "클라이언트 응답", "직후 B 읽기"]
            if ko
            else ["Condition", "Client response", "First read on B"]
        ]
        for policy in rows[0]:
            when = {
                "after_heal": "재연결 후" if ko else "After reconnect",
                "during_cut": "단절 중" if ko else "During cut",
                "warning_during_cut": "단절 중 종료 0과 경고" if ko else "Exit 0 with warning during cut",
            }[policy["ack"]]
            table.append([labels[policy["mode"]], when, policy["first_read_b"]])
        check_table(table)
        tables[lang] = table
    return tables


def confirmation_tables(trials):
    from .confirmations import FILES, validate

    runs = [read_recording(path) for path in FILES]
    for record in runs:
        validate(record)
        for engine, name in (("mariadb", "mariaduet"), ("valkey", "valkeyduet")):
            trial = trials[name]
            require(record[engine]["commit"] == trial["commit"])
            require(record[engine]["sha256"] == trial["source_sha256"])
    require([record["hosts"] for record in runs] == [1, 1, 2])
    steps = runs[-1]["mariadb"]["steps"]
    vk = runs[-1]["valkey"]
    result = {"mariaduet": {}, "valkeyduet": {}}
    for lang in ("ko", "en"):
        ko = lang == "ko"
        labels = (
            ["v1 정상", "v2 반영 정지", "v3 단절", "v4 단절 지속", "재연결"]
            if ko
            else ["v1 baseline", "v2 paused apply", "v3 link cut", "v4 still cut", "Reconnected"]
        )
        table = [
            ["상태", "반동기", "GTID 대기", "B 최신 행"]
            if ko
            else ["Step", "Semi-sync", "GTID wait", "Last on B"]
        ]
        for label, index in zip(labels, (0, 1, 3, 4, 5)):
            row = steps[index]
            table.append([label, row["status"], str(row["wait"]), row["b"][-1]])
        check_table(table)
        result["mariaduet"][lang] = dict(
            title="반동기 복제에서 B가 수신한 행을 바로 읽을 수 있을까요?"
            if ko
            else "Can B read a row as soon as it acknowledges receipt?",
            note=(
                "A에서만 썼습니다. B에서 반영만 멈추니 v2의 수신 확인은 왔지만 조회 결과는 v1이었습니다. 반영을 재개한 뒤 연결까지 끊자 A는 2초 제한을 넘겨 비동기로 바뀌었습니다. GTID 대기의 -1은 시간 초과, 0은 지정한 위치에 도달했다는 뜻입니다."
                if ko
                else "We wrote only to A. With replay paused on B, A received a relay acknowledgement for v2 but B still read v1. We resumed replay and cut the link. A switched to asynchronous delivery after a two-second timeout. A GTID wait of -1 means timeout and 0 means B reached the position."
            ),
            table=table,
        )
        labels = (
            ["양쪽 AOF", "단절", "복구 후", "B는 RDB"]
            if ko
            else ["Both AOF", "Link cut", "Recovered", "B on RDB"]
        )
        table = [
            ["조건", "WAIT", "WAITAOF A / B", "B 조회"]
            if ko
            else ["Setup", "WAIT", "WAITAOF A / B", "Read on B"]
        ]
        for label, row in zip(labels, [*vk["aof"], vk["rdb"]]):
            table.append(
                [
                    label,
                    str(row["wait"]),
                    " / ".join(map(str, row["fsync"])),
                    row["b"] or ("없음" if ko else "Absent"),
                ]
            )
        check_table(table)
        result["valkeyduet"][lang] = dict(
            title="B에서 읽은 값이 AOF에도 기록됐을까요?"
            if ko
            else "Can B read a value without an AOF confirmation?",
            note=(
                "같은 연결에서 SET, WAIT, WAITAOF를 순서대로 실행했습니다. 별도 실험에서 B만 RDB로 설정하자 WAIT는 1을 반환했고 B에서도 값을 읽었습니다. WAITAOF가 확인한 AOF 동기화는 A 한 대뿐이었습니다."
                if ko
                else "We ran SET, WAIT and WAITAOF on the same connection. On a fresh pair with B using RDB snapshots only, WAIT returned 1 and we could read the value on B. Only A confirmed an AOF sync."
            ),
            table=table,
        )
    return result


def mirror_tables(trial):
    from .nats_control import RECORDINGS, validate

    runs = [read_recording(path) for path in RECORDINGS]
    for record in runs:
        validate(record)
        for key in ("commit", "source_sha256"):
            require(record[key] == trial[key])
    require([record["hosts"] for record in runs] == [1, 1, 2])

    def stream(label, key):
        lag = runs[-1]["mirror_lag"].get(key, "—")
        return [label, str(lag), ", ".join(str(seq) for seq in runs[-1][key])]

    tables = {}
    for lang in ("ko", "en"):
        ko = lang == "ko"
        table = [
            ["스트림", "미러 지연", "읽은 순번"] if ko else ["Stream", "Mirror lag", "Sequences read"],
            stream("A 원본" if ko else "A source", "source"),
            stream("B 기존 미러" if ko else "B existing mirror", "existing"),
            stream("B 새 미러" if ko else "B new mirror", "new"),
            stream("B natsduet", "reviewed"),
        ]
        check_table(table)
        tables[lang] = table
    return tables


def history_tables(revision):
    from .sqlite_control import validate

    snapshots = [read_recording(ROOT / "examples" / p) for p in ("sqlite.json", "sqlite.linux.json")]
    for sample in snapshots:
        validate(sample)
        require(sample["source"]["commit"] == revision)
        require(sample["runtime"]["litestream"] == "0.5.20")

    def ids(field):
        return ", ".join(str(v) for v in snapshots[0][field])

    tables = {}
    for lang in ("ko", "en"):
        ko = lang == "ko"
        table = [
            ["복원 지점", "도구", "확인한 주문"] if ko else ["Restore point", "Tool", "Order IDs"],
            ["첫 백업" if ko else "First request", "sqliteduet", ids("first_snapshot")],
            ["둘째 백업" if ko else "Second request", "sqliteduet", ids("second_snapshot")],
            ["삭제 직전" if ko else "Before deletion", "Litestream", ids("intermediate")],
            ["최신" if ko else "Latest", "Litestream", ids("latest")],
        ]
        check_table(table)
        tables[lang] = table
    return tables


def filer_tables(revision):
    from .seaweed_control import check_recording

    pin = read_pins(ROOT / "engines.lock.json")["seaweedfs"]
    require(pin["commit"] == revision)
    pair = [read_recording(ROOT / "examples" / p) for p in ("seaweed.json", "seaweed.linux.json")]
    for recording in pair:
        check_recording(recording, pin)
    # The table represents both readings in both recordings. If they differ,
    # publish the individual observations instead of silently choosing one.
    for a, b in zip(pair[0]["runs"], pair[1]["runs"]):
        require(all(s["b"] == a["samples"][0]["b"] for s in a["samples"] + b["samples"]))
    tables = {}
    for lang in ("en", "ko"):
        ko = lang == "ko"
        labels = {
            "live": "계속 실행" if ko else "Kept running",
            "early": "초기 강제 종료" if ko else "Killed early",
            "partial": "중간 강제 종료" if ko else "Killed midway",
            "late": "후기 강제 종료" if ko else "Killed late",
        }
        table = [
            ["A의 상태", "로그의 ID", "B 본문", "누락"]
            if ko
            else ["Filer A", "Log IDs", "B reads", "Missing"]
        ]
        for run in pair[0]["runs"]:
            sample = run["samples"][-1]
            table.append(
                [
                    labels[run["mode"]],
                    str(len(run["logged"])),
                    str(len(sample["b"])),
                    str(sample["only_a"]),
                ]
            )
        check_table(table)
        tables[lang] = table
    return tables


def receipt_tables(trials):
    from . import attempts

    records = []
    for filename in ("attempts.json", "attempts.linux.json"):
        recording = read_recording(ROOT / "examples" / filename)
        attempts.validate(recording, replay=False)
        records.append(recording["pairs"])
    tables = {}
    for i, engine in enumerate(attempts.CASES):
        name = "valkeyduet" if engine == "valkey" else "clickduet"
        tables[name] = {}
        for lang in ("en", "ko"):
            ko = lang == "ko"
            table = [
                ["관찰 시점", "응답", "A 요청", "B 요청"]
                if ko
                else ["Observation", "Reply", "IDs on A", "IDs on B"]
            ]
            for system, recording in zip(("macOS", "Ubuntu"), records):
                pair = recording[i]
                require(pair["source"] == trials[name]["commit"])
                response = "319" if engine == "clickhouse" else pair["response"]
                for sample, when, outcome in [
                    (pair["samples"][1], "단절" if ko else "cut", response),
                    (pair["samples"][3], "복구" if ko else "healed", "재시도 없음" if ko else "No retry"),
                ]:
                    table.append(
                        [
                            system + " · " + when,
                            outcome,
                            *[", ".join(v[1:] for v in sample[k]) for k in ("a", "b")],
                        ]
                    )
            check_table(table)
            tables[name][lang] = table
    return tables


def compile_rows(data, trials):
    """Treat citations as links only. Network activity is never part of rendering."""
    catalog.validate(trials)
    require(isinstance(data, dict) and set(data) == set(catalog.FIELDS))
    entries = {}
    try:
        for name, row in data.items():
            require(
                set(row)
                == {
                    "records",
                    "engine",
                    "alternative",
                    "document",
                    "sha256",
                    "kind",
                    "sources",
                    "en",
                    "ko",
                }
            )
            require(all(readable(row[k]) for k in ("engine", "alternative")))
            records = row["records"]
            require(isinstance(records, dict) and set(records) == RAW.get(name, set()))
            require(all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in records.values()))
            kind, document, domains = EVIDENCE[name]
            require((row["kind"], row["document"]) == (kind, document))
            require(re.fullmatch(r"[0-9a-f]{64}", row["sha256"]))
            if name in controls.TOOLS:
                require(hashlib.sha256(controls.EXAMPLE.read_bytes()).hexdigest() == row["sha256"])
            require((row["document"] == "controls.json") == (name in controls.TOOLS))
            for language in ("en", "ko"):
                require(set(row[language]) == FIELDS | {"results"})
                require(all(readable(row[language][key]) for key in FIELDS))
                require(name in row[language]["duet_step"])
                require(all(len(row[language][key]) <= 200 for key in ("existing_step", "duet_step")))
            require(all(row["en"][k] != row["ko"][k] for k in FIELDS))
            english, korean = row["en"]["results"], row["ko"]["results"]
            require(check_table(english) == check_table(korean))
            require(measurements(english) == measurements(korean))
            sources = row["sources"]
            require(isinstance(sources, list) and 2 <= len(sources) <= 5)
            unique = set()
            for title, url in sources:
                require(readable(title) and isinstance(url, str))
                require(re.fullmatch(r"https://[a-z0-9.-]+/[\w./#%~-]+", url, re.ASCII))
                parts = urlsplit(url)
                require(".." not in parts.path.split("/") and url not in unique)
                require(any(url.startswith("https://" + domain + "/") for domain in domains))
                unique.add(url)
            base = GITHUB + name + "/blob/" + trials[name]["commit"] + "/"
            folder = "test/results/" if name in catalog.LIVE else "tests/"
            entries[name] = dict(
                row,
                trial=base + folder + "two-guest.json",
                logs={key: base + "test/results/" + key for key in records},
                proof=CONTROL if name in controls.TOOLS else base + row["document"],
                guide=base + "README.md",
                guide_ko=base + "README.ko.md",
                live=name in catalog.LIVE,
                handover=catalog.LIVE.get(name),
            )
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise LabError("Malformed comparison record.") from exc
    entries["natsduet"]["mirrors"] = mirror_tables(trials["natsduet"])
    entries["pgduet"]["policies"] = commit_tables(trials["pgduet"]["commit"])
    entries["sqliteduet"]["history"] = history_tables(trials["sqliteduet"]["commit"])
    entries["weedduet"]["log_reads"] = filer_tables(trials["weedduet"]["commit"])
    for name, tables in confirmation_tables(trials).items():
        entries[name]["confirmation"] = tables
    for name, tables in receipt_tables(trials).items():
        entries[name]["attempts"] = tables
    return entries


def count(value):
    require(type(value) is int and value >= 0)
    return str(value)


def measured_rows(filename, samples):
    """Project only recorded fields. Do not infer a loss rate or combine hosts."""
    if filename == "quorum.json":
        return [
            [
                r["os"].split()[0],
                count(r["e02"]["successful_writes_after_stop"]),
                count(r["e04"]["acked"]),
                count(r["e04"]["missing_on_learner"]),
            ]
            for r in samples
        ]
    if filename == "insert-receipts.json":
        return [
            [r["name"], count(r["acked"]), count(r["missing"]), count(r["after_rejoin"])] for r in samples
        ]
    if filename == "ordered-benchmark.json":
        return [
            [
                r["label"] + " × " + count(r["hosts"]),
                format(r["summary"]["median_tps"]["plain"], ",.0f"),
                format(r["summary"]["median_tps"]["pgduet"], ",.0f"),
                format(r["summary"]["median_change_pct"], "+.1f") + "%",
            ]
            for r in samples
        ]
    if filename == "acknowledgements.json":
        rows = []
        for r in samples:
            for mode, policy in (("default", "SET"), ("wait", "WAIT 1 100")):
                obs = r[mode]
                require(obs["cut_seconds"] == 2)
                rows.append(
                    [
                        r["os"].split()[0] + " · " + policy,
                        count(obs["acked"]),
                        count(obs["missing"]),
                        count(obs["unconfirmed"]) if mode == "wait" else "—",
                    ]
                )
        return rows
    return None


def check_shared_table(filename, sample, cells):
    """When the table summarizes a common outcome, every host must agree."""
    if filename == "replication-modes.json":
        running, stopped = sample["continue_mode"], sample["stop_mode"]
        require(running["later_rows_applied"] is True and stopped["later_rows_applied"] is False)
        require(
            running["verification_after_repair"] == stopped["verification_after_repair"] == "identical"
        )
        require(cells[1][1] == [count(x) for x in running["swapped_keys"]])
        require(cells[2][1] == [count(stopped["duplicate_key"]), count(stopped["error"])])
    elif filename == "conflict-repair.json":
        before, after = sample["before"], sample["after_repair"]
        done = sample["after_manual_resolution"]
        left, right = before["files"]
        require(
            count(left) == count(right)
            and cells[1][1:] == [[count(left)], [count(before["different_paths"])]]
        )
        require(cells[2][1:] == [[count(after["copied"])], [count(after["different_paths"])]])
        require(done["read_data"] is True and done["identical"] is True and cells[3][2] == ["0"])
    elif filename == "restore-missing.json":
        trial = sample["t11"]
        require(trial["rejected_other_directory"] is True and trial["rejected_limit"] == 26)
        require(trial["after_refusals"] == [73, 100] and trial["preview_missing"] == 27)
        require(trial["copies"] == trial["approved_limit"] == 27)
        require(
            trial["reconnected_and_verified"] == [100, 100]
            and count(trial["repeated_apply_copies"]) == "0"
        )
    elif filename == "replicator.json":
        require(
            cells[2][1:]
            == [[count(sample["results"][key]["live_revisions"])] for key in ("native", "reviewed")]
        )
    elif filename == "mirror.json":
        mirror = [count(n) for n in sample["mirror_verified"]]
        standby = [count(n) for n in sample["standby_verified"]]
        gap, last = count(sample["source_gap"]), count(sample["source_last"])
        require(cells[0][-1] == [gap, last] and mirror[-1] == last)
        require(all(row[1] == mirror[:-1] for row in cells[1:]))
        require(cells[1][-1] == [n for n in mirror if n != gap])
        require(cells[2][-1] == mirror and cells[3][-1] == standby)


def check_record(name, trial, row, filename, body):
    """Bind the reviewed raw records to the same CLI as the two-host drill."""
    try:
        data = parse_json(body.decode("utf-8"))
        require(type(data["schema"]) is int and data["schema"] == 1)
        pg = filename == "ordered-benchmark.json"
        files = data["source_sha256" if pg else "sha256"]
        require(files["bin/" + name] == trial["source_sha256"])
        if name not in catalog.LIVE:
            require(isinstance(data["observed"], dict) and len(data["observed"]) >= 2)
            samples = list(data["observed"].values())
        else:
            samples = data["systems" if pg else "observations"]
        require(isinstance(samples, list) and len(samples) >= 2)
        cells = measurements(row["en"]["results"])
        for sample in samples:
            check_shared_table(filename, sample, cells)
        table = measured_rows(filename, samples)
        if table is not None:
            for lang in ("en", "ko"):
                require(row[lang]["results"][1:] == table)
    except (LabError, AttributeError, KeyError, TypeError, ValueError, IndexError) as exc:
        raise LabError(f"Inconsistent measurements for {name} in {filename}.") from exc


def verify(data, trials):
    """Recheck each reviewed file without visiting any upstream docs."""
    compile_rows(data, trials)
    for name, row in data.items():
        if name in controls.TOOLS:
            continue
        revision = trials[name]["commit"]
        catalog.check_revision(name, revision)
        base = f"https://raw.githubusercontent.com/fjvbn2003/{name}/{revision}/"
        files = {row["document"]: row["sha256"]}
        files.update({"test/results/" + key: digest for key, digest in row["records"].items()})
        for path, digest in files.items():
            body = fetch(base + path)
            if not body or hashlib.sha256(body).hexdigest() != digest:
                raise LabError(f"Reviewed comparison file differs for {name} in {path}.")
            if path.endswith(".json"):
                check_record(name, trials[name], row, path.rsplit("/", 1)[-1], body)


def markdown(rows, lang):
    ko = lang == "ko"

    def t(en, korean):
        return korean if ko else en

    def link(label, dest):
        return f"[{label}]({dest})"

    lines = [
        t("# Do you need Duet?", "# Duet이 필요한 경우와 기존 도구가 나은 경우"),
        "",
        t("[한국어](compare.ko.md)", "[English](compare.md)")
        + " · "
        + link(t("Interactive guide", "대화형 비교표"), SITE + "compare.html?lang=" + lang)
        + " · "
        + t("[Recovery drills](manual.md)", "[복구 훈련](manual.ko.md)"),
        "",
        t(
            "Start with the decision you would make after losing A. These tools assume exactly two service nodes and no automatic promotion. If you cannot isolate the old writer and account for missing writes, keep B closed to clients.",
            "A 장애 후 어떤 결정을 내릴지부터 정하세요. 모든 도구는 서비스 노드 두 대를 전제로 하며 자동으로 승격하지 않습니다. 기존 쓰기 서버를 격리하고 누락된 쓰기를 대조하기 전에는 B를 클라이언트에 열지 마세요.",
        ),
        "",
        t(
            "A matched test compares only the feature named in the observation. Other alternatives are described from the linked upstream sources. An engine drill compares stages or settings within a Duet deployment. Neither establishes a service level, zero loss or a speed ranking.",
            "대조 시험은 관찰 결과에 명시한 기능만 비교했습니다. 나머지 대안은 링크한 공식 자료로 확인했습니다. 엔진별 실험은 같은 Duet 구성에서 설정이나 단계별 결과를 비교했습니다. 어떤 시험도 서비스 수준이나 무손실을 보장하거나 제품의 속도 순위를 정하지 않습니다.",
        ),
        "",
        t(
            "[Six approved copies passed while six writes were missing.](copies.md) Compare the copy checks with the application ledger before and after manual recovery.",
            "[사본 6개가 일치해도 성공한 쓰기 6건이 빠졌습니다.](copies.ko.md) 수동 복구 전후에 사본 검증과 앱 장부 대조가 각각 무엇을 확인했는지 비교하세요.",
        ),
        "",
        t(
            "| Project | Consider the alternative for | Consider Duet for |",
            "| 프로젝트 | 기존 방식이 유리한 요구 | Duet이 유리한 요구 |",
        ),
        "| --- | --- | --- |",
    ]
    for name, row in rows.items():
        local = row[lang]
        lines.append(f"| [{name}](#{name}) | {local['need']} | {local['prefer']} |")
    for name, row in rows.items():
        local = row[lang]
        evidence = t("Matched test", "대조 시험")
        extra = []
        if name == "pgduet":
            detail = t("postgres.md", "postgres.ko.md")
            extra = [
                t(
                    "**Does exit code 0 mean B can read the new row?**",
                    "**종료 코드가 0이면 B에서도 새 행이 읽힐까요?**",
                ),
                "",
                t(
                    "We disconnected B and wrote v2 to A once. With remote_apply and a named standby, the client waited for B unless we changed the transaction setting or cancelled its replication wait. In the cancellation test psql returned INSERT 0 1 and a warning. B still showed v1. A 5 s statement timeout cancelled a long query but did not bound the replication wait. The results matched on macOS, Ubuntu and two Rocky Linux guests.",
                    "B의 연결을 끊고 A에 v2를 한 번 썼습니다. 대기 서버를 지정한 remote_apply에서는 B의 반영을 기다렸습니다. 하지만 거래별 설정을 바꾸거나 복제 대기를 취소하면 결과가 달라졌습니다. 대기를 취소하자 psql은 INSERT 0 1과 경고를 반환했고 B에서는 v1이 읽혔습니다. 5초 쿼리 제한은 긴 쿼리를 취소했지만 복제 대기는 5초를 넘었습니다. macOS, Ubuntu, 별도 호스트의 Rocky Linux VM 두 대에서 결과가 일치했습니다.",
                ),
                "",
                *markdown_table(row["policies"][lang]),
                "",
                link(t("Commit replies and duplicate IDs", "커밋 응답과 중복 요청 ID 실험"), detail)
                + " · "
                + link(
                    t("Retry a reservation", "주문 다시 넣어 보기"), SITE + "orders.html?lang=" + lang
                ),
                "",
            ]
        if name == "natsduet":
            extra = [
                t(
                    "**Both mirrors report zero lag. Do they hold the same messages?**",
                    "**두 미러의 지연이 모두 0이면 같은 메시지가 남아 있을까요?**",
                ),
                "",
                t(
                    "We stopped B after copying 1–3. A accepted 4 and 5, deleted 2 and 4, then accepted 6. We restarted B, added a second mirror there and read each message. Only the earlier copies kept 2. None held 4. The source gap stopped the reviewed replay. We stopped A and read B again.",
                    "1~3번을 복사하고 B를 중지했습니다. A에서 4번과 5번을 넣고 2번과 4번을 삭제한 뒤 6번을 넣었습니다. B를 재시작하고 그곳에 새 미러를 추가했습니다. 먼저 복사한 곳에만 2번이 남았고 4번은 어디에도 없었습니다. 원본 순번이 비어 수동 재생은 중단됐습니다. A를 중지한 뒤에도 B에서 같은 결과를 읽었습니다.",
                ),
                "",
                *markdown_table(row["mirrors"][lang]),
                "",
                link(
                    t("Repeat on two NATS servers", "NATS 서버 두 대에서 재현하기"),
                    t("mirrors.md", "mirrors.ko.md"),
                ),
                "",
                t("**Separate test with a local mirror on A**", "**별도 실험 · A 안의 미러**"),
                "",
            ]
        if name == "sqliteduet":
            extra = [
                t(
                    "**Can you recover an order deleted between snapshots?**",
                    "**두 백업 사이에 삭제한 주문도 복원할 수 있나요?**",
                ),
                "",
                t(
                    "The first backup contained order 1. We added order 2 and waited for replication. A single transaction then deleted 2 and added 3. We took a second backup and restored each file separately.",
                    "첫 백업에 주문 1이 들어 있었습니다. 2를 넣고 복제를 확인한 다음 한 거래에서 2를 삭제하고 3을 넣었습니다. 둘째 백업을 받고 파일을 하나씩 복원했습니다.",
                ),
                "",
                *markdown_table(row["history"][lang]),
                "",
                link(
                    t("Recovery records and method", "복원 기록과 실험 절차"),
                    t("sqlite.md", "sqlite.ko.md"),
                ),
                "",
                t(
                    "**Can the receiver reject an older snapshot?**",
                    "**이전 요청에 대한 백업을 거부할 수 있나요?**",
                ),
                "",
            ]
        if name in ("valkeyduet", "clickduet"):
            valkey = name == "valkeyduet"
            extra = [
                t("**Was the second request applied?**", "**두 번째 요청이 반영됐을까요?**"),
                "",
                t(
                    "SET returned OK, but WAIT 1 100 on the same connection reported zero replica acknowledgements. The application required one. We read both keys before and after reconnection.",
                    "SET은 OK를 반환했지만 같은 연결에서 WAIT 1 100으로 확인한 복제본은 0대였습니다. 앱의 완료 조건은 1대였습니다. 연결을 복구하기 전과 후에 두 키를 직접 읽었습니다.",
                )
                if valkey
                else t(
                    "With insert_quorum set to 2, the client saw UNKNOWN_STATUS_OF_INSERT (319) after five seconds. We queried both replicas before and after reconnection.",
                    "insert_quorum을 2로 설정했더니 약 5초 뒤 UNKNOWN_STATUS_OF_INSERT(319)가 왔습니다. 연결을 복구하기 전과 후에 두 사본을 조회했습니다.",
                ),
                "",
                *markdown_table(row["attempts"][lang]),
                "",
                t(
                    "We sent request 2 once. The client outcome still needs review even though the value was on both sides at the last reading.",
                    "요청 2는 한 번만 보냈습니다. 마지막에 양쪽에서 값이 읽혔어도 고객에게 어떤 결과를 전달했는지 확인해야 합니다.",
                ),
                "",
                "`python3 -m duet_lab.attempts` · "
                + link(
                    t("Evidence and reproduction", "실제 응답과 재현 절차"),
                    t("attempts.md", "attempts.ko.md"),
                ),
                "",
            ]
        if "confirmation" in row:
            case = row["confirmation"][lang]
            extra.extend(
                [
                    "**" + case["title"] + "**",
                    "",
                    case["note"],
                    "",
                    *markdown_table(case["table"]),
                    "",
                    link(
                        t("Compare the three environments", "세 환경의 기록과 실행 방법"),
                        t("confirmations.md", "confirmations.ko.md"),
                    ),
                    "",
                ]
            )
        if name == "weedduet":
            extra = [
                t(
                    "**Does a fresh heartbeat mean that B has every file?**",
                    "**새 하트비트를 받았다면 파일도 전부 도착했을까요?**",
                ),
                "",
                t(
                    "We stopped B’s sync process and wrote ten more files after the first two. The table counts test names visible in A’s log at the chosen interruption point and bodies read on B after sync resumed. In each case the heartbeat advanced twice. Both Docker hosts gave these results.",
                    "처음 두 파일을 복제하고 B의 동기화만 멈춘 뒤 열 개를 더 썼습니다. 중단 시점에 A의 로그에서 찾은 파일 이름 수와 동기화 재개 후 B에서 읽은 본문 수를 비교했습니다. 모든 조건에서 두 번씩 새 하트비트를 확인했습니다. 두 Docker 환경의 결과가 같았습니다.",
                ),
                "",
                *markdown_table(row["log_reads"][lang]),
                "",
                "`./duet-lab compare-seaweedfs` · "
                + link(
                    t("Reproduction and limits", "재현 절차와 해석 범위"),
                    t("seaweed.md", "seaweed.ko.md"),
                ),
                "",
                t(
                    "**How does volume replication handle a disconnected peer?**",
                    "**볼륨 복제에서 상대 노드와 연결이 끊기면 어떻게 되나요?**",
                ),
                "",
            ]
        links = [link(t("Two-host record", "두 호스트 기록"), row["trial"])]
        if row["proof"] != row["trial"]:
            links.insert(0, link(t("Test record or script", "시험 자료"), row["proof"]))
        links.extend(link(key, url) for key, url in row["logs"].items())
        links.append(link(t("Versioned guide", "시험 버전 안내"), row["guide_ko" if ko else "guide"]))
        lines.extend(
            [
                "",
                "## " + name,
                "",
                "**" + local["question"] + "**",
                "",
                "- **" + row["alternative"] + "**  " + local["native"],
                "- **" + name + "**  " + local["fit"],
                "- **" + t("Trade-off", "대가와 한계") + "**  " + local["cost"],
                "",
                t("**What to try first**", "**직접 확인할 사항**"),
                "",
                "- " + local["existing_step"],
                "- " + local["duet_step"],
                "",
                *extra,
                "**" + evidence + "**  " + local["outcome"],
                "",
                *markdown_table(local["results"]),
                "",
                " · ".join(links),
                "",
                t("Upstream sources", "기존 방식의 공식 자료")
                + "  "
                + " · ".join(link(*s) for s in row["sources"]),
            ]
        )
    lines.extend(
        [
            "",
            t("## Repeat the engine tests", "## 엔진별 실험 재현"),
            "",
            t(
                "Use the linked version of each project on a dedicated test host. Confirm both containers and any local test data are disposable. These tests create and remove containers, isolate networks or delete fixture data. Never supply production endpoints or credentials.",
                "각 프로젝트의 시험 버전을 내려받아 전용 테스트 호스트에서 실행하세요. 컨테이너와 로컬 데이터를 폐기해도 되는지 먼저 확인하세요. 시험 중 컨테이너를 만들고 제거하며 네트워크를 분리하거나 데이터를 삭제합니다. 운영 주소나 운영 계정은 사용하지 마세요.",
            ),
            "",
            t("| Repository | Reproduce |", "| 저장소 | 실행 방법 |"),
            "| --- | --- |",
            "| duet-lab | `python3 -m duet_lab.confirmations --record new-confirmations.json` |",
            "| duet-lab | `python3 -m duet_lab.nats_control --record new-mirrors.json` |",
            "| duet-lab | `./duet-lab compare-postgres --json comparison.json` |",
            "| duet-lab | `./duet-lab compare-sqlite --litestream /path/to/litestream --fetch` |",
            "| pgduet | " + link(t("pgbench setup", "pgbench 구성"), rows["pgduet"]["proof"]) + " |",
            "| mariaduet | `make compare` · `test/scenarios.sh t03 t04` |",
            "| valkeyduet | `make compare` · `test/scenarios.sh t03` |",
            "| weedduet | `make compare` · `test/scenarios.sh t03 t11` |",
            "| clickduet | `make compare` · `test/scenarios.sh s06 s17` |",
            "| etcdduet | `test/scenarios.sh e01 e02 e04 e05 e10 e14` |",
            "| couchduet, natsduet | `make compare` |",
            "| s3duet | `make compare` (rclone) |",
            "| ociduet | `make offline-reader compare` (Skopeo) |",
            "",
            t(
                "From Duet Lab, `python3 -m duet_lab.comparison --verify` downloads the reviewed evidence at the pinned commits and checks the SHA-256 digests. It also checks the numeric results for all six running engines, CouchDB and NATS against the recorded measurements. No downloaded file is executed.",
                "Duet Lab에서 `python3 -m duet_lab.comparison --verify`를 실행하면 버전을 고정한 시험 자료를 내려받아 SHA-256을 확인합니다. 실시간 복제 도구 6개와 CouchDB, NATS의 표에 표시한 수치도 원자료와 대조합니다. 내려받은 파일을 실행하지 않습니다.",
            ),
            "",
            t("## Repeat the Git and SQLite controls", "## Git과 SQLite 대조 시험 재현"),
            "",
            t(
                "Run from a trusted Duet Lab checkout with Python 3.9+ and Git. The first command checks the recorded results offline. The second downloads two pinned scripts, checks their SHA-256 digests and runs them in a temporary directory. Review those programs before running them.",
                "신뢰할 수 있는 Duet Lab 저장소에서 Python 3.9 이상과 Git으로 실행하세요. 첫 명령은 오프라인으로 결과를 확인합니다. 둘째 명령은 버전을 고정한 두 스크립트를 내려받아 SHA-256을 대조하고 임시 디렉터리에서 실행합니다. 실행 전에 코드를 검토하세요.",
            ),
            "",
            "```sh",
            "python3 -m duet_lab.controls",
            "python3 -m duet_lab.controls --fetch --json controls-local.json",
            "```",
            "",
            t(
                "For an offline run replace `--fetch` with `--checkouts DIR`. Place the two pinned `gitduet` and `sqliteduet` directories under DIR. The output file must be new.",
                "오프라인에서 실행하려면 `--fetch`를 `--checkouts DIR`로 바꾸세요. DIR 아래에 지정 버전의 `gitduet`과 `sqliteduet` 폴더가 필요합니다. 결과 파일은 새 경로를 사용하세요.",
            ),
            "",
        ]
    )
    return "\n".join(lines)


def html(rows):
    template = catalog.guide_template("comparison.html")
    require(template.count("@@ROWS@@") == 1)
    return prepare(template, portable_links=True).replace("@@ROWS@@", json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--build", action="store_true", help="replace the three generated comparison pages"
    )
    parser.add_argument(
        "--verify", action="store_true", help="check evidence hashes at the pinned GitHub revisions"
    )
    args = parser.parse_args()
    controls.validate(read_recording(controls.EXAMPLE))
    data = read_recording(SOURCE)
    trials = read_recording(catalog.TRIALS)
    rows = compile_rows(data, trials)
    if args.verify:
        verify(data, trials)
    outputs = {".md": markdown(rows, "en"), ".ko.md": markdown(rows, "ko"), ".html": html(rows)}
    for extension, text in outputs.items():
        path = GUIDE.with_suffix(extension)
        if args.build:
            publish(path, text, replace=True, mode=0o644)
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            raise LabError(f"Review comparison inputs, then regenerate {path.name} with --build.")
    print(f"Checked {len(rows)} comparisons in English and Korean.")


if __name__ == "__main__":
    try:
        main()
    except (LabError, OSError, ValueError) as error:
        sys.exit(str(error))
