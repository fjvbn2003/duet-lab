(() => {
  "use strict";

  const scenarios = JSON.parse(document.getElementById("scenarios").textContent);
  const $ = id => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const chosen = params.get("tool");
  let tool = Object.prototype.hasOwnProperty.call(scenarios, chosen) ? chosen : "sqliteduet";
  let lang = params.get("lang") === "ko" ? "ko" : "en";
  const t = (en, ko) => lang === "ko" ? ko : en;
  const text = (id, value) => { $(id).textContent = value; };
  const node = (parent, name, value, cls) => {
    const item = document.createElement(name);
    if (value !== undefined) item.textContent = value;
    if (cls) item.className = cls;
    parent.append(item);
    return item;
  };
  const measures = () => [
    ["lost", t("Missing requests", "누락 건수"), t("requests", "건")],
    ["rpo", t("Data gap · RPO", "데이터 공백 · RPO"), t("seconds", "초")],
    ["rto", t("Outage · RTO", "서비스 중단 · RTO"), t("seconds", "초")],
  ];
  const checks = () => [
    ["topology", t("Did you use exactly two service nodes in separate failure domains with automatic promotion off?",
      "서비스 노드 두 대를 독립된 장애 영역에 두고 자동 승격을 껐나요?")],
    ["build", t("Did you record the tested client and engine versions and digests on A and B?",
      "A와 B에서 시험한 도구와 엔진의 버전 및 해시를 기록했나요?")],
    ["isolation", t("Did you independently verify that the former writer could neither serve traffic nor restart?",
      "이전 쓰기 노드의 접속과 재기동이 모두 차단됐음을 별도 경로로 확인했나요?")],
    ["ledger", t("Did you reconcile both copies against independent receipts and resolve all uncertain results?",
      "독립된 성공 기록과 두 사본을 대조하고 결과가 불확실한 요청을 모두 확인했나요?")],
    ["scenario", t("Did you reproduce the selected fault and confirm that the reason to hold was resolved?",
      "선택한 장애를 재현하고 마지막에 위의 보류 사유가 해소됐는지 확인했나요?")],
    ["backup", t("Did you restore an independent backup to a new location and verify the application data?",
      "독립 보관한 백업을 새 경로에 복원하고 애플리케이션 데이터를 확인했나요?")],
    ["rollback", t("Did a second operator repeat recovery and rollback while preserving both originals?",
      "다른 운영자도 원본 두 개를 보존한 채 복구와 원복을 반복했나요?")],
    ["alert", t("Did the on-call operator receive the alert and the recovery notice without an automatic role change?",
      "당직자가 장애와 해제 알림을 받고 자동으로 역할이 바뀌지 않았음을 확인했나요?")],
  ];
  const outcomes = () => ({
    incomplete: t("Evidence missing", "확인 필요"),
    invalid: t("Check the numbers", "입력값 확인"),
    hold: t("Hold recovery", "복구 보류"),
    review: t("Ready for review", "운영자 검토 필요"),
  });
  const answers = () => ({
    open: t("Unknown", "미확인"),
    yes: t("Verified", "확인"),
    no: t("Failed", "실패"),
  });
  const reject = () => t("Enter a whole number from 0 to 999999999.", "0부터 999999999까지 정수로 입력하세요.");
  const countError = () => t("Use at least one acknowledged test request.", "성공 응답을 받은 시험 요청이 한 건 이상 필요합니다.");
  const lostError = () => t("Missing requests cannot exceed acknowledgements.", "누락 건수가 성공 응답 건수보다 많습니다.");
  const limitName = () => t("Limit", "허용 한도");
  const observedName = () => t("Observed", "실측값");
  const countName = () => t("Acknowledged requests", "성공 응답 건수");
  const warning = () => t("Keep writes paused. Only the operator can authorize recovery. This sheet never approves promotion.",
    "쓰기 차단을 유지하세요. 운영자만 복구를 승인합니다. 이 기록으로 승격할 수 없습니다.");

  function makeControls() {
    for (const name of Object.keys(scenarios)) node($("tool"), "option", name).value = name;
    for (const [key] of measures()) {
      const row = node($("measures"), "div", undefined, "metric");
      const label = node(row, "div", undefined, "metric-label");
      node(label, "strong").id = key + "-label";
      node(label, "small").id = key + "-unit";
      for (const role of ["limit", "observed"]) {
        const cell = node(row, "label", undefined, "number-cell");
        node(cell, "span").id = key + "-" + role + "-name";
        const input = node(cell, "input");
        input.id = key + "-" + role;
        input.type = "text";
        input.inputMode = "numeric";
        input.autocomplete = "off";
        input.setAttribute("aria-describedby", "measure-help " + key + "-error");
      }
      node(row, "div", undefined, "error").id = key + "-error";
    }
    for (const [key] of checks()) {
      const field = node($("checks"), "fieldset");
      node(field, "legend").id = key + "-label";
      const options = node(field, "div", undefined, "options");
      for (const value of Object.keys(answers())) {
        const label = node(options, "label");
        const input = node(label, "input");
        input.type = "radio";
        input.name = key;
        input.value = value;
        input.defaultChecked = value === "open";
        node(label, "span").id = key + "-" + value;
      }
    }
  }

  // Keep blanks distinct from zero. Never include free-form input in a report.
  function read(id) {
    const input = $(id);
    const raw = input.value;
    const value = /^(0|[1-9][0-9]{0,8})$/.test(raw) ? Number(raw) : null;
    const error = value === null && raw !== "" ? reject()
      : id === "accepted" && value === 0 ? countError() : "";
    input.setAttribute("aria-invalid", String(Boolean(error)));
    return { value, error };
  }

  // Durations are measured on one clock. A successful probe and the first
  // observed failure may only bracket the start of the interruption.
  const marks = () => [
    ["point", t("Last consistent recovery point", "일관된 복구본의 기준 시각")],
    ["earliest", t("Earliest possible interruption", "중단 시작 범위 · 이른 쪽")],
    ["latest", t("Latest possible interruption", "중단 시작 범위 · 늦은 쪽")],
    ["restored", t("Service criteria verified", "서비스 복구 기준 확인 시각")],
  ];
  const timed = () => !$("clock").hidden;
  const rounded = () => t("Rounded upper bound", "상한 올림");
  const seconds = ms => String(ms / 1000);

  function showClock(active) {
    $("clock").hidden = !active;
    $("clock-mode").setAttribute("aria-expanded", String(active));
    $("clock-inputs").replaceChildren();
    if (active) {
      for (const [key] of marks()) {
        const label = node($("clock-inputs"), "label");
        node(label, "span").id = key + "-name";
        const input = node(label, "input");
        input.type = "text";
        input.id = key;
        input.spellcheck = false;
        input.autocomplete = "off";
        input.setAttribute("autocapitalize", "off");
        input.setAttribute("aria-describedby", "clock-help clock-format clock-error");
      }
    }
    for (const key of ["rpo", "rto"]) {
      const observed = $(key + "-observed");
      observed.readOnly = active;
      observed.value = "";
    }
    text("clock-error", "");
    $("clock-results").hidden = true;
  }

  function utc(raw) {
    // Reject offsets, invalid calendar dates and midnight rollover. Subtract
    // integer milliseconds first, before rounding the final upper bound.
    const match = /^([1-9][0-9]{3}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,3}))?Z$/.exec(raw);
    if (!match) return null;
    const stamp = match[1] + "." + (match[2] || "").padEnd(3, "0") + "Z";
    const ms = Date.parse(stamp);
    return Number.isFinite(ms) && new Date(ms).toISOString() === stamp ? ms : null;
  }

  function measureClock() {
    if (!timed()) return null;
    const inputs = marks().map(([key]) => $(key));
    inputs.forEach(input => input.setAttribute("aria-invalid", "false"));
    const times = inputs.map(input => utc(input.value));
    const issue = inputs.findIndex((input, i) => input.value && times[i] === null);
    if (issue >= 0) return {
      focus: inputs[issue],
      error: t("Use a valid UTC date ending in Z, with up to three decimal places.",
        "Z로 끝나는 UTC 날짜와 시각을 입력하세요. 초는 소수 셋째 자리까지 적을 수 있습니다."),
    };
    const absent = times.indexOf(null);
    if (absent >= 0) return { focus: inputs[absent] };
    const [point, first, last, end] = times;
    const reversed = times.findIndex((value, i) => i && value < times[i - 1]);
    if (reversed >= 0) return {
      focus: inputs[reversed - 1],
      error: t("Check the order of these two times", "두 시각의 순서를 확인하세요") +
        " · " + marks()[reversed - 1][1] + " → " + marks()[reversed][1],
    };
    const rpo = [first - point, last - point];
    const rto = [end - last, end - first];
    if (Math.max(rpo[1], rto[1]) > 999999999000) return {
      focus: inputs[rpo[1] > 999999999000 ? 0 : 3],
      error: t("Each duration must fit in 999999999 seconds.", "각 구간은 999999999초 이내여야 합니다."),
    };
    return { rpo, rto, span: end - point, width: last - first };
  }

  function timingNote(clock) {
    if (!clock) return "";
    if (clock.focus) return t("UTC calculation incomplete.", "UTC 시각 계산 미완료");
    const range = ([lo, hi]) => (lo === hi ? seconds(lo) : seconds(lo) + "–" + seconds(hi)) + t(" s", "초");
    return t("Data gap ", "데이터 공백 ") + range(clock.rpo) + t(" · Outage ", " · 중단 ") + range(clock.rto) +
      t(" · Upper bounds rounded up for comparison.", " · 각 상한을 초 단위로 올려 비교했습니다.");
  }

  function updateClock(clock) {
    if (!clock) return;
    for (const key of ["rpo", "rto"]) {
      $(key + "-observed").value = clock.focus ? "" : String(Math.ceil(clock[key][1] / 1000));
    }
    if (clock.error) clock.focus.setAttribute("aria-invalid", "true");
    text("clock-error", clock.error || "");
    $("clock-results").hidden = Boolean(clock.focus);
    text("clock-ranges", timingNote(clock));
    if (clock.focus) return;
    const x = ms => clock.span ? 500 * ms / clock.span : 0;
    const first = x(clock.rpo[0]);
    const last = x(clock.rpo[1]);
    $("clock-gap").setAttribute("width", first);
    $("clock-delay").setAttribute("x", last);
    $("clock-delay").setAttribute("width", x(clock.rto[0]));
    $("clock-window").setAttribute("transform", "translate(" + first + " 0)");
    for (const key of ["clock-band", "clock-stripes"]) $(key).setAttribute("width", last - first);
    text("clock-caption", clock.width ?
      t("Top · data gap. Bottom · service interruption. The striped " + seconds(clock.width) +
        " s can count toward either limit. Do not add the upper bounds.",
        "위는 데이터 공백, 아래는 서비스 중단입니다. 빗금 " + seconds(clock.width) +
        "초는 어느 쪽에든 포함될 수 있어 두 상한을 더하면 안 됩니다.") :
      t("Top · data gap. Bottom · service interruption. The start time is exact.",
        "위는 데이터 공백, 아래는 서비스 중단입니다. 입력한 중단 시각이 같습니다."));
  }

  function assess() {
    const clock = measureClock();
    updateClock(clock);
    const accepted = read("accepted");
    text("count-error", accepted.error);
    const faults = [];
    const unknown = [];
    const problems = [];
    if (clock?.error) problems.push(clock.error);
    if (accepted.error) problems.push(countName());
    else if (accepted.value === null) unknown.push(countName());
    const rows = measures().map(([key, title, unit]) => {
      const bound = read(key + "-limit");
      const actual = read(key + "-observed");
      if (key === "lost" && accepted.value > 0 && actual.value > accepted.value) {
        actual.error = lostError();
        $("lost-observed").setAttribute("aria-invalid", "true");
      }
      const error = actual.error || bound.error;
      text(key + "-error", error);
      let status;
      if (error) {
        problems.push(title);
        status = "invalid";
      } else if (bound.value === null || actual.value === null) {
        unknown.push(title);
        status = "incomplete";
      } else if (actual.value > bound.value) {
        faults.push(title);
        status = "hold";
      } else {
        status = "within";
      }
      const range = clock?.[key];
      const uncertain = status === "hold" && range && range[0] <= 1000 * bound.value;
      return { key, title, unit, bound, actual, status, uncertain, range };
    });
    const records = checks().map(([key, label]) => {
      const value = $("sheet").elements.namedItem(key).value;
      if (value === "no") faults.push(label);
      else if (value !== "yes") unknown.push(label);
      return { key, label, value };
    });
    const confirmed = records.filter(c => c.value === "yes").length;
    const state = problems.length ? "invalid" : faults.length ? "hold" : unknown.length ? "incomplete" : "review";
    return { accepted, clock, rows, records, confirmed, faults, problems, unknown, state };
  }

  function describe(row) {
    if (row.status === "invalid") return t("Invalid", "입력 오류");
    if (row.status === "incomplete") return t("Pending", "미입력");
    if (row.uncertain) return t("Uncertain", "판단 보류");
    if (row.range && (row.range[0] !== row.range[1] || row.range[1] % 1000)) {
      return row.status === "hold" ? t("Over limit", "한도 초과") : t("Within limit", "한도 이내");
    }
    const margin = row.actual.value - row.bound.value;
    if (margin === 0) return t("At limit", "한도와 같음");
    const value = Math.abs(margin);
    const english = row.key === "lost" ? String(value) : value + " s";
    return margin > 0 ? t(english + " over", value + row.unit + " 초과")
      : t(english + " below", value + row.unit + " 여유");
  }

  function target(s) {
    for (const status of ["invalid", "hold", "incomplete"]) {
      if ((status === "invalid" && s.accepted.error) ||
          (status === "incomplete" && s.accepted.value === null)) return $("accepted");
      if (status === "invalid" && s.clock?.error) return s.clock.focus;
      const row = s.rows.find(r => r.status === status);
      if (row) {
        const limit = status === "invalid" ? row.bound.error :
          status === "incomplete" && row.bound.value === null;
        if (!limit && s.clock && row.key !== "lost") {
          return s.clock.focus || $(row.key === "rpo" ? "latest" : "earliest");
        }
        return $(row.key + (limit ? "-limit" : "-observed"));
      }
      if (status !== "invalid") {
        const record = s.records.find(r => r.value === (status === "hold" ? "no" : "open"));
        if (record) return $("sheet").elements.namedItem(record.key)[0].closest("fieldset").querySelector(":checked");
      }
    }
    return null;
  }

  function update() {
    const s = assess();
    const next = s.problems.length ? t("Correct the highlighted fields.", "표시된 숫자를 고쳐 주세요.")
      : s.rows.some(r => r.uncertain) ? t("The possible duration crosses a limit. Narrow the interruption window and check the evidence.",
        "시간 범위가 한도에 걸칩니다. 중단 시각을 더 좁혀 보고 근거를 확인하세요.")
      : s.faults.length ? t("Review the failed checks and exceeded limits.", "실패한 항목과 초과한 수치를 점검하세요.")
      : s.unknown.length ? t("Complete the measurements and verify every check.", "실측값과 증거를 모두 확인하세요.")
      : t("All entries are within the stated limits. Review the evidence independently.", "작성한 수치는 한도 이내입니다. 근거 자료를 별도로 검토하세요.");
    const name = outcomes()[s.state];
    if ($("outcome").textContent !== name || $("next").textContent !== next) {
      $("verdict").dataset.state = s.state;
      text("outcome", name);
      text("next", next);
    }
    $("progress").replaceChildren();
    for (const record of s.records) {
      const block = node($("progress"), "span", "", record.value);
      block.setAttribute("aria-hidden", "true");
    }
    const summary = $("summary-lines");
    summary.replaceChildren();
    for (const row of s.rows) {
      const li = node(summary, "li", undefined, row.status);
      node(li, "span", row.title);
      node(li, "strong", describe(row));
    }
    const failed = s.records.filter(r => r.value === "no").length;
    const li = node(summary, "li", undefined, failed ? "hold" : "");
    node(li, "span", t("Checks verified", "확인한 항목"));
    node(li, "strong", s.confirmed + " / " + s.records.length +
      (failed ? t(" · " + failed + " failed", " · 실패 " + failed) : ""));
    $("resolve").hidden = !target(s);
    text("resolve", s.state === "incomplete" ? t("Go to first blank", "첫 미확인 항목 보기") :
      t("Find the first issue", "첫 문제 확인하기"));
    text("jump", name + "   ·   " + t("View result ↓", "결과 보기 ↓"));
    paper(s);
  }

  const value = x => x.error ? t("Invalid", "입력 오류") : x.value ?? t("Unknown", "미확인");

  function paper(s) {
    const container = $("paper");
    container.replaceChildren();
    const [event, stop] = scenarios[tool][lang];
    node(container, "p", "Duet Lab  /  " + tool + "  /  " + t("Private rehearsal", "비공개 훈련 기록"), "kicker");
    node(container, "h1", outcomes()[s.state]);
    node(container, "p", warning());
    const example = node(container, "section");
    node(example, "strong", event);
    node(example, "p", t("Hold if", "보류 사유") + " — " + stop);
    node(container, "h2", countName() + "   " + value(s.accepted));
    const table = node(container, "table");
    const top = node(node(table, "thead"), "tr");
    for (const title of [t("Measure", "항목"), limitName(), observedName(), t("Finding", "결과")])
      node(top, "th", title).scope = "col";
    const body = node(table, "tbody");
    for (const r of s.rows) {
      const line = node(body, "tr");
      node(line, "th", r.title + " (" + r.unit + ")").scope = "row";
      for (const cell of [value(r.bound), value(r.actual), describe(r)]) node(line, "td", cell);
    }
    if (s.clock) node(container, "p", timingNote(s.clock), "time-note");
    node(container, "h2", t("Checks verified", "확인한 항목") + "   " + s.confirmed + " / " + s.records.length);
    const list = node(container, "ul");
    for (const r of s.records) {
      const item = node(list, "li");
      node(item, "strong", answers()[r.value]);
      node(item, "span", r.label);
    }
    const sign = node(container, "section");
    node(sign, "p", t("Drill date, evidence reference and reviewer", "훈련 날짜, 근거 자료 번호, 검토자"));
    node(sign, "small", t("Keep this record with the approved versions and independent receipts.",
      "승인한 버전 정보와 독립 보관한 성공 기록을 함께 보존하세요."));
  }

  function report(s) {
    const [event, stop] = scenarios[tool][lang];
    return [
      "# Duet Lab · " + tool + " · " + t("Private rehearsal", "비공개 훈련 기록"),
      "", "**" + outcomes()[s.state] + "**", warning(), "",
      t("Test event", "시험할 사건") + " — " + event,
      t("Hold if", "보류 사유") + " — " + stop,
      "", countName() + " — " + value(s.accepted), "",
      ...s.rows.map(r => "- " + r.title + " (" + r.unit + ") · " + limitName() + " " + value(r.bound) +
        " · " + observedName() + " " + value(r.actual) + " · " + describe(r)),
      ...(s.clock ? ["", timingNote(s.clock)] : []),
      "", "## " + t("Evidence", "확인 기록"), "",
      ...s.records.map(r => "- " + answers()[r.value] + " — " + r.label),
      "", t("Self-reported test. Attach the version digests, clock readings, receipt comparison and independent review privately.",
        "직접 입력한 실습 결과입니다. 버전 해시, 측정 시각, 성공 기록 대조 결과와 독립 검토 기록은 비공개로 첨부하세요."),
      "",
    ].join("\n");
  }

  function render() {
    document.documentElement.lang = lang;
    document.title = t("Two-node recovery worksheet", "두 노드 복구 훈련표") + " · Duet Lab";
    text("title", t("Two-node recovery worksheet", "두 노드 복구 훈련표"));
    text("intro", t("Rehearse one failure with synthetic data. Compare the outcome with the limits your team agreed on.",
      "합성 데이터로 장애 한 가지를 재현하고 팀이 정한 허용 한도와 실측값을 비교합니다."));
    text("skip", t("Skip to result", "결과로 건너뛰기"));
    text("guide", t("Pilot guide ↗", "도입 시험 안내 ↗"));
    $("home").href = "index.html?lang=" + lang;
    $("guide").href = "guide.html?lang=" + lang + t("#Pilot", "#Pilot-KO");
    text("language", t("한국어", "English"));
    $("language").lang = t("ko", "en");
    text("choose", t("Choose a tool", "도구 선택"));
    $("tool").value = tool;
    text("picked", tool);
    const [event, stop] = scenarios[tool][lang];
    text("event", event);
    text("stop", stop);
    text("stop-label", t("Hold if", "보류 조건"));
    text("case", t("Read the case ↗", "사례 보기 ↗"));
    $("case").href = "cases/" + t("", "ko/") + tool + ".html";
    text("measure", t("Compare the measurements", "허용 한도와 실측값"));
    text("measure-help", t("Use whole numbers. Leave unknown values blank. Zero is a measurement.",
      "정수로 입력하세요. 모르는 값은 비워 두세요. 0은 측정값입니다."));
    text("count-label", countName());
    text("clock-mode", timed() ? t("Enter seconds manually", "초 단위로 직접 입력") :
      t("Calculate from UTC timestamps", "UTC 시각으로 계산"));
    if (timed()) {
      text("clock-help", t("Use one clock and one interruption. If its start is known, enter it twice. Leave unknown times blank.",
        "같은 시계로 기록한 한 번의 장애만 입력하세요. 시작 시각을 안다면 같은 값을 두 번 넣으세요. 모르면 비워 두세요."));
      text("clock-example", t("UTC example", "UTC 예시"));
      for (const [key, label] of marks()) text(key + "-name", label);
    }
    text("metric", t("Measure", "항목"));
    text("limit", limitName());
    text("observed", observedName());
    for (const [key, title, unit] of measures()) {
      text(key + "-label", title);
      text(key + "-unit", unit);
      text(key + "-limit-name", limitName());
      const label = timed() && key !== "lost" ? rounded() : observedName();
      if (timed() && key !== "lost") text(key + "-unit", unit + " · " + label);
      text(key + "-observed-name", label);
      $(key + "-limit").setAttribute("aria-label", title + " · " + limitName() + " (" + unit + ")");
      $(key + "-observed").setAttribute("aria-label", title + " · " + label + " (" + unit + ")");
    }
    text("definitions", t("How do I measure these?", "어떻게 측정하나요?"));
    $("explain").replaceChildren();
    for (const line of [
      t("Compare a separate log of accepted test requests with the restored data. If orders 42 and 43 succeeded but only 42 returned, enter 2 accepted and 1 missing.",
        "독립 보관한 성공 기록과 복원 데이터를 대조합니다. 주문 42와 43이 성공했는데 42만 복원됐다면 성공 2건, 누락 1건입니다."),
      t("RPO limits the data gap. Measure from the last verified, consistent recovery point to the outage. A count of missing requests cannot give you this duration.",
        "RPO는 허용하는 데이터 공백 시간입니다. 마지막으로 검증한 일관된 복구 시점부터 장애 발생까지 잽니다. 누락 건수만으로는 계산할 수 없습니다."),
      t("RTO limits the outage. Measure from interruption until the test service meets its agreed criteria. Include detection, operator response and application checks. Round measured times up to whole seconds.",
        "RTO는 허용하는 서비스 중단 시간입니다. 장애 발생부터 시험 서비스가 합의한 기준을 충족할 때까지 잽니다. 감지, 담당자 대응, 앱 확인을 포함합니다. 실측 시간은 초 단위로 올림하세요."),
    ]) node($("explain"), "p", line);
    text("review", t("Verify the evidence", "근거 자료 확인"));
    text("checks-help", t("Use the evidence from this drill only. Keep any unresolved result marked unknown.",
      "이번 훈련에서 확인한 내용만 선택하세요. 판단이 어려우면 미확인으로 두세요."));
    for (const [key, title] of checks()) {
      text(key + "-label", title);
      for (const [id, value] of Object.entries(answers())) text(key + "-" + id, value);
    }
    text("result-title", t("Drill result", "훈련 결과"));
    text("caution", warning());
    text("download", t("Save Markdown", "기록 저장 (.md)"));
    text("print", t("Print", "인쇄"));
    text("privacy", t("Entries stay in this tab. Nothing is uploaded or autosaved. Keep exports private.",
      "입력 내용은 전송하거나 자동 저장하지 않습니다. 내려받은 기록은 비공개로 보관하세요."));
    text("clear", t("Clear this record", "입력값 지우기"));
    text("restricted", t("Test environments only. Keep customer data and credentials out.", "시험 환경 전용입니다. 고객 정보나 인증 정보를 입력하지 마세요."));
    update();
  }

  function reset(nextTool) {
    const changed = Array.from($("sheet").querySelectorAll("input[type=text]")).some(i => i.value) ||
      checks().some(([name]) => $("sheet").elements.namedItem(name).value !== "open");
    if (changed && !confirm(t("Clear all measurements and checks? Save the current record first if needed.",
      "모든 측정값과 확인 기록을 지울까요? 필요한 기록은 먼저 저장하세요."))) {
      $("tool").value = tool;
      return;
    }
    tool = nextTool;
    $("sheet").reset();
    showClock(false);
    render();
  }

  makeControls();
  $("sheet").addEventListener("submit", event => event.preventDefault());
  $("sheet").addEventListener("input", event => {
    if (event.target !== $("tool")) update();
  });
  $("clock-mode").addEventListener("click", () => {
    const hasTimes = timed() ? marks().some(([key]) => $(key).value) :
      ["rpo", "rto"].some(key => $(key + "-observed").value);
    if (hasTimes && !confirm(t("Clear the current time entries? Limits and other fields stay in place.",
      "입력한 시각과 두 구간의 실측값을 지울까요? 한도와 다른 항목은 유지합니다."))) return;
    showClock(!timed());
    render();
    $(timed() ? "point" : "rpo-observed").focus();
  });
  $("tool").addEventListener("change", () => reset($("tool").value));
  $("language").addEventListener("click", () => {
    lang = t("ko", "en");
    render();
  });
  $("save").addEventListener("click", () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([report(assess())], { type: "text/markdown;charset=utf-8" }));
    a.download = "duet-" + tool + "-" + lang + ".md";
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  });
  $("clear").addEventListener("click", () => reset(tool));
  $("print").addEventListener("click", () => window.print());
  $("resolve").addEventListener("click", () => {
    const focus = target(assess());
    if (focus) {
      focus.focus({ preventScroll: true });
      focus.scrollIntoView({ block: "center" });
    }
  });
  const refreshPrint = () => paper(assess());
  window.addEventListener("beforeprint", refreshPrint);
  $("sheet").reset();
  render();
  $("app").hidden = false;
})();
