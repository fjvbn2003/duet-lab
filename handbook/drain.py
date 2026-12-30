"""A separate experiment on two fresh PostgreSQL databases, without the proxy."""
import json
from hashlib import sha256
from html import escape

from .sources import OWNER, ROOT, require

EXAMPLE = ROOT / "examples/approved_route"
PHASES = [
    ("after_revoke_before_commit", "권한을 회수했다", "Revoke writes"),
    ("committed_and_replicated_connection_idle", "2번을 커밋하고 복제를 기다렸다", "Commit 2 and wait for B"),
    ("connection_closed", "앱 연결을 닫았다", "Disconnect"),
    ("new_connection_after_check", "다시 접속했다", "Reconnect"),
    ("closed_again", "다시 닫았다", "Disconnect again"),
]


def validate(proxy, reports):
    require(reports.get("pgduet") == proxy["pgduet"], "Repeat both experiments with the same pgduet.")
    require(reports.get("script_sha256") == sha256((EXAMPLE / "check_drain.py").read_bytes()).hexdigest(),
            "Rerun check_drain.py on both PostgreSQL versions.")
    runs = reports.get("runs")
    require(isinstance(runs, list) and len(runs) == 2, "Expected two order experiments.")
    for run, server, image in zip(runs, proxy["runs"], proxy["images"]):
        require(run.get("version") == server["version"] and run.get("driver") == proxy["driver"]
                and run.get("image") == image and run.get("foreign_keys") is True,
                "Check the image, PostgreSQL, Psycopg and foreign keys.")
        require(run.get("pgduet_sha256") == "7ce84c87ff8ab8b910a2c2ec1729cc55e31e2a0ac8b23033f162c4b6acfeed69",
                "Check the pgduet binary in both trials.")
        stages = run.get("stages")
        require(isinstance(stages, list) and len(stages) == len(PHASES), "Expected five observations.")
        for index, (phase, sessions) in enumerate(zip(PHASES, [1, 1, 0, 1, 0])):
            ids = [1, 2] if index else [1]
            expected = {
                "phase": phase[0], "writer_none_healthy": True, "drain_healthy": not sessions,
                "drain_reasons": ["a_app_sessions"] if sessions else [],
                "order_3_insert_sqlstate": {"A": "42501", "B": "42501"},
                "login_sessions": {"A": sessions, "B": 0}, "visible_orders": {"A": ids, "B": ids},
            }
            require(json.dumps(stages[index], sort_keys=True) == json.dumps(expected, sort_keys=True),
                    "Recheck grants, connections, fresh inserts and orders at " + phase[0])
    return runs[0]["stages"]


def render(lang, stages, readme):
    def t(ko, en):
        return ko if lang == "ko" else en

    rows = []
    for (_, ko, en), sample in zip(PHASES, stages):
        sessions = sample["login_sessions"]["A"]
        passed = sample["drain_healthy"]
        state = t("통과", "Pass") if passed else t("보류", "Hold")
        orders = " ".join(f'<span>{number}</span>' for number in sample["visible_orders"]["A"])
        rows.append(
            f'<tr><th scope="row">{escape(t(ko, en))}</th><td>{orders}</td>'
            f'<td>{sessions}</td><td class="{"pass" if passed else "hold"}">{state}</td></tr>'
        )
    guide = OWNER + "/pgduet/blob/main/docs/" + t("drain.ko.md", "drain.md")
    example = readme + t("#권한-회수-뒤에-커밋하기", "#commit-after-revoking-access")
    return f'''<section class="notes late" id="drain-{lang}">
<h2>{t("권한을 회수했는데 주문이 늘어날 수 있을까?", "Can another order land after we revoke writes?")}</h2>
<p>{t("이번에는 프록시 없이 새 DB 두 대에서 시작합니다. A와 B에는 1번 주문이 있습니다. 앱이 A에서 2번을 입력한 직후, 커밋하기 전에 관리자가 쓰기 권한을 회수했습니다.",
"Start again with two fresh databases and no proxy. Both show order 1. The app inserts order 2 on A. Before it commits, an administrator revokes write access.")}</p>
<p>{t("새 연결에서 3번 주문을 넣어 보니 두 곳 모두 거절했습니다. 앱이 원래 연결에서", "Both nodes reject a new order 3 on a fresh connection. What if the original connection sends")}
<code>COMMIT</code>{t("을 보내면 어떻게 될까요?", "?")}</p>
<details class="after-revoke">
<summary>{t("다른 연결에서 읽은 주문 번호 보기", "See the orders from another connection")}</summary>
<p>{t("2번은 A에 저장되고 B에도 복제됐습니다. 커밋을 끝낸 앱은 여전히 A에 연결돼 있었습니다.",
"Order 2 reached A and replicated to B. The app stayed connected to A after committing.")}</p>
<table>
<caption>{t("PostgreSQL 16.16과 19.0에서 같은 결과가 나왔습니다. B에 남은 앱 연결은 매번 0개였습니다.",
"We saw the same results on PostgreSQL 16.16 and 19.0. B had no app sessions at any check.")}</caption>
<thead><tr><th scope="col">{t("A에서 한 일", "Action on A")}</th><th scope="col">{t("양쪽 주문", "Orders on both")}</th>
<th scope="col">{t("A의 앱 연결", "App sessions on A")}</th><th scope="col">{t("추가 검사", "Drain check")}</th></tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
<p>{t("권한 검사", "The grants check")} <code>--writer none</code>{t("은 매번 통과했습니다.", " passed every time.")}
{t("추가 검사", "The extra check")} <code>--check-drain</code>{t("는 앱이 재접속하자 다시 실패했습니다. 주문 번호는 그대로입니다. 재접속을 막은 뒤 앱의 응답 기록을 양쪽과 대조하세요.",
" failed as soon as the app reconnected. The orders stayed the same. Block reconnects and compare the app’s receipts with both copies.")}</p>
<p class="links"><a href="{example}">{t("임시 DB 두 대에서 재현하기", "Repeat on a disposable pair")} ↗</a>
<a href="{guide}">{t("남은 연결을 세는 SQL", "Count remaining connections in SQL")} ↗</a></p>
</details></section>'''


def compare(proxy, stored, reports):
    """The Docker image ID is local to the platform. Check every observation."""
    import re

    validate(proxy, stored)
    require(len(reports) == 2 and all(isinstance(row, dict) for row in reports),
            "Provide both runs, PostgreSQL 16 first.")
    ids = [row.get("image") for row in reports]
    require(all(isinstance(value, str) and re.fullmatch("sha256:[0-9a-f]{64}", value) for value in ids)
            and ids[0] != ids[1], "Expected distinct PostgreSQL image IDs.")
    for actual, expected in zip(reports, stored["runs"]):
        sample = dict(actual, image=expected["image"])
        require(json.dumps(sample, sort_keys=True) == json.dumps(expected, sort_keys=True),
                "The five observations changed on PostgreSQL " + expected["version"])


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Compare the five observations for each version.")
    parser.add_argument("reports", type=Path, nargs=2, metavar="REPORT")
    args = parser.parse_args()
    try:
        compare(json.loads((EXAMPLE / "observed.json").read_bytes()),
                json.loads((EXAMPLE / "drain.json").read_bytes()),
                [json.loads(path.read_bytes()) for path in args.reports])
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("Five matching drain checks on PostgreSQL 16.16 and 19.0.")
