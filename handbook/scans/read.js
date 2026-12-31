(() => {
  "use strict";
  const articles = [...document.querySelectorAll("main article")];
  const modes = ["live", "early", "partial", "late", "stop"];
  const local = location.protocol === "file:";
  let lang, mode, step, timer, paused = false;
  const active = () => articles.find(item => item.lang === lang);
  const live = (selector) => active().querySelector(selector);
  const t = (ko, en) => lang === "ko" ? ko : en;

  function address() {
    const params = new URLSearchParams(location.search);
    const hash = new URLSearchParams(location.hash.slice(1));
    const read = key => hash.get(key) ?? params.get(key);
    lang = ["ko", "en"].includes(read("lang")) ? read("lang") :
      (/^ko\b/i.test(navigator.language) ? "ko" : "en");
    mode = modes.includes(read("mode")) ? read("mode") : "early";
    step = ["0", "1", "2"].includes(read("step")) ? Number(read("step")) : 1;
  }

  function remember() {
    const params = new URLSearchParams({ lang, mode, step });
    try {
      history.replaceState(null, "", (local ? "#" : "?") + params);
    } catch {
      // File previews can disable access to history. Keep the controls usable.
    }
  }

  function stop(keep = false) {
    paused = keep;
    clearInterval(timer);
    timer = null;
  }

  function playLabel() {
    const button = live(".play");
    button.classList.toggle("playing", !!timer);
    button.querySelector("span").textContent = timer ? button.dataset.on :
      (paused ? button.dataset.resume : step === 2 ? button.dataset.again : button.dataset.off);
  }

  function summary() {
    if (step === 0) return t(
      "두 실험 모두 B에서 1번과 2번만 읽혔습니다. 각각 동기화와 통신을 재개하면 결과가 같을까요?",
      "B could read only files 1 and 2 in both trials. Will the two results still match after we resume?");
    if (mode === "early") return t(
      "직전 로그에 보인 파일 이름은 둘 다 0개였습니다. 통신을 끊은 실험에서 열 개가 더 읽혔습니다. 이유는 확인하지 못했습니다.",
      "Neither log showed a test filename just before the kill. B could read ten more files after the network cut than after the sync pause. We don’t know why.");
    if (mode === "stop") return t(
      "동기화를 멈춘 쪽에서 A의 종료 코드는 0이었습니다. 재시작 뒤 A에 12개가 남았지만 B에서는 1번과 2번만 읽혔습니다.",
      "With sync paused, A exited with code 0. After restart A retained all twelve files. B could read only 1 and 2.");
    if (mode === "live") return t(
      "A를 계속 켜 둔 경우입니다. 처음에 로그에서 파일 이름을 찾지 못했어도 B에서 12개를 모두 읽었습니다.",
      "A kept running. We initially saw no filenames in the log, yet B could read all twelve files in both trials.");
    if (mode === "partial") return t(
      "A의 로그에는 7번까지 있었습니다. B에서는 8번부터 12번까지 다섯 개를 읽지 못했습니다.",
      "A’s log listed files 1–7. B could not read files 8–12 in either trial.");
    return t(
      "12개 이름을 확인한 뒤 A를 강제 종료했습니다. 두 실험에서 B의 본문을 하나씩 읽어 12개를 모두 확인했습니다.",
      "We killed A after finding all twelve names in its log. We then read all twelve file bodies on B in each trial.");
  }

  function show(save = true) {
    document.documentElement.lang = lang;
    for (const article of articles) article.hidden = article.lang !== lang;
    document.title = active().dataset.title + " · Duet Lab";
    const radio = live('input[value="' + mode + '"]');
    radio.checked = true;
    for (const button of active().querySelectorAll("[data-index]")) {
      button.setAttribute("aria-pressed", String(Number(button.dataset.index) === step));
    }
    for (const cell of active().querySelectorAll("td[data-set]")) {
      cell.toggleAttribute("data-current", step > 0 && cell.dataset.mode === mode && Number(cell.dataset.set) >= 2);
    }
    const log = live(".log");
    const lines = [radio.parentElement.textContent, live('[data-index="' + step + '"]').textContent];
    for (const lane of active().querySelectorAll(".lane")) {
      const group = 2 + Number(lane.dataset.row);
      const cell = live('td[data-mode="' + mode + '"][data-set="' + group + '"]');
      const values = step ? JSON.parse(cell.dataset.scans)[step - 1] : JSON.parse(cell.dataset.before);
      const logged = JSON.parse(cell.dataset.log).length;
      log.textContent = t("A의 로그에 보인 이름 " + logged + "개", logged + " filenames in A’s log");
      const strip = lane.querySelector(".strip");
      strip.replaceChildren();
      for (let i = 1; i <= 12; i++) {
        const file = document.createElement("span");
        file.className = values.includes(i) ? "file found" : "file absent";
        file.textContent = values.includes(i) ? i : "–";
        strip.append(file);
      }
      lane.querySelector(".total").textContent = values.length + "/12";
      lines.push(lane.querySelector(".who").textContent + t(" · B가 읽은 파일 ", " · B read files ") + values.join(", "));
    }
    live(".sr").textContent = [lines[0], lines[1], log.textContent, ...lines.slice(2)].join(". ") + ".";
    const again = step === 2 ? t("각 실험에서 재조회 결과는 첫 조회와 같았습니다. ", "In each trial the second read matched the first. ") : "";
    live(".note").textContent = again + summary();
    playLabel();
    if (save) remember();
  }

  for (const article of articles) {
    article.querySelector(".exercise").hidden = false;
    article.querySelector(".save").hidden = local;
    article.querySelector(".evidence").open = false;
    article.querySelector(".lang").addEventListener("click", () => {
      stop();
      const expanded = live(".evidence").open;
      lang = t("en", "ko");
      show();
      live(".evidence").open = expanded;
      live(".lang").focus({ preventScroll: true });
    });
    article.querySelector(".paper").addEventListener("click", () => window.print());
    for (const option of article.querySelectorAll("input")) {
      option.addEventListener("change", () => {
        stop();
        mode = option.value;
        show();
      });
    }
    for (const button of article.querySelectorAll("[data-index]")) {
      button.addEventListener("click", () => {
        stop();
        step = Number(button.dataset.index);
        show();
      });
    }
    article.querySelector(".play").addEventListener("click", () => {
      if (timer) {
        stop(true);
        playLabel();
        return;
      }
      if (!paused) step = 0;
      paused = false;
      timer = setInterval(() => {
        step++;
        if (step === 2) stop();
        show();
      }, 4000);
      show();
    });
  }

  let expanded;
  window.addEventListener("beforeprint", () => {
    stop();
    playLabel();
    expanded = live(".evidence").open;
    live(".evidence").open = true;
  });
  window.addEventListener("afterprint", () => { live(".evidence").open = expanded; });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && timer) {
      stop(true);
      playLabel();
    }
  });
  window.addEventListener("hashchange", () => { stop(); address(); show(false); });
  address();
  show(false);
  document.body.classList.add("ready");
})();
