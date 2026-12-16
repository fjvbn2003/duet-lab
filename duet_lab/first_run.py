"""Show local prerequisites and rehearse a missing order using a real, verified SQLite client."""

import json
import secrets
import shutil
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from . import bundle, catalog, clients
from .arena import LabError
from .report import ROOT

TOOL = "sqliteduet"
PROGRAM = "bin/" + TOOL
DEFAULT = ROOT.parent / "duet-tools.tar"
CONTAINERS = {"valkeyduet", "etcdduet", "clickduet", "mariaduet", "weedduet"}


def options(sub):
    doctor = sub.add_parser(
        "doctor", help="check an offline archive and local prerequisites only", allow_abbrev=False
    )
    doctor.add_argument(
        "--tool",
        choices=sorted(catalog.FIELDS),
        default=TOOL,
        help="local profile to check (default sqliteduet)",
    )
    doctor.add_argument(
        "--evidence",
        metavar="DIR",
        type=Path,
        help="also check the selected tool and its archived two-guest trial inside the extracted Duet directory",
    )
    demo = sub.add_parser(
        "demo", help="recover two sample SQLite orders in a temporary directory", allow_abbrev=False
    )
    source = demo.add_mutually_exclusive_group()
    source.add_argument(
        "--fetch", action="store_true", help="download only the pinned SQLite client from GitHub"
    )
    for cmd, inputs in ((doctor, doctor), (demo, source)):
        inputs.add_argument(
            "--archive",
            type=Path,
            default=DEFAULT,
            help="full client archive (default ../duet-tools.tar next to Duet Lab)",
        )
        cmd.add_argument("--lang", choices=["ko", "en"], default="en")
        cmd.add_argument("--json", action="store_true")


def receive(path):
    """Only the canonical, complete build for this trusted checkout may supply the demo."""
    try:
        raw = bundle.read(path, bundle.MAX_ARCHIVE)
    except FileNotFoundError as exc:
        raise LabError(
            "Missing duet-tools.tar. Unpack the whole kit or run demo --fetch with network access."
        ) from exc
    hashes, _ = bundle.layout(bundle.inventory(None))
    return bundle.decode(raw, hashes), bundle.sha(raw)


def dependencies(tool):
    missing = []
    if sys.version_info < (3, 9):
        missing.append("Python 3.9+")
    if not sys.platform.startswith(("linux", "darwin")):
        missing.append("Linux / macOS")
    if tool == TOOL:
        try:
            import sqlite3

            if sqlite3.sqlite_version_info < (3, 31, 0):
                missing.append("SQLite 3.31+")
        except ImportError:
            missing.append("Python sqlite3")
    if tool in CONTAINERS and not (shutil.which("podman") or shutil.which("docker")):
        missing.append("Podman / Docker")
    commands = {"pgduet": ["bash", "psql"], "gitduet": ["git"], "etcdduet": ["openssl"]}
    for program in commands.get(tool, []):
        if not shutil.which(program):
            missing.append(program)
    if tool in ("s3duet", "couchduet", "ociduet", "natsduet"):
        try:
            import ssl

            ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        except ImportError:
            missing.append("Python ssl")
    return missing


def advice(tool, ko):
    if tool == TOOL:
        return (
            "임시 주문만 사용합니다. 서버가 필요 없습니다."
            if ko
            else "The demo uses temporary orders and needs no server."
        )
    if tool in CONTAINERS:
        return (
            "컨테이너 시작용 PATH 검사입니다. 엔진, 이미지와 전용 망을 별도로 확인하세요."
            if ko
            else "For local container startup. Check the runtime, image and private network separately."
        )
    if tool == "pgduet":
        return (
            "기본 명령 기준입니다. PostgreSQL 16+와 접속을 확인하세요. --copy-schema에는 pg_dump가 필요합니다."
            if ko
            else "Default clients only. Check PostgreSQL 16+ and access. Schema copy needs pg_dump."
        )
    if tool == "gitduet":
        return (
            "Git 2.39 이상과 저장소 접근 권한을 확인하세요."
            if ko
            else "Confirm Git 2.39+ and repository access."
        )
    return (
        "인증 정보, 서버 버전과 TLS를 별도로 확인하세요."
        if ko
        else "Check credentials, server version and TLS separately."
    )


def doctor(args):
    missing = dependencies(args.tool)
    pin = None
    ko = args.lang == "ko"
    try:
        files, pin = receive(args.archive)
        bundle.require("bin/" + args.tool in files)
    except (ValueError, LabError, OSError):
        missing.append("duet-tools.tar")
    evidence = None
    if args.evidence is not None and pin:
        try:
            manifest = json.loads(files[bundle.MANIFEST])
            evidence = clients.archived_trial(args.evidence, args.tool, manifest)
        except (OSError, ValueError, LabError):
            missing.append("evidence")
    row = dict(
        schema=1,
        scope="local_only",
        tool=args.tool,
        sha256=pin,
        missing=missing,
        ready=not missing,
        note=advice(args.tool, ko),
    )
    if args.evidence is not None:
        row["evidence"] = evidence
    if args.json:
        print(json.dumps(row, sort_keys=True, ensure_ascii=False))
    else:
        print(args.tool, ("· 로컬 준비 확인" if ko else "· local prerequisites"))
        if pin:
            print("SHA-256", pin)
        if evidence:
            print(
                "두 노드 시험 기록 일치" if ko else "Matched archived two-guest trial",
                evidence["observed_at"],
            )
            print("도구 커밋" if ko else "Tool commit", evidence["commit"])
            for group in ("files", "reports"):
                for path, digest in sorted(evidence[group].items()):
                    print(digest, " " + path)
        elif pin and args.evidence is not None:
            print(
                "시험 기록을 확인하지 못했습니다. 같은 배포본의 Duet 폴더에서 다시 검사하세요."
                if ko
                else "Could not verify the trial. Check the Duet directory from this exact build."
            )
        if missing:
            print("필요하거나 검증 실패" if ko else "Missing or failed verification", ", ".join(missing))
            if not pin:
                print(
                    "전체 ZIP을 풀거나 --archive로 일치하는 파일을 지정하세요."
                    if ko
                    else "Extract the full ZIP or use --archive with the matching file."
                )
        else:
            print("로컬 검사 통과" if ko else "Local checks passed")
        print(row["note"])
        print(
            "서버에 접속하지 않았습니다. 외부 명령은 PATH에서만 확인했습니다."
            if ko
            else "No server contacted. External commands checked on PATH only."
        )
    return int(bool(missing))


def run_client(folder, *args, refusal=False):
    command = [
        sys.executable,
        "-I",
        "-B",
        "-S",
        "sqliteduet",
        *args,
        "--pair",
        "shop",
        "--key-file",
        "receipt.key",
        "--timeout",
        "10",
    ]
    try:
        process = subprocess.run(
            command,
            cwd=folder,
            env={"HOME": str(folder)},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=15,
        )
    except subprocess.TimeoutExpired as exc:
        raise LabError("The temporary SQLite exercise timed out.") from exc
    if refusal:
        bundle.require(
            process.returncode == 1 and not process.stdout and b"receipt identity" in process.stderr,
            "The previous snapshot must be refused for a different request.",
        )
        return None
    bundle.require(
        process.returncode == 0,
        "The SQLite exercise failed. Check Python, SQLite and temporary storage.",
    )
    return json.loads(process.stdout)


def exercise(folder, client):
    import sqlite3

    (folder / TOOL).write_bytes(client)
    key = folder / "receipt.key"
    key.write_bytes(secrets.token_bytes(32))
    key.chmod(0o600)
    source = folder / "orders.db"

    def append(number):
        with closing(sqlite3.connect(source)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY)")
            db.execute("INSERT INTO orders VALUES (?)", (number,))

    def ids(name):
        with closing(sqlite3.connect((folder / name).as_uri() + "?mode=ro", uri=True)) as db:
            return [row[0] for row in db.execute("SELECT id FROM orders ORDER BY id")]

    def take(name, nonce):
        result = run_client(folder, "snapshot", source.name, "--out", name, "--challenge", nonce)
        recorded = bundle.sha((folder / name).read_bytes())
        bundle.require(result.get("sha256") == recorded, "Snapshot digest mismatch.")
        return recorded

    def restore(name, nonce, pin):
        target = "recovered-" + name
        run_client(
            folder, "restore", name, "--out", target, "--challenge", nonce, "--expect-sha256", pin
        )
        return ids(target)

    first, second = secrets.token_hex(32), secrets.token_hex(32)
    append(42)
    original = take("first.db", first)
    append(43)
    report = run_client(folder, "check", "first.db", "--json", "--challenge", first)
    before = restore("first.db", first, original)
    confirmed = ids(source.name)
    run_client(folder, "verify", "first.db", "--challenge", second, refusal=True)
    updated = take("next.db", second)
    after = restore("next.db", second, updated)
    bundle.require(
        report.get("healthy") is True and before == [42] and confirmed == after == [42, 43],
        "The restored orders differ from the sample.",
    )
    return dict(
        schema=1,
        tool=TOOL,
        client_sha256=bundle.sha(client),
        confirmed=confirmed,
        first_check=True,
        first_restore=before,
        missing=sorted(set(confirmed) - set(before)),
        stale_request_refused=True,
        second_restore=after,
    )


def demo(args):
    missing = dependencies(TOOL)
    if missing:
        raise LabError("Missing " + ", ".join(missing))
    if args.fetch:
        pins = bundle.inventory([TOOL])
        files = bundle.decode(bundle.build(pins, None), bundle.layout(pins)[0])
    else:
        files, _ = receive(args.archive)
    import sqlite3

    try:
        with tempfile.TemporaryDirectory(prefix="duet-demo-") as folder:
            row = exercise(Path(folder).resolve(), files[PROGRAM])
    except sqlite3.Error as exc:
        raise LabError(
            "Cannot build the temporary SQLite example. Check free space and permissions."
        ) from exc
    if args.json:
        print(json.dumps(row, sort_keys=True))
    elif args.lang == "ko":
        print("1. 주문 42를 백업한 다음 주문 43을 추가했습니다.")
        print("2. 첫 백업은 검사에 통과했지만 복원 결과는 주문 42뿐입니다. 주문 43이 빠졌습니다.")
        print("3. 두 번째 요청에 첫 백업을 제시하자 거부됐습니다.")
        print("4. 다시 백업하고 복원해 주문 42와 43을 모두 확인했습니다.")
        print("임시 DB와 키를 지웠습니다. 서비스에는 접속하지 않았습니다.")
    else:
        print("1. Backed up order 42, then accepted order 43.")
        print("2. The backup passed its check. Only order 42 came back. Order 43 was missing.")
        print("3. The first backup was rejected for the second request.")
        print("4. A new backup restored both orders, 42 and 43.")
        print("Temporary databases and key removed. No service contacted.")
    return 0
