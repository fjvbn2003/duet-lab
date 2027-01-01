(() => {
  "use strict";

  const programs = @@PROGRAMS@@;
  const byId = id => document.getElementById(id);
  const language = byId("korean");
  const file = byId("file");
  const clear = byId("clear");
  const result = byId("result");
  const warning = byId("warning");
  const locationURL = new URL(location.href);
  const query = locationURL.searchParams;
  const steps = Array.from(document.querySelectorAll('input[name="step"]'));
  const local = [...document.querySelectorAll("a[data-local]")].map(a => [a, a.getAttribute("href")]);
  const messages = {
    reading: ["Reading the program…", "실행 파일을 읽는 중입니다."],
    size: ["Choose a nonempty program no larger than 1 MiB.", "비어 있지 않은 1 MiB 이하의 실행 파일을 고르세요."],
    unknown: [
      "No executable matches. Check the path and the source of this copy before running it.",
      "일치하는 실행 파일이 없습니다. 실행하기 전에 경로와 파일 출처를 확인하세요.",
    ],
    error: ["Could not read this copy. Try a local file or use the CLI.", "읽지 못했습니다. 로컬 사본이나 아래 명령을 쓰세요."],
    unavailable: ["This browser cannot check files offline. Use the CLI below.", "이 브라우저에서는 파일 대조를 지원하지 않습니다. 아래 명령을 쓰세요."],
  };
  let request = 0;
  let state = "";
  let row;

  function show(key, record) {
    state = key;
    row = record;
    const ko = language.checked;
    result.replaceChildren();
    warning.hidden = !row?.warn;
    clear.hidden = !key || key === "unavailable";
    if (row) {
      const name = document.createElement("strong");
      name.textContent = row.tool;
      const list = document.createElement("ul");
      for (const [label, commit] of Object.entries(row.refs)) {
        const item = document.createElement("li");
        const link = document.createElement("a");
        link.textContent = label + " · " + commit.slice(0, 10);
        link.href = "https://github.com/fjvbn2003/" + row.tool + "/tree/" + commit;
        item.append(link);
        list.append(item);
      }
      result.append(name, ko ? " 실행 파일과 일치하는 기록" : " matches these records", list);
    } else if (key) {
      result.textContent = messages[key][Number(ko)];
    }
  }

  function update() {
    const ko = language.checked;
    const lang = ko ? "ko" : "en";
    document.documentElement.lang = lang;
    document.title = document.querySelector("h1 [lang=" + lang + "]").textContent + " · Duet Lab";
    for (const [link, href] of local) {
      const [path, section] = href.split("#");
      link.href = path + "?lang=" + lang + (section ? "#" + section + (ko ? "-KO" : "") : "");
    }
    query.set("lang", lang);
    query.set("step", steps.find(radio => radio.checked).value);
    locationURL.hash = location.hash;
    try {
      history.replaceState(null, "", locationURL);
    } catch {
      // Some browsers disallow query changes when the guide is opened from disk.
    }
  }

  // The selection stays in memory only. A late read must never replace a newer result.
  file.addEventListener("change", async () => {
    const id = ++request;
    const selected = file.files[0];
    file.value = "";
    if (!selected) return show("");
    if (!selected.size || selected.size > @@MAX@@) return show("size");
    show("reading");
    try {
      const bytes = await selected.arrayBuffer();
      if (id !== request) return;
      if (bytes.byteLength !== selected.size) return show("error");
      const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
      if (id !== request) return;
      const key = Array.from(digest, b => b.toString(16).padStart(2, "0")).join("");
      if (programs[key]) show("matched", programs[key]);
      else show("unknown");
    } catch {
      if (id === request) show("error");
    }
  });
  clear.addEventListener("click", () => {
    request++;
    show("");
    file.focus();
  });
  language.checked = query.get("lang") === "ko";
  const chosen = steps.find(radio => radio.value === query.get("step"));
  if (chosen) chosen.checked = true;
  steps.forEach(radio => radio.addEventListener("change", update));
  language.addEventListener("change", () => {
    update();
    show(state, row);
  });
  if (window.crypto?.subtle && window.File?.prototype.arrayBuffer) byId("picker").hidden = false;
  else show("unavailable");
  update();
})();
