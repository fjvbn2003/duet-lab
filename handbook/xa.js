(() => {
  "use strict";
  const pages = Array.from(document.querySelectorAll("article"));
  const src = new URL(location.href);
  const separate = src.protocol === "file:" && !src.pathname.endsWith("/docs/xa.html");
  const folder = separate ? new URL(".", document.querySelector("link[rel=canonical]").href).href : "";
  if (separate) {
    for (const link of document.querySelectorAll('a[href^="index.html?"], a[href^="cases/"], a[href^="reply.html?"]')) {
      link.href = folder + link.getAttribute("href");
    }
  }
  const saved = /^#read-(ko|en)(?:-(pending|commit|rollback))?(?:-scene-([1-6]))?$/.exec(src.hash);
  const one = (name) => {
    const values = src.searchParams.getAll(name);
    return values.length === 1 ? values[0] : null;
  };
  const lang = saved ? saved[1] : one("lang");
  const state = (saved && saved[2]) || one("outcome");
  let page = pages[Number(lang === "ko" || (lang !== "en" && /^ko\b/i.test(navigator.language)))];
  let result = ["rollback", "commit"].includes(state) ? state : "pending";

  function address(frame = 0) {
    const url = new URL(location.href);
    url.search = "";
    url.hash = "";
    url.searchParams.set("lang", page.lang);
    if (result !== "pending") url.searchParams.set("outcome", result);
    if (frame) url.searchParams.set("scene", frame);
    // Some browsers only let a file: document change its fragment.
    if (url.protocol === "file:") {
      url.search = location.search;
      url.hash = "read-" + page.lang + "-" + result + (frame ? "-scene-" + frame : "");
    }
    try { history.replaceState(null, "", url); } catch { /* An embedded viewer can block history. */ }
  }

  function stopMotion() {
    for (const sheet of document.querySelectorAll(".sheets")) {
      if (sheet.getAnimations) sheet.getAnimations({ subtree: true }).forEach(a => a.cancel());
    }
  }
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  if (reduced.addEventListener) reduced.addEventListener("change", stopMotion);
  window.addEventListener("beforeprint", stopMotion);

  function show() {
    stopMotion();
    document.documentElement.lang = page.lang;
    document.title = page.querySelector("h1").textContent + " · Duet Lab";
    for (const article of pages) {
      article.hidden = page !== article;
      for (const frame of article.querySelectorAll("[data-step]")) {
        frame.hidden = frame.dataset.step !== result;
      }
      for (const button of article.querySelectorAll("[data-outcome]")) {
        button.setAttribute("aria-pressed", String(button.dataset.outcome === result));
      }
    }
    const other = pages.find((item) => item !== page);
    page.querySelector(".language").href = "#read-" + other.lang + "-" + result;
    const target = result === "pending" ? "" : "&outcome=" + result;
    page.querySelector(".pg").href = folder + "route.html?lang=" + page.lang + target + "#prepared-" + page.lang;
  }

  function moveSlips(from, slips, duration) {
    for (const slip of slips) {
      const to = slip.getBoundingClientRect();
      const start = "translate(" + (from.x - to.x) + "px, " + (from.y - to.y) + "px) rotate(-6deg)";
      slip.animate([{ transform: start }, { transform: "none" }], { duration, easing: "ease-out" });
    }
  }

  function select(next) {
    if (result === next) return;
    const stamp = page.querySelector("[data-step]:not([hidden]) .stamp .ticket");
    const from = stamp.getBoundingClientRect();
    const wasPending = result === "pending";
    result = next;
    show();
    address();
    // The completed runs are independent. Never animate one decision turning into the other.
    if (!wasPending || !stamp.animate || reduced.matches) return;
    const view = page.querySelector("[data-step]:not([hidden])");
    if (result === "commit") {
      moveSlips(from, view.querySelectorAll(".kept"), 510);
    } else {
      view.querySelector(".stamp b").animate([
        { transform: "scale(1.4) rotate(-11deg)", opacity: 0 },
        { transform: "scale(1) rotate(0deg)", opacity: 1 },
      ], { duration: 330, easing: "ease-out" });
    }
  }

  function switchLanguage() {
    const details = page.querySelectorAll("details");
    page = pages.find((item) => item !== page);
    page.querySelectorAll("details").forEach((item, i) => { item.open = details[i].open; });
    show();
  }

  for (const article of pages) {
    article.querySelector(".choices").hidden = false;
    for (const button of article.querySelectorAll("[data-outcome]")) {
      button.addEventListener("click", () => select(button.dataset.outcome));
    }
    article.querySelector(".language").addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      switchLanguage();
      address();
      page.querySelector(".language").focus({ preventScroll: true });
    });
    article.querySelector(".save").hidden = !/^https?:$/.test(src.protocol);
    const print = article.querySelector(".print");
    print.hidden = typeof window.print !== "function";
    print.addEventListener("click", () => window.print());
  }
  document.body.classList.add("interactive");
  show();
  setUpFilm();

  function setUpFilm() {
    const dialogs = Array.from(document.querySelectorAll(".film"));
    if (typeof dialogs[0].showModal !== "function") return;

    // Keep the order the reader chose underneath the film. Scenes never change it.
    const starts = Array.from(dialogs[0].querySelectorAll("[data-scene]"), s => Number(s.dataset.start));
    const end = Number(dialogs[0].querySelector("input").max);
    const initial = saved ? saved[3] : one("scene");
    let film, position = 0, scene = -1, since = null, timer;
    const get = selector => film.querySelector(selector);
    const playing = () => since !== null;

    function stopAnimation() {
      if (film?.getAnimations) film.getAnimations({ subtree: true }).forEach(effect => effect.cancel());
    }

    function updatePlayButton() {
      const button = get("[data-play]");
      const { startLabel, stopLabel, againLabel } = button.dataset;
      button.textContent = playing() ? stopLabel : position >= end ? againLabel : startLabel;
      get(".scenes").setAttribute("aria-live", playing() ? "off" : "polite");
    }

    function draw(animate = false) {
      let index = 0;
      while (index + 1 < starts.length && position >= starts[index + 1]) index++;
      const shown = get('[data-scene="' + (index + 1) + '"]');
      const seconds = Math.floor(position);
      const bar = get("input");
      bar.value = seconds;
      bar.setAttribute("aria-valuetext", film.lang === "ko"
        ? end + "초 중 " + seconds + "초" : seconds + " of " + end + " seconds");
      get(".elapsed").textContent = "0:" + String(seconds).padStart(2, "0") + " / 0:" + end;
      if (scene === index) return;

      stopAnimation();
      scene = index;
      for (const part of film.querySelectorAll("[data-scene]")) part.hidden = part !== shown;
      get(".number").textContent = (scene + 1) + " / " + starts.length;
      get("[data-prev]").setAttribute("aria-disabled", String(scene === 0));
      get("[data-next]").setAttribute("aria-disabled", String(scene === starts.length - 1));
      address(scene + 1);

      if (!animate || reduced.matches || !shown.animate) return;
      const origin = shown.querySelector(".prop > .ticket");
      const copies = shown.querySelectorAll(".kept");
      if (origin && copies.length) {
        moveSlips(origin.getBoundingClientRect(), copies, 650);
      } else {
        const subject = origin || shown.querySelector(".match") || shown.querySelector(".comparison");
        subject.animate([{ opacity: 0, transform: "translateY(14px)" }, { opacity: 1 }],
                        { duration: 480, easing: "ease-out" });
      }
    }

    function pause() {
      if (!film) return;
      clearTimeout(timer);
      if (playing()) position = Math.min(end, (performance.now() - since) / 1000);
      since = null;
      stopAnimation();
      draw();
      updatePlayButton();
    }

    // An elapsed clock, not a count of timer callbacks. Do not advance in a hidden tab.
    function tick() {
      if (!playing()) return;
      position = Math.min(end, (performance.now() - since) / 1000);
      draw(true);
      if (position >= end) return pause();
      timer = setTimeout(tick, Math.ceil((Math.floor(position) + 1 - position) * 1000));
    }

    function play() {
      if (position >= end) position = 0;
      since = performance.now() - position * 1000;
      updatePlayButton();
      tick();
    }

    function seek(seconds) {
      pause();
      position = seconds;
      draw();
      updatePlayButton();
    }

    function openFilm(seconds, focus) {
      film = document.getElementById("film-" + page.lang);
      film.hidden = false;
      position = seconds;
      scene = -1;
      film.showModal();
      draw();
      updatePlayButton();
      get(focus).focus({ preventScroll: true });
      film.scrollTop = 0;
    }

    function closeFilm() {
      pause();
      film.close();
      film.hidden = true;
      film = null;
      address();
      page.querySelector(".watch").focus({ preventScroll: true });
    }

    for (const article of pages) {
      const watch = article.querySelector(".watch");
      watch.hidden = false;
      watch.addEventListener("click", () => {
        openFilm(0, "[data-play]");
        if (!reduced.matches) play();
      });
    }
    for (const item of dialogs) {
      item.addEventListener("cancel", event => {
        event.preventDefault();
        closeFilm();
      });
      item.querySelector("[data-close]").addEventListener("click", closeFilm);
      item.querySelector("[data-play]").addEventListener("click", () => playing() ? pause() : play());
      item.querySelector("[data-translate]").addEventListener("click", () => {
        pause();
        film.close();
        film.hidden = true;
        switchLanguage();
        openFilm(position, "[data-translate]");
      });
      item.querySelector("input").addEventListener("input", event => {
        seek(event.target.valueAsNumber);
      });
      for (const [name, step] of [["prev", -1], ["next", 1]]) {
        item.querySelector("[data-" + name + "]").addEventListener("click", () => {
          const target = starts[scene + step];
          if (target !== undefined) seek(target);
        });
      }
    }
    document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
    window.addEventListener("beforeprint", pause);
    window.addEventListener("pagehide", pause);
    if (reduced.addEventListener) reduced.addEventListener("change", pause);
    if (/^[1-6]$/.test(initial)) openFilm(starts[Number(initial) - 1], "[data-play]");
  }
})();
