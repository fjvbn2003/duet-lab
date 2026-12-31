"""A printable, script-independent view of already validated recordings."""

from html import escape
from pathlib import Path

HERE = Path(__file__).parent
NAMES = {
    "valkey": "Valkey",
    "postgres": "PostgreSQL",
    "mariadb": "MariaDB",
    "seaweedfs": "SeaweedFS",
    "clickhouse": "ClickHouse",
    "etcd": "etcd",
}


def text(en, ko):
    return f'<span lang="en">{escape(en)}</span> <span lang="ko">{escape(ko)}</span>'


def partition(run):
    # validate() has checked all three pairs for every engine, in this order.
    labels = [("Before", "단절 전"), ("Link cut", "단절 중"), ("Link back", "재연결 후")]
    stages = []
    for step, label in zip(run["steps"], labels):
        different = step["a"] != step["b"]
        line = "cut" if different else "intact"
        stages.append(
            f'<li class="reading-{line}"><p>{text(*label)}</p>'
            f'<div class="reading-pair"><b>A <strong>{escape(step["a"])}</strong></b>'
            '<i aria-hidden="true"></i>'
            f'<b>B <strong>{escape(step["b"])}</strong></b></div></li>'
        )
    return (
        text("A had v2. B still had v1.", "A에서는 v2, B에서는 아직 v1"),
        text(
            "We wrote v2 to A while the link was down. A read from B still returned v1.",
            "연결이 끊긴 동안 A에 v2를 썼습니다. B에서 읽은 값은 여전히 v1이었습니다.",
        ),
        stages, labels, "steps", "elapsed_ms",
        text("Elapsed time at each check (ms)", "각 확인 시점까지의 경과 시간(ms)"),
        text(
            "Each time runs from the first write attempt to a matching observation, including polling. "
            "The final check ran afterwards. One test value cannot establish service downtime.",
            "각 칸은 첫 쓰기 시도부터 조건에 맞는 값을 읽을 때까지 잰 시간입니다. 반복 점검 시간도 들어 있습니다. "
            "최종 검사는 마지막 관측 뒤에 실행했습니다. 값 한 건으로 서비스 중단 시간을 알 수 없습니다.",
        ),
    )


def recovery(drill):
    # Both restored copies are compared with the same four receipts.
    total = drill["acknowledged"]
    labels = [("First backup", "첫 백업"), ("Later backup", "두 번째 백업")]
    stages = []
    for copy, label in zip(drill["restores"], labels):
        n = copy["records"]
        bars = "".join('<i></i>' if i < n else '<i class="absent"></i>' for i in range(total))
        stages.append(
            f'<li><p>{text(*label)}</p><div class="reading-score">'
            f'<strong>{n} / {total}</strong><div aria-hidden="true">{bars}</div></div></li>'
        )
    return (
        text("The first backup held only two of four writes.", "첫 백업에는 두 건만 있었습니다"),
        text(
            "The app recorded four successful writes. Two arrived after the first backup. "
            "The later restore matched all four receipts.",
            "앱이 성공으로 기록한 네 건 중 두 건은 첫 백업을 마친 뒤에 들어왔습니다. "
            "두 번째 백업을 복원하니 네 건 모두 일치했습니다.",
        ),
        stages, labels, "restores", "restore_ms",
        text("Time to restore each copy (ms)", "각 사본을 복원하는 데 걸린 시간(ms)"),
        text(
            "These isolated restores used synthetic data. Times include starting and removing the "
            "test containers. Measure service recovery separately with the application.",
            "시험용 데이터를 격리 환경에서 복원했습니다. 컨테이너를 띄우고 지운 시간도 들어 있습니다. "
            "서비스가 언제 돌아왔는지는 앱에서 별도로 확인하세요.",
        ),
    )


def sheet(data):
    if "drills" in data:
        runs, describe = data["drills"], recovery
    else:
        runs, describe = data["runs"], partition
    title, lead, stages, labels, group, field, caption, note = describe(runs[0])
    columns = "".join(f'<th scope="col">{text(*label)}</th>' for label in labels)
    rows = []
    for run in runs:
        engine = run["engine"]
        cells = "".join(
            '<td>' + f'{step[field]:,}'.replace(",", ",<wbr>") + "</td>" for step in run[group]
        )
        rows.append(
            f'<tr data-engine="{escape(engine)}"><th scope="row">{NAMES[engine]}</th>{cells}</tr>'
        )
    return f'''<section id="readings" aria-labelledby="reading-title">
 <div class="reading-actions" hidden>
  <button type="button" id="back-to-replay">{text("Back to replay", "실습으로 돌아가기")}</button>
  <button type="button" id="print-readings">{text("Print this table", "표 인쇄")}</button>
 </div>
 <h1 id="reading-title">{title}</h1>
 <p class="reading-lead">{lead}</p>
 <ol class="reading-stages">{"".join(stages)}</ol>
 <table id="read-table">
  <caption>{caption}</caption>
  <thead><tr><th scope="col">{text("Engine", "엔진")}</th>{columns}</tr></thead>
  <tbody>{"".join(rows)}</tbody>
 </table>
 <p class="reading-note">{note}</p>
 <p class="reading-stop">{text(
        "Keep automatic promotion off. Before switching writers, "
        "an operator must verify that the old writer is isolated and check both copies against client receipts.",
        "자동 승격은 꺼 두세요. 쓰기 노드를 바꾸기 전에 "
        "운영자가 기존 노드의 격리를 확인하고 두 사본을 앱의 성공 기록과 대조해야 합니다.",
    )}</p>
</section>'''


def assemble(template):
    """Only fixed code and labels go into the template before its CSP hashes are computed."""
    parts = {
        "STYLE": (HERE / "readings.css").read_text(encoding="utf-8"),
        "SCRIPT": (HERE / "readings.js").read_text(encoding="utf-8"),
        "BUTTON": (
            '<button type="button" id="show-readings" aria-controls="readings">'
            + text("View all readings", "전체 기록 보기") + "</button>"
        ),
    }
    for name, value in parts.items():
        token = "@@READING_" + name + "@@"
        if template.count(token) != 1:
            raise ValueError("Review the reading view template.")
        template = template.replace(token, value)
    if template.count("@@READINGS@@") != 1:
        raise ValueError("Expected one static summary.")
    return template
