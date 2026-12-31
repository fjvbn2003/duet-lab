(() => {
  "use strict";
  const pages = [...document.querySelectorAll("article")];
  const url = new URL(location.href);
  const preferred = url.searchParams.get("lang");
  const initial = ["en", "ko"].includes(preferred) ? preferred : /^ko/i.test(navigator.language) ? "ko" : "en";
  const picks = [null, null, null];
  const opened = [false, false, false];
  const list = (element, selector) => [...element.querySelectorAll(selector)];
  const cases = page => list(page, ".trial");
  const lang = page => page.lang;
  const copyId = (i, page) => "#copy-" + (i + 1) + "-" + lang(page);
  let active;
  let current = 0;
  let pending = 0;

  function review(page, trial, i) {
    const choice = picks[i];
    const match = trial.dataset.answer === choice;
    const status = trial.querySelector(".notice");
    const ko = lang(page) === "ko";
    const subject = trial.querySelector('[data-pick="' + trial.dataset.answer + '"]').textContent;
    const prefix = match ? (ko ? "예상과 같습니다." : "Your prediction matched.")
                         : (ko ? "실제 결과는 달랐습니다." : "The result was different.");
    status.textContent = choice ? prefix + " " + subject : "";
    status.dataset.match = match ? "yes" : "no";
    for (const option of list(trial, "[data-pick]")) {
      option.setAttribute("aria-pressed", String(option.dataset.pick === choice));
    }
    trial.querySelector("details").open = opened[i];
  }

  function setLocation(hash) {
    // Keep local files on exactly the same path, including spaces and non-ASCII characters.
    if (hash === location.hash) return;
    try {
      history.pushState(null, "", hash);
    } catch {
      location.hash = hash;
    }
  }

  function pauseAt(page, at) {
    const video = page.querySelector("video");
    const token = ++pending;
    video.pause();
    function jump() {
      if (token === pending) video.currentTime = at;
    }
    page.querySelector(".feedback").textContent = lang(page) === "ko" ? "장면을 찾고 있습니다." : "Finding the frame.";
    if (video.readyState > 0) jump();
    else {
      video.addEventListener("loadedmetadata", jump, { once: true });
      video.load();
    }
  }

  function view(moveFocus = false) {
    const fragment = /^#(?:(?:copy-([1-3])|(film|version))-)?(ko|en)$/.exec(location.hash);
    const language = fragment ? fragment[3] : initial;
    const area = fragment?.[2];
    const cinema = area === "film";
    const first = !active;
    if (fragment?.[1]) current = Number(fragment[1]) - 1;
    else if (!area) current = 0;
    const translated = active && lang(active) !== language;
    const at = translated && cinema ? active.querySelector("video").currentTime : 0;
    if (active && (translated || !cinema)) {
      ++pending;
      active.querySelector("video").pause();
    }
    active = pages.find(page => lang(page) === language);
    if (at > 0 && at < 36) pauseAt(active, at);
    document.documentElement.lang = language;
    for (const page of pages) page.hidden = page !== active;
    document.title = active.querySelector("h1").textContent + " · Duet Lab";
    const other = pages.find(page => page !== active);
    active.querySelector(".switch").href = area ? "#" + area + "-" + lang(other) : copyId(current, other);
    list(active, "[data-open]").forEach((a, i) => {
      if (i === current) a.setAttribute("aria-current", "step");
      else a.removeAttribute("aria-current");
    });
    cases(active).forEach((trial, i) => {
      trial.hidden = i !== current;
      if (i === current) review(active, trial, i);
    });
    const target = area ? document.getElementById(area + "-" + language) : cases(active)[current];
    if (moveFocus) target.querySelector("h2").focus({ preventScroll: true });
    if (area || (fragment?.[1] && (!first || current !== 0))) {
      target.scrollIntoView({ block: "start" });
    } else if (first || moveFocus) {
      window.scrollTo(0, 0);
    }
  }

  for (const page of pages) {
    const video = page.querySelector("video");
    const feedback = page.querySelector(".feedback");
    const ko = lang(page) === "ko";
    function mark(area) {
      if (page !== active) return;
      setLocation("#" + area + "-" + lang(page));
      page.querySelector(".switch").href = "#" + area + "-" + (ko ? "en" : "ko");
    }
    page.querySelector(".local button").addEventListener("click", () => {
      video.pause();
      mark("version");
    });
    for (const button of list(page, "[data-time]")) {
      button.addEventListener("click", () => {
        mark("film");
        pauseAt(page, Number(button.dataset.time));
        video.scrollIntoView({ block: "nearest" });
      });
    }
    video.addEventListener("seeked", () => {
      const found = list(page, "[data-time]").find(button => Math.abs(Number(button.dataset.time) - video.currentTime) < .1);
      feedback.textContent = found && video.paused ? found.dataset.note : "";
    });
    video.addEventListener("play", () => {
      if (page !== active) { video.pause(); return; }
      mark("film");
      feedback.textContent = "";
    });
    video.addEventListener("error", () => {
      feedback.textContent = ko ? "영상이 열리지 않으면 02와 03의 그림을 비교하세요."
                                : "Can’t open the film? Compare the drawings for 02 and 03.";
    });
    cases(page).forEach((trial, i) => {
      const details = trial.querySelector("details");
      details.addEventListener("toggle", () => {
        if (page === active && !trial.hidden) opened[i] = details.open;
      });
      for (const button of list(trial, "[data-pick]")) {
        button.addEventListener("click", () => {
          picks[i] = button.dataset.pick;
          opened[i] = true;
          review(page, trial, i);
          // Bring the answer into view without losing the selected control.
          const bottom = trial.querySelector(".outcome").getBoundingClientRect().bottom + 16;
          if (bottom > innerHeight) {
            const room = Math.max(0, button.getBoundingClientRect().top - 12);
            window.scrollBy(0, Math.min(room, bottom - innerHeight));
          }
        });
      }
    });
    page.querySelector(".print").addEventListener("click", () => {
      video.pause();
      window.print();
    });
    page.querySelector(".reset").addEventListener("click", () => {
      ++pending;
      picks.fill(null);
      opened.fill(false);
      for (const p of pages) {
        const player = p.querySelector("video");
        player.pause();
        for (const details of list(p, "details")) details.open = false;
        if (player.readyState) player.currentTime = 0;
        p.querySelector(".feedback").textContent = "";
        cases(p).forEach((trial, i) => review(p, trial, i));
      }
      setLocation("#" + lang(page));
      view();
      page.querySelector("[data-open]").focus({ preventScroll: true });
      window.scrollTo(0, 0);
    });
  }
  document.addEventListener("click", event => {
    const a = event.target.closest('a[href^="#"]');
    if (!a || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey) return;
    event.preventDefault();
    setLocation(a.hash);
    view(true);
  });
  window.addEventListener("hashchange", () => view(true));
  if (location.protocol === "https:" || location.protocol === "http:") {
    document.documentElement.classList.add("hosted");
  }
  document.documentElement.classList.add("interactive");
  view();
})();
