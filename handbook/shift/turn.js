(() => {
  "use strict";
  const menus = [...document.querySelectorAll("[data-language]")],
    tags = new Set(["ko", "en"]);
  let which = 0,
    lang = "ko",
    expanded = false;
  const visited = new Set();
  const num = (n) => String(n + 1);
  const ui = (s, r = document) => r.querySelector(s);
  const all = (s, r = document) => Array.from(r.querySelectorAll(s));
  function show(index, locale, open, focus = false) {
    if (!Number.isInteger(index) || index < 0 || index > 5 || !tags.has(locale)) return;
    which = index;
    lang = locale;
    expanded = Boolean(open && index < 5);
    const ko = locale === "ko";
    if (expanded) visited.add(index);
    const main = menus[ko ? 0 : 1];
    for (const sheet of menus) sheet.hidden = sheet !== main;
    document.documentElement.lang = lang;
    document.title = main.dataset.title;
    ui(".switch", main).href =
      "#" + (ko ? "en" : "ko") + "-" + num(index) + (expanded ? "-open" : "");
    for (const link of all("nav a", main)) {
      const v = Number(link.dataset.case);
      link.classList.toggle("visited", visited.has(v));
      if (v === index) link.setAttribute("aria-current", "step");
      else link.removeAttribute("aria-current");
      link.setAttribute(
        "aria-label",
        link.textContent.trim() + (visited.has(v) ? (ko ? ", 기록 읽음" : ", reviewed") : ""),
      );
    }
    const active = ui('[data-item="' + index + '"]', main);
    for (const slot of all("[data-item]", main)) {
      slot.hidden = slot !== active;
      if (slot !== active) {
        const det = ui("details", slot);
        if (det) det.open = false;
      }
    }
    if (which < 5) {
      active.classList.toggle("expanded", expanded);
      ui(".toggle", active).setAttribute("aria-expanded", String(expanded));
      ui(".answer", active).hidden = !expanded;
      ui(".front", active).hidden = expanded;
      ui(".back", active).hidden = !expanded;
      ui(".sr", main).textContent = expanded ? ui(".answer h3", active).textContent : "";
    } else ui(".sr", main).textContent = "";
    for (const link of all("[data-go]", main)) {
      const v = Number(link.dataset.go);
      link.closest("li").classList.toggle("visited", visited.has(v));
      link.setAttribute(
        "aria-label",
        link.textContent.trim() + (visited.has(v) ? (ko ? ", 기록 읽음" : ", reviewed") : ""),
      );
    }
    if (focus) {
      ui("h2", active).focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
  }
  function select(i = 0, locale = lang, reveal = false, focus = true) {
    const hash = "#" + locale + "-" + num(i) + (reveal ? "-open" : "");
    show(i, locale, reveal, focus);
    if (location.hash !== hash) {
      try {
        history.replaceState(null, "", hash);
      } catch {
        location.hash = hash;
      }
    }
  }
  // Keep a downloaded sheet independent. Only the complete installation kit has sibling demos.
  function fromURL() {
    const match = location.hash.match(/^#(en|ko)-([1-6])(-open)?$/);
    if (match) show(+match[2] - 1, match[1], !!match[3]);
    else {
      const param = new URLSearchParams(location.search).get("lang");
      show(0, tags.has(param) ? param : navigator.language.startsWith("ko") ? "ko" : "en", false);
    }
  }
  for (const root of menus) {
    if (location.protocol === "https:" || location.protocol === "http:")
      ui(".save", root).hidden = false;
    if (location.protocol === "file:" && location.pathname.endsWith("/docs/shift.html")) {
      const base = "https://fjvbn2003.github.io/duet-lab/";
      for (const a of all("a.more", root)) {
        if (!a.href.startsWith(base)) continue;
        const local = a.href.slice(base.length);
        if (
          !/^(?:(?:guide|flow|route|receipts)\.html|cases\/(?:ko\/)?weedduet\.html)[?#]/.test(local)
        )
          continue;
        a.href = local;
        a.removeAttribute("target");
        const icon = ui("svg", a);
        if (icon) icon.remove();
      }
      ui(".network", root).hidden = true;
    }
    for (const el of all("nav a, [data-go]", root)) {
      el.onclick = (e) => {
        if (e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
        e.preventDefault();
        const n = Number(el.dataset.case ?? el.dataset.go);
        select(n, lang, el.hasAttribute("data-go") && visited.has(n));
      };
    }
    ui(".switch", root).onclick = (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
      e.preventDefault();
      select(which, lang === "ko" ? "en" : "ko", expanded);
    };
    for (const el of all(".paper-launch", root)) el.onclick = () => window.print();
    for (const b of all(".next", root)) b.onclick = () => select(Number(b.dataset.next));
    for (const b of all(".prev", root))
      b.onclick = () => select(which - 1, lang, visited.has(which - 1));
    ui(".restart", root).onclick = () => {
      visited.clear();
      for (const item of all(".visited")) {
        item.classList.remove("visited");
      }
      for (const det of all("details")) det.open = false;
      select(0);
    };
    for (const b of all(".toggle", root))
      b.onclick = () => {
        const slot = b.closest("article");
        const start = slot.getBoundingClientRect().top;
        select(which, lang, !expanded, false);
        const mobile = window.matchMedia("(max-width:820px)").matches;
        if (mobile && start < 0) slot.scrollIntoView({ block: "start" });
        else if (
          !mobile &&
          expanded &&
          ui(".answer", slot).getBoundingClientRect().bottom > innerHeight
        )
          slot.scrollIntoView({ block: "start" });
      };
  }
  fromURL();
  document.documentElement.classList.add("live");
  window.addEventListener("hashchange", fromURL);
})();
