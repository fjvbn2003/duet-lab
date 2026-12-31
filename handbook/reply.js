(() => {
  "use strict";

  const pages = [...document.querySelectorAll(".sheet")];
  const url = new URL(location.href);
  const saved = url.hash.match(/^#read-(ko|en)(?:-([123])-([123]))?$/);
  const standalone = url.protocol === "file:" && !url.pathname.endsWith("/docs/reply.html");
  const one = name => url.searchParams.getAll(name).length === 1 ? url.searchParams.get(name) : null;
  const requested = saved?.[1] || one("lang");
  let lang = ["en", "ko"].includes(requested) ? requested : /^ko\b/i.test(navigator.language) ? "ko" : "en";
  const index = (name, fallback) => {
    const raw = one(name);
    return /^[123]$/.test(raw) ? Number(raw) : fallback;
  };
  let trial = Number(saved?.[2]) || index("trial", 2);
  let step = Number(saved?.[3]) || index("step", 1);
  let playing = false;
  let timer;
  const current = () => pages.find(p => p.lang === lang);

  function stop() {
    clearTimeout(timer);
    playing = false;
  }

  function display(announce = true) {
    const page = current();
    const ko = lang === "ko";
    document.documentElement.lang = lang;
    for (const candidate of pages) candidate.hidden = page !== candidate;
    page.dataset.stage = String(step);
    const chosen = page.querySelector('[data-trial="' + trial + '"]');
    const result = chosen.querySelector("[data-key]");
    const key = result.dataset.key;
    page.querySelectorAll("[data-trial]").forEach(el => { el.hidden = el !== chosen; });
    chosen.querySelectorAll("[data-state]").forEach(el => { el.hidden = Number(el.dataset.state) !== step; });
    page.querySelectorAll("[data-run]").forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.run) === trial)));
    page.querySelectorAll("[data-step]").forEach(b => {
      if (Number(b.dataset.step) === step) b.setAttribute("aria-current", "step");
      else b.removeAttribute("aria-current");
    });

    const play = page.querySelector(".play");
    play.setAttribute("aria-pressed", String(playing));
    play.querySelector("span").textContent = playing ? "Ⅱ" : "▶";
    play.querySelector("b").textContent = playing ? (ko ? "멈춤" : "Pause") :
      step === 3 ? (ko ? "다시 보기" : "Replay") : (ko ? "재생" : "Play");
    page.querySelector(".action").textContent = step === 1 ? (ko ? "B에서 먼저 확인 →" : "Check B first →") :
      step === 2 ? (ko ? key + "번 양쪽 조회 →" : "Find " + key + " on both →") :
        (ko ? "다음 실험 →" : "Next trial →");
    const state = new URLSearchParams({lang, trial, step});
    const nextLang = new URLSearchParams(state);
    nextLang.set("lang", ko ? "en" : "ko");
    const local = url.protocol === "file:";
    const bookmark = language => "#read-" + language + "-" + trial + "-" + step;
    page.querySelector("[data-lang]").href = local ? bookmark(nextLang.get("lang")) : "?" + nextLang;
    document.title = page.querySelector("h1").textContent + " · " + key + " · Duet Lab";
    try { history.replaceState(null, "", local ? bookmark(lang) : "?" + state); } catch { /* Some local viewers forbid this. */ }
    if (announce) {
      const now = chosen.querySelector(".readout:not([hidden])");
      page.querySelector("[role=status]").textContent =
        chosen.querySelector("h2").textContent + " " + now.querySelector("h3").textContent + " " + now.querySelector("p").textContent;
    }
  }

  function choose(run, scene) {
    stop();
    trial = run;
    step = scene;
    display();
  }

  function queue() {
    timer = setTimeout(() => {
      if (!playing) return;
      step++;
      if (step === 3) stop();
      display();
      if (playing) queue();
    }, 6500);
  }

  for (const page of pages) {
    const $ = selector => page.querySelector(selector);
    $(".trials").hidden = $(".track").hidden = $(".action").hidden = false;
    $(".print-all").hidden = false;
    $(".print-all").addEventListener("click", () => {
      pause();
      window.print();
    });
    if (standalone) {
      for (const a of page.querySelectorAll("[data-local]")) {
        a.href = new URL(a.getAttribute("href"), document.querySelector("link[rel=canonical]").href);
      }
    } else if (url.protocol !== "file:") {
      $(".save").hidden = false;
    }
    $("[data-lang]").addEventListener("click", event => {
      if (event.shiftKey || event.ctrlKey || event.altKey || event.metaKey) return;
      event.preventDefault();
      stop();
      lang = lang === "ko" ? "en" : "ko";
      current().querySelector("details").open = $("details").open;
      display();
      current().querySelector("[data-lang]").focus({preventScroll: true});
    });
    for (const button of page.querySelectorAll("[data-run], [data-step]")) {
      const attribute = button.hasAttribute("data-run") ? "data-run" : "data-step";
      const number = Number(button.getAttribute(attribute));
      button.addEventListener("click", () => attribute === "data-run" ? choose(number, 1) : choose(trial, number));
      button.addEventListener("keydown", event => {
        if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
        const next = {ArrowLeft: number - 1, ArrowRight: number + 1, Home: 1, End: 3}[event.key];
        if (!Number.isInteger(next)) return;
        event.preventDefault();
        const target = $("[" + attribute + '="' + Math.max(1, Math.min(3, next)) + '"]');
        target.focus();
        target.click();
      });
    }
    $(".action").addEventListener("click", () => {
      if (step === 3) choose(trial % 3 + 1, 1);
      else choose(trial, step + 1);
    });
    $(".play").addEventListener("click", () => {
      if (playing) { stop(); display(false); return; }
      if (step === 3) step = 1;
      playing = true;
      display();
      queue();
    });
    $("details").addEventListener("toggle", () => {
      if ($("details").open && playing) pause();
    });
  }
  function pause() {
    if (playing) { stop(); display(false); }
  }
  document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
  window.addEventListener("pagehide", pause);
  window.addEventListener("beforeprint", pause);
  display(false);
})();
