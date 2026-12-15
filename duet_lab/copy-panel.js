// Separate two-VM trial. A successful check of an older copy can coexist with newer writes.
const receiptWindow = JSON.parse(el("copy-data").textContent);
const checkpoints = {
  b_alone: ["A stopped", "A 중지"],
  before: ["A returns", "A 복귀"],
  after: ["Manual copy", "수동 복구"],
  after_b_restart: ["B restarted", "B 재시작"],
};
let phase = Object.hasOwn(checkpoints, params.get("phase")) ? params.get("phase") : "b_alone";

function showCopies() {
  const row = receiptWindow[phase];
  const labels = {
    b_alone: [
      "B passed all six checks against the approved copies. Each service had accepted another write on A after the copy. B lacked all six later writes.",
      "B의 사본 6개가 모두 승인 시점과 일치했습니다. 복사 후 A에서 서비스마다 쓰기 한 건이 더 성공했고, B에는 여섯 건이 모두 빠져 있었습니다.",
    ],
    before: [
      "The operator started the services on A in isolation. All 12 sampled operations were there. The old approvals could not be reused.",
      "운영자가 A를 격리한 채 서비스를 시작했습니다. 표본 12건이 A에 모두 남아 있었습니다. 이전 승인으로는 변경분을 복사할 수 없었습니다.",
    ],
    after: [
      "The operator reviewed the differences, approved the new copies and compared each ID and content on both nodes. The previous SQLite file and OCI image still passed their original checks.",
      "운영자가 차이를 검토하고 새 사본을 승인한 뒤 양쪽에서 ID와 내용을 대조했습니다. 이전 SQLite 파일과 OCI 이미지도 원래 기준으로 검사하면 여전히 통과했습니다.",
    ],
    after_b_restart: [
      "After restarting the four network services on B, all 12 sampled operations still matched both copies. The exercise kept application traffic closed throughout.",
      "B의 네트워크 서비스 네 개를 재시작한 뒤에도 양쪽에서 표본 12건이 모두 일치했습니다. 실험 내내 앱의 접근은 차단했습니다.",
    ],
  };
  text("copy-context", t("Separate test · Two VMs · Six tools", "별도 시험 · VM 2대 · 도구 6개"));
  text("copy-title", t("Did B receive the last write?", "마지막 쓰기까지 B에 도착했을까요?"));
  el("phases").setAttribute("aria-label", t("Recovery stage", "복구 단계"));
  for (const [name, words] of Object.entries(checkpoints)) {
    const button = el("phase-" + name);
    button.textContent = say(words);
    button.setAttribute("aria-pressed", phase === name);
  }
  text("count-client", t("Confirmed", "성공 응답"));
  text("count-a", t("Read on A", "A에서 확인"));
  text("count-b", t("Read on B", "B에서 확인"));
  text("seen-client", format(row.acknowledged));
  text("seen-a", row.a ? format(row.a.records) : "—");
  text("seen-b", format(row.b.records));
  text("verdict", say(labels[phase]));
  text("column-service", t("Service", "서비스"));
  text("column-first", t("Before copy", "복사 전 요청"));
  text("column-later", t("After copy", "복사 후 요청"));
  const applications = el("applications");
  applications.replaceChildren();
  const samples = [
    ["Git", "v1", "v2"],
    ["SQLite", "#1000", "#1001"],
    ["CouchDB", "shipped", "after"],
    ["NATS", "#1", "#4"],
    ["S3", "orders/42", "orders/43"],
    ["OCI", t("Image 1", "이미지 1"), t("Image 2", "이미지 2")],
  ];
  for (const [service, first, later] of samples) {
    const tr = document.createElement("tr");
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = service;
    tr.append(heading);
    for (const [sample, found] of [[first, true], [later, row.b.missing === 0]]) {
      const cell = document.createElement("td");
      const mark = document.createElement("span");
      mark.textContent = found ? "✓" : "×";
      mark.setAttribute("role", "img");
      mark.setAttribute("aria-label", found ? t("Found on B", "B에 있음") : t("Missing on B", "B에 없음"));
      cell.className = found ? "present" : "missing";
      cell.append(mark, sample);
      tr.append(cell);
    }
    applications.append(tr);
  }
  text("key-b", t(
    "✓ Found on B    × Missing on B. Two requests per service were sampled. A dash means a node was offline.",
    "✓ B에 있음   × B에 없음. 서비스마다 요청 두 건을 골랐습니다. 꺼진 노드는 —로 표시합니다.",
  ));
  text("copy-how", t("Reproduce with Git and SQLite ↗", "Git과 SQLite로 재현 ↗"));
  text("copy-evidence", t("View the recording ↗", "실험 기록 보기 ↗"));
  const base = "https://github.com/fjvbn2003/duet-lab/blob/main/";
  el("copy-how").href = base + "docs/" + t("copies.md", "copies.ko.md");
  el("copy-evidence").href = base + "examples/approved-copies.json";
}
for (const name of Object.keys(checkpoints)) {
  el("phase-" + name).onclick = () => {
    phase = name;
    draw();
  };
}
