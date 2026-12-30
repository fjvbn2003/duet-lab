(() => {
  "use strict";
  const root = document.documentElement;
  const articles = Array.from(document.querySelectorAll("article"));
  const bars = Array.from(document.querySelectorAll("nav.bar"));
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const query = new URLSearchParams(location.search);
  // A copy saved outside the docs directory has no sibling files. Only follow a public
  // link when the reader explicitly chooses it. Switching editions stays in this file.
  const singleFile = location.protocol === "file:" && !location.pathname.endsWith("/docs/flow.html");
  if (location.protocol === "https:" || location.protocol === "http:") {
    document.querySelectorAll("a[download]").forEach((a) => {
      a.hidden = false;
    });
  }
  if (singleFile) {
    const base = "https://fjvbn2003.github.io/duet-lab/";
    for (const a of document.querySelectorAll("a[href]")) {
      const href = a.getAttribute("href");
      if (/^(index|guide|tools|pilot)\.html\?|^(cases|animations)\//.test(href)) a.href = base + href;
    }
  }
  const initial = articles.find((el) => el.id === location.hash.slice(1));
  const lang =
    initial?.lang ||
    (["ko", "en"].includes(query.get("lang"))
      ? query.get("lang")
      : navigator.language.startsWith("ko")
        ? "ko"
        : "en");
  let active, frames, scene, answer, timer;
  const get = (q) => active.querySelector(q);
  const all = (q) => active.querySelectorAll(q);
  const num = (v) => (/^[1-4]$/.test(v) ? Number(v) : 1);
  const link = (lang) => "?tool=" + active.dataset.tool + "&lang=" + lang + "&step=" + scene;
  const focus = () => Number(active.dataset.focus);

  const caseTitle = () => get("h1").textContent + " · " + get(".context strong").textContent + " · Duet Lab";

  function fitted(text, maximum, width) {
    const units = Array.from(text).reduce((sum, c) => sum + (c.codePointAt(0) >= 0x3000 ? 1.68 : 1), 0);
    return Math.min(maximum, Math.floor(width / units));
  }

  function paint(index, move) {
    const f = frames[index - 1];
    const mode = f.dataset.flow;
    const caution = ["hold", "cut"].includes(mode);
    const color = caution ? "#92400d" : "#174bbf";
    const drawing = get(".rack");
    drawing.classList.remove("moving", "paused");
    drawing.dataset.flow = mode;
    const route = get(".route");
    route.textContent = f.querySelector(".facts .via").textContent;
    route.setAttribute("font-size", fitted(route.textContent, 23, 285));
    route.setAttribute("fill", color);
    get(".cable").setAttribute("stroke", color);
    get(".cable").setAttribute("stroke-dasharray", caution ? "9 10" : "none");
    get(".hub").setAttribute("stroke", color);
    for (const icon of all(".hub g")) {
      icon.setAttribute("opacity", icon.classList.contains("sign-" + mode) ? "1" : "0");
    }
    f.querySelectorAll(".facts b").forEach((item, i) => {
      const role = get(i ? ".role-b" : ".role-a");
      role.textContent = f.querySelector(i ? ".right" : ".left").textContent;
      role.setAttribute("font-size", fitted(role.textContent, 21, 273));
      const node = get(i ? ".node-b" : ".node-a");
      node.textContent = item.textContent;
      node.setAttribute("font-size", Math.min(52, Math.floor(325 / item.textContent.length)));
    });
    if (move && !reduced.matches) {
      // Start the appropriate cue again even when two steps have the same state.
      drawing.getBoundingClientRect();
      drawing.classList.add("moving");
    }
  }

  function explain() {
    const correct = Number(get(".question").dataset.correct);
    const asked = scene === focus();
    get(".question").hidden = scene < focus();
    get(".answers").hidden = !asked;
    get(".response").hidden = asked && answer === undefined;
    get(".yes").hidden = !asked || answer !== correct;
    get(".no").hidden = !asked || answer === undefined || answer === correct;
    all("[data-answer]").forEach((b) => {
      b.setAttribute("aria-pressed", String(answer === Number(b.dataset.answer)));
    });
  }

  function playback() {
    get(".playback").dataset.mode = timer
      ? "pause"
      : scene === 4
        ? "again"
        : scene === focus()
          ? "reveal"
          : "play";
  }

  function pause() {
    if (!active) return;
    clearTimeout(timer);
    timer = undefined;
    get(".rack").classList.add("paused");
    playback();
  }

  function show(step, motion = true) {
    scene = step;
    const f = frames[scene - 1];
    paint(scene, motion);
    get(".now").textContent = f.querySelector("h3").textContent;
    get(".narration").textContent = f.querySelector(".detail").textContent;
    get(".position span").textContent = scene;
    for (const name of [".left", ".right"])
      get(".pair " + name).textContent = f.querySelector(name).textContent;
    all(".pair b").forEach((b, i) => {
      b.textContent = f.querySelectorAll(".facts b")[i].textContent;
    });
    get(".hint").hidden = scene >= focus();
    get(".back").disabled = scene === 1;
    get(".next").disabled = scene === frames.length;
    all("[data-scene]").forEach((b) => {
      if (Number(b.dataset.scene) === scene) b.setAttribute("aria-current", "step");
      else b.removeAttribute("aria-current");
    });
    explain();
    playback();
    const other = get(".switch");
    other.href = link(other.lang);
    try {
      // Some file: viewers only allow navigation by fragment.
      history.replaceState(null, "", link(active.lang));
    } catch {
      other.href += "#" + other.lang + "-" + active.dataset.tool;
    }
  }

  function choose(tool, language, step, keepAnswer = false) {
    pause();
    // Hidden articles retain the original decision diagram for the print edition.
    if (active) paint(focus(), false);
    if (!keepAnswer) answer = undefined;
    active =
      articles.find((a) => a.dataset.tool === tool && a.lang === language) ||
      articles.find((a) => a.lang === language);
    articles.forEach((a) => {
      a.hidden = a !== active;
    });
    for (const bar of bars) {
      bar.hidden = bar.lang !== active.lang;
      bar.querySelector("select").value = active.dataset.tool;
    }
    frames = all(".frame");
    root.lang = active.lang;
    document.title = caseTitle();
    show(step, false);
  }

  function manual(step) {
    if (step < 1 || step > frames.length) return;
    pause();
    show(step);
  }

  function play() {
    if (timer) return pause();
    if (scene >= focus()) {
      if (scene === focus()) return manual(scene + 1);
      answer = undefined;
      show(1);
    } else if (get(".rack").classList.contains("moving")) {
      get(".rack").classList.remove("paused");
    } else {
      paint(scene, true);
    }
    // No automatic choice or restart. Leave the evidence on screen at step three.
    function advance() {
      timer = scene + 1 < focus() ? setTimeout(advance, 7600) : undefined;
      show(scene + 1);
    }
    timer = setTimeout(advance, 7600);
    playback();
  }

  for (const bar of bars) {
    bar.querySelector("select").addEventListener("change", (ev) => choose(ev.target.value, bar.lang, 1));
    bar.querySelector(".print").addEventListener("click", () => {
      root.classList.remove("print-all");
      window.print();
    });
  }
  document.addEventListener("click", (ev) => {
    const item = ev.target.closest("button, a");
    if (!item || !active.contains(item)) return;
    if (item.matches(".switch")) {
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
      ev.preventDefault();
      choose(active.dataset.tool, item.lang, scene, true);
      get(".switch").focus({ preventScroll: true });
    } else if (item.matches(".booklet")) {
      root.classList.add("print-all");
      document.title =
        active.lang === "ko"
          ? "Duet Lab · 그림으로 보는 복구 사례 12개"
          : "Duet Lab · 12 illustrated recovery cases";
      window.print();
    } else if (item.matches(".playback")) play();
    else if (item.matches(".next")) manual(scene + 1);
    else if (item.matches(".back")) manual(scene - 1);
    else if (item.matches("[data-scene]")) manual(num(item.dataset.scene));
    else if (item.matches("[data-answer]")) {
      pause();
      answer = Number(item.dataset.answer);
      explain();
    }
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
    if (ev.key === "Escape") pause();
    if (!ev.target.closest(".actions,.timeline")) return;
    if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(ev.key)) {
      ev.preventDefault();
      manual({ ArrowLeft: scene - 1, ArrowRight: scene + 1, Home: 1, End: frames.length }[ev.key]);
      get("[aria-current=step]").focus({ preventScroll: true });
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) pause();
  });
  document.addEventListener("focusin", (ev) => {
    if (timer && !ev.target.closest(".playback")) pause();
  });
  window.addEventListener("pagehide", pause);
  window.addEventListener("beforeprint", () => {
    pause();
    paint(focus(), false);
  });
  window.addEventListener("afterprint", () => {
    root.classList.remove("print-all");
    document.title = caseTitle();
    paint(scene, false);
  });
  choose(initial?.dataset.tool || query.get("tool"), lang, num(query.get("step")));
  root.classList.add("ready");
})();
