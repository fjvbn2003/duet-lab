"""Replay the two file sizes and three refused puts from a quota incident."""

import hashlib
import json
from pathlib import Path

from .sources import OWNER, require

SOURCE = Path(__file__).with_suffix(".json")
FINGERPRINT = "4a4a4279959dc4a4b300c73041c4706d70d9e68c9cd4c8f2fa568c3fad59d99b"


def checked(data):
    error = "Check both file sizes, the marker and all three reads on each member."
    require(isinstance(data, dict) and data.get("members") == 2, error)
    for field in ("before", "after", "status", "check", "check_after"):
        require(isinstance(data.get(field), dict), error)
    before, after = data["before"], data["after"]
    require(data.get("alarm_before") == ["b"] and data.get("alarm_cleared") == [], error)
    require(data.get("alarm_after") == ["b"] and data.get("quota") == 16 * 1024**2, error)
    for point in (before, after):
        values = [point.get(k) for k in ("in_use", "a_file", "b_file", "revision")]
        require(all(type(n) is int and n > 0 for n in values), error)
        require(point["in_use"] == point["a_file"] < data["quota"] < point["b_file"], error)
    require(before["b_file"] == after["b_file"] and after["revision"] == before["revision"] + 1, error)
    require(data["check"].get("exit") == data["status"].get("exit") == 0, error)
    require(data["status"].get("canary") is True and data["status"].get("writes") == 1, error)
    require(data["check_after"].get("reasons") == ["endpoint_error"], error)
    require(data.get("order_42_on_both") is True and data.get("order_42_still_on_both") is True, error)
    require(data.get("orders") == [
        {"order": n, "response": "no space", "values": [None, None]} for n in (43, 44, 45)
    ], error)
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(canonical).hexdigest() == FINGERPRINT, error)
    return data


def kib(value):
    return f"{value // 1024:,}"


def chart(t, step, point, quota):
    """Use the same 18 MiB scale throughout. One SVG unit represents 16 KiB."""
    used, limit = point["in_use"] // 16384, quota // 16384
    bars = []
    for node in "ab":
        size = point[node + "_file"]
        length = size // 16384
        stripe = ""
        if length > limit:
            stripe = (f'<rect x="{limit}" y="12" width="{length - limit}" height="42" fill="#af4219"/>'
                      + "".join(f'<path d="M{x} 54l12-42" stroke="#ffdfc8" stroke-width="4"/>'
                                for x in range(limit + 3, length - 12, 12)))
        role = t("쓰기 노드", "Writer") if node == "a" else t("복제본", "Learner")
        bars.append(f'''<div class="space-node"><span><b>{node.upper()}</b> {role}</span>
<strong>{kib(size)} KiB</strong></div>
<svg aria-hidden="true" viewBox="0 0 1152 66" preserveAspectRatio="none">
<rect y="12" width="1152" height="42" fill="#e2eaf3"/>
<rect y="12" width="{length}" height="42" fill="#91b7ed"/>
<rect class="space-used" y="12" width="{used}" height="42" fill="#184ba7"/>
{stripe}<path d="M{limit} 0V66" stroke="#132945" stroke-width="1.8" vector-effect="non-scaling-stroke"/>
</svg>''')
    return f'''<figure class="space-chart" id="space-chart-{step}">
<figcaption><span>{t("파일 크기", "File size")}</span>
<span>{t("한도", "Quota")} {kib(quota)} KiB</span></figcaption>
{"".join(bars)}
<div class="space-key"><span>{t("양쪽 사용량", "In use on each")} <b>{kib(point["in_use"])} KiB</b></span>
<span>{t("B 초과분", "B over quota")} <b>{kib(point["b_file"] - quota)} KiB</b></span></div>
</figure>'''


def render(lang):
    data = checked(json.loads(SOURCE.read_bytes()))

    def t(ko, en):
        return ko if lang == "ko" else en

    steps = (
        ("check", "check", "before", "check", t("양쪽에서 42번을 읽었습니다", "Both copies held order 42"),
         t("복제 지연은 0이었습니다. 실제 사용량은 같았지만 B의 파일은 빈 페이지까지 합쳐 한도를 912 KiB 넘었습니다.",
           "Replication lag was zero. Both used the same space. Counting free pages, B’s file was 912 KiB over quota.")),
        ("status", "status", "after", "status", t("확인용 값을 쓰자 경보가 다시 울렸습니다", "One write brought back the alarm"),
         t("확인용 값이 B에 도착하면서 리비전이 129에서 130으로 바뀌었습니다. 명령은 정상으로 끝났습니다. 직후 경보 목록에 B의 <code>NOSPACE</code>가 보였습니다.",
           "The marker reached B. The revision advanced from 129 to 130. The command reported healthy, but B raised <code>NOSPACE</code> again.")),
        ("orders", t("주문", "Orders"), "after", "check_after", t("43·44·45번이 모두 거부됐습니다", "Orders 43, 44 and 45 were refused"),
         t("다음 점검에서는 <code>endpoint_error</code>가 나왔습니다. 이어서 보낸 세 주문은 A와 B 어디에도 없었습니다. 42번은 양쪽에 남았습니다.",
           "The next check returned <code>endpoint_error</code>. Neither copy held any of the three new orders. Both still held order 42.")),
    )
    controls, panels = [], []
    for n, (key, label, moment, command, title, note) in enumerate(steps, 1):
        selected = " checked" if n == 1 else ""
        controls.append(f'<input type="radio" name="space-step" id="space-{key}" '
                        f'aria-controls="space-scene-{key}"{selected}>'
                        f'<label for="space-{key}"><span>{n}</span> {label}</label>')
        point = data[moment]
        cmd = command.split("_")[0]
        result = data[command]["exit"]
        alarm = t("경보 없음", "Alarm clear") if n == 1 else "B · NOSPACE"
        panels.append(f'''<article id="space-scene-{key}">
{chart(t, key, point, data["quota"])}
<div class="space-log">
<p class="space-rev"><span>{t("리비전", "Revision")} {point["revision"]}</span><span>{alarm}</span></p>
<h3>{title}</h3><p>{note}</p>
<p class="space-exit"><code>etcdduet {cmd} --json</code><strong>{t("종료", "Exit")} {result}</strong></p>
</div></article>''')
    method = OWNER + "/duet-lab/blob/main/docs/validation" + t(".ko", "") + ".md#etcd-space"
    evidence = OWNER + "/duet-lab/blob/main/handbook/etcd_space.json"
    return f'''<section id="etcd-space" aria-labelledby="space-title">
<p class="space-byline">etcdduet RC2 · etcd {data["engine"]}</p>
<h2 id="space-title">{t("점검은 통과했는데 43번은 왜 거부됐을까요?", "Two successful checks. Why did order 43 fail?")}</h2>
<p>{t("A의 파일만 줄이고 용량 경보를 지웠습니다. 한 대의 Mac에서 실행한 두 노드의 기록을 차례로 살펴보세요.",
       "Replay two processes on one Mac. We had just shrunk A’s file and cleared the space alarm. B still had its original file.")}</p>
<fieldset><legend>{t("기록을 볼 단계", "Replay a step")}</legend>
{"".join(controls)}<div class="space-scenes">{"".join(panels)}</div>
</fieldset>
<p class="space-hold"><strong>{t("쓰기를 보류하세요.", "Keep writes paused.")}</strong>
{t("한도는 파일 전체에 적용됩니다. 두 노드의 파일 크기와 경보를 확인하고 마지막으로 성공을 알린 주문까지 양쪽 기록을 대조하세요.",
   "The whole file counts against the quota. Check both file sizes and alarms, then reconcile both copies through the last order the app acknowledged.")}</p>
<p class="note"><a href="{method}">{t("시험 조건과 한계", "Method and limits")}</a> ·
<a href="{evidence}">{t("두 노드의 측정값", "Measurements from both nodes")}</a></p>
</section>'''
