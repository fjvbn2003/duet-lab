"""Compare a live filer with fresh two-node pairs restarted at three points in the change log."""

import http.client
import re
import time
from datetime import datetime

from .arena import Arena, LabError
from .protocol import parse_json
from .recovery_view import exact
from .trials import Trial, WaitTimeout, until

MODES = {"live": 2, "early": 2, "partial": 7, "late": 12}
LOG = "/topics/.system/log/"
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
FILE = re.compile(r"[0-9]{2}-[0-9]{2}\.[0-9a-f]{8}")
COMPLETE = list(range(1, 13))
BASE = [1, 2]
READ_LIMIT = 1 << 20


def require(ok, message="Invalid SeaweedFS experiment record."):
    if not ok:
        raise LabError(message)


def get_local(port, path, *, listing=False):
    """Only the test pair on loopback. No proxy, redirection or unbounded reads."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        headers = {"Accept": "application/json"} if listing else {}
        conn.request("GET", path, headers=headers)
        with conn.getresponse() as reply:
            if reply.status == 404:
                return None
            require(reply.status == 200, "Unexpected test filer response.")
            raw = reply.read(READ_LIMIT + 1)
            require(len(raw) <= READ_LIMIT, "Unexpectedly large test filer response.")
            return raw
    except (OSError, http.client.HTTPException) as exc:
        raise LabError("Could not reach the disposable test filer.") from exc
    finally:
        conn.close()


def paths(raw, directory, pattern):
    if raw is None:
        return []
    doc = parse_json(raw.decode("utf-8"))
    require(
        isinstance(doc, dict)
        and doc.get("Path") == directory[:-1]
        and "Entries" in doc
        and doc.get("ShouldDisplayLoadMore") is False,
        "Missing or incomplete test log listing.",
    )
    rows = doc["Entries"] if doc["Entries"] is not None else []
    require(isinstance(rows, list) and len(rows) <= 16)
    found = []
    for row in rows:
        require(isinstance(row, dict))
        path = row.get("FullPath")
        require(
            isinstance(path, str)
            and path.startswith(directory)
            and pattern.fullmatch(path[len(directory) :])
            and path not in found,
            "Unexpected entry in the test log directory.",
        )
        found.append(path)
    return found


def logged(get):
    """Look for our synthetic names in visible log files. This is not a durability or replay test."""
    seen = set()
    for day in paths(get("a", LOG, listing=True), LOG, DAY):
        directory = day + "/"
        for name in paths(get("a", directory, listing=True), directory, FILE):
            raw = get("a", name)
            require(raw is not None, "A log file disappeared during the observation.")
            seen.update(int(v) for v in re.findall(rb"tx-([0-9]{8})(?![0-9])", raw))
    require(seen.issubset(COMPLETE))
    return sorted(seen)


def present(get, node):
    found = []
    for i in COMPLETE:
        data = get(node, f"/events/tx-{i:08d}")
        if data is not None:
            require(data == f"v{i}".encode("ascii"), "A stored body differs from the client value.")
            found.append(i)
    return found


def wait_for_control(get, mode):
    """A pass needs all twelve reads in one scan. Keep a bounded history for timeouts only."""
    require(mode in ("live", "late"))
    last = []
    seen = set()
    scans = best = 0

    def ready():
        nonlocal last, scans, best
        last = present(get, "b")
        scans += 1
        best = max(best, len(last))
        seen.update(last)
        return last == COMPLETE

    def ids(numbers):
        return ", ".join(map(str, sorted(numbers))) or "none"

    try:
        until(ready, "the complete control group")
    except WaitTimeout:
        missing = set(COMPLETE).difference(last)
        raise LabError(
            f"{mode} control timed out. Last scan on B read {len(last)}/{len(COMPLETE)} matching bodies. "
            f"IDs not found on B: {ids(missing)}.\n"
            f"Completed scans: {scans}. Best single scan: {best}/{len(COMPLETE)}.\n"
            f"Missing now but seen earlier: {ids(missing & seen)}. "
            f"Never seen in these scans: {ids(missing - seen)}."
        ) from None


def container(trial, action, *nodes):
    allowed = {
        ("stop", "b-sync"),
        ("kill", "a-sync", "a"),
        ("start", "a"),
        ("start", "a-sync"),
        ("start", "b-sync"),
    }
    require((action, *nodes) in allowed)
    ids = [trial.a.ids.get(trial.a.name(node)) for node in nodes]
    require(
        all(isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v) for v in ids)
        and len(set(ids)) == len(ids),
        "Cannot identify the disposable containers.",
    )
    trial.a.docker(action, *ids)


def tick(get):
    raw = get("b", "/.weedduet/tick/tick-a")
    require(raw is not None and re.fullmatch(rb"[0-9]{1,15}\n", raw), "Missing A heartbeat on B.")
    return int(raw)


def read_after_restart(get):
    try:
        return present(get, "a") == COMPLETE
    except LabError:
        return False


def sample(trial, get, previous, started):
    beat = tick(get)
    health = trial.probe()
    require(beat > previous and health["healthy"], "B has not received a fresh heartbeat from A.")
    a, b = present(get, "a"), present(get, "b")
    require(a == COMPLETE and b[:2] == BASE, "A client value or shared baseline was lost.")
    result = trial.tool(
        "verify",
        *trial.cli,
        "--path",
        "/events",
        "--summary",
        "--read-data",
        "--min-files",
        "12",
        "--json",
        accept=(0, 1),
    )
    report = parse_json(result.stdout)
    gap = len(a) - len(b)
    require(
        result.returncode == int(gap > 0)
        and isinstance(report, dict)
        and exact(report.get("files_a"), len(a))
        and exact(report.get("files_b"), len(b))
        and exact(
            report.get("counts"),
            dict(
                only_a=gap, only_b=0, kind_mismatch=0, content_differs=0, unreadable_a=0, unreadable_b=0
            ),
        ),
        "Independent GETs and the full read did not agree.",
    )
    return dict(
        after_ms=int((time.monotonic() - started) * 1000),
        a=a,
        b=b,
        only_a=gap,
        advanced=True,
        age_seconds=health["metrics"]["heartbeat_age_seconds"],
        verification_exit=result.returncode,
    ), beat


def measure(trial, mode):
    """Stop the *receiver's* sync process before any test writes on a closed link."""
    require(mode in MODES)

    def get(node, path, **kwargs):
        return get_local(trial.ports[node], path, **kwargs)

    def send(start, stop):
        for number in range(start, stop + 1):
            trial.filer("a", "v" + str(number), filename=f"tx-{number:08d}")

    trial.start()
    send(1, 2)
    until(lambda: trial.probe()["healthy"] and present(get, "b") == BASE, "the shared baseline")
    require(present(get, "a") == BASE)
    container(trial, "stop", "b-sync")
    until(lambda: "heartbeat_stale" in trial.probe()["reasons"], "an old heartbeat on B")
    previous = tick(get)
    # Establish a visible boundary first so a slow machine cannot silently change the case.
    prefix = list(range(1, MODES[mode] + 1))
    send(3, MODES[mode])
    until(lambda: logged(get) == prefix, f"{len(prefix)} names in A's change log", timeout=140)
    send(len(prefix) + 1, 12)
    require(
        present(get, "a") == COMPLETE and present(get, "b") == BASE, "The test link did not stay closed."
    )
    saved = logged(get)
    require(
        saved == prefix, "The log boundary moved while preparing the interruption. Retry the experiment."
    )
    if mode != "live":
        container(trial, "kill", "a-sync", "a")
        container(trial, "start", "a")
        until(lambda: read_after_restart(get), "the original twelve bodies on A")
        require(logged(get) == saved, "A different set of names appeared after restart.")
        container(trial, "start", "a-sync")
    resumed = present(get, "b")
    require(resumed == BASE and tick(get) == previous, "B changed before restarting its sync process.")
    started = time.monotonic()
    container(trial, "start", "b-sync")
    until(lambda: trial.probe()["healthy"] and tick(get) > previous, "a replicated marker from A")
    if mode in ("live", "late"):
        wait_for_control(get, mode)
    time.sleep(4)
    first, previous = sample(trial, get, previous, started)
    time.sleep(16)
    second, _ = sample(trial, get, previous, started)
    return dict(
        mode=mode,
        baseline=BASE,
        status_before=1,
        restarted=mode != "live",
        logged=saved,
        resumed=resumed,
        samples=[first, second],
    )


def compare(root, binary, image):
    rows = []
    for mode in MODES:
        with Arena(root, "seaweedfs") as arena:
            print(f"  {mode} on {arena.prefix}-*", flush=True)
            row = measure(Trial(arena, binary, image), mode)
            rows.append(row)
            print(
                f"    {len(row['logged'])} names in A's log, {len(row['samples'][-1]['b'])} bodies on B",
                flush=True,
            )
    return rows


def check_recording(data, pin):
    """Validate the measured conditions and consistency without assuming an exact loss count."""
    try:
        require(
            isinstance(data, dict)
            and set(data) == {"schema", "docker", "observed_at", "source", "image", "runs"}
            and exact(data["schema"], 1)
            and data["image"] == pin["image"]
            and data["source"] == pin["commit"]
            and re.fullmatch(r"\d+\.\d+(?:\.\d+)?[a-zA-Z0-9.+_-]*", data["docker"])
            and datetime.fromisoformat(data["observed_at"]).utcoffset() is not None
        )
        rows = data["runs"]
        require(isinstance(rows, list) and len(rows) == len(MODES))
        for mode, row in zip(MODES, rows):
            samples = row["samples"]
            require(isinstance(samples, list) and len(samples) == 2)
            require(
                exact(
                    row,
                    dict(
                        mode=mode,
                        baseline=BASE,
                        status_before=1,
                        restarted=mode != "live",
                        logged=COMPLETE[: MODES[mode]],
                        resumed=BASE,
                        samples=samples,
                    ),
                )
            )
            last = BASE
            after = 0
            for i, s in enumerate(samples):
                age = s["age_seconds"]
                ms = s["after_ms"]
                b = s["b"]
                require(type(age) is int and 0 <= age <= 4 and type(ms) is int and 0 < ms < 2**53)
                require(ms - after >= (16000 if i else 4000))
                require(
                    isinstance(b, list)
                    and all(type(v) is int and v in COMPLETE for v in b)
                    and b == sorted(set(b))
                    and set(last) <= set(b)
                )
                require(mode not in ("live", "late") or b == COMPLETE)
                gap = len(COMPLETE) - len(b)
                require(
                    exact(
                        s,
                        dict(
                            a=COMPLETE,
                            b=b,
                            only_a=gap,
                            advanced=True,
                            after_ms=ms,
                            age_seconds=age,
                            verification_exit=int(gap > 0),
                        ),
                    )
                )
                last, after = b, ms
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
        raise LabError("Malformed SeaweedFS experiment record.") from exc
