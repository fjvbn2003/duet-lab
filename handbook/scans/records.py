"""Validate the frozen comparison. A new trial may have a different outcome."""

from duet_lab.arena import LabError
from duet_lab.protocol import parse_json
from duet_lab.recovery_view import exact
from ..sources import require

MODES = ("live", "early", "partial", "late", "stop")
UBUNTU = "1 x Ubuntu 24.04"
ROCKY = "2 x Rocky Linux 9.8"
CASES = (
    (UBUNTU, "Docker 29.1.3", "pause_b"),
    (UBUNTU, "Podman 4.9.3", "pause_b"),
    (ROCKY, "Podman 5.8.2", "pause_b"),
    (ROCKY, "Podman 5.8.2", "link_cut"),
)
# UTC on 2026-12-15, in CASES × MODES order. The runs were not sequential.
STARTS = (
    ("07:22:39", "07:17:25", "07:20:55", "07:18:58", "07:23:49"),
    ("07:26:39", "07:19:49", "07:17:29", "07:24:23", "07:21:54"),
    ("07:31:20", "07:27:21", "07:25:17", "07:29:11", "07:32:49"),
    ("07:20:05", "07:13:19", "07:17:49", "07:15:27", "07:21:35"),
)
IDS = list(range(1, 13))


def read(text, pin):
    try:
        data = parse_json(text)
    except LabError as exc:
        raise ValueError("Invalid JSON in SeaweedFS comparison record.") from exc
    return check(data, pin)


def check(data, pin):
    """The notes and the printable answers refer to these particular observations."""
    try:
        groups = data["experiments"]
        require(isinstance(groups, list) and len(groups) == len(CASES), "Expected four sets of file reads.")
        expected = []
        for i, (hosts, runtime, isolation) in enumerate(CASES):
            rows = []
            for j, mode in enumerate(MODES):
                start = f"2026-12-15T{STARTS[i][j]}+00:00"
                n = [12, 12 if isolation == "link_cut" else 2, 7, 12, 2][j]
                logged = [0, 0, 7, 12, 0][j]
                row = dict(
                    mode=mode, started=start, visible_ids=IDS[:logged], b_before=IDS[:2],
                    a_after=IDS, b_after=[IDS[:n], IDS[:n]],
                )
                if i == 2:
                    exit_code = int(n < len(IDS))
                    row.update(
                        collector_exits=[exit_code, 2, 2, exit_code],
                        collector_success=[True, False, False, True],
                    )
                    if mode != "live":
                        row.update(stop_exit=0 if mode == "stop" else 137, offline_missing=10, b_write_denied=True)
                rows.append(row)
            expected.append(dict(hosts=hosts, runtime=runtime, isolation=isolation, runs=rows))
        require(
            exact(data, dict(schema=1, source=pin["commit"], image=pin["image"], experiments=expected)),
            "Review the paired file scans, log counts and answers against the new recording.",
        )
        return groups
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Incomplete SeaweedFS comparison record.") from exc
