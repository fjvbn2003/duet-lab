(() => {
  "use strict";
  const pages = Array.from(document.querySelectorAll("article"));
  const src = new URL(location.href);
  const separate = src.protocol === "file:" && !src.pathname.endsWith("/docs/xa.html");
  const folder = separate ? new URL(".", document.querySelector("link[rel=canonical]").href).href : "";
  if (separate) {
    for (const link of document.querySelectorAll('a[href^="index.html?"], a[href^="cases/"]')) {
      link.href = folder + link.getAttribute("href");
    }
  }
  const saved = /^#read-(ko|en)(?:-(pending|commit|rollback))?$/.exec(src.hash);
  const one = (name) => {
    const values = src.searchParams.getAll(name);
    return values.length === 1 ? values[0] : null;
  };
  const lang = saved ? saved[1] : one("lang");
  const state = (saved && saved[2]) || one("outcome");
  let page = pages[Number(lang === "ko" || (lang !== "en" && /^ko\b/i.test(navigator.language)))];
  let result = ["rollback", "commit"].includes(state) ? state : "pending";

  function address() {
    const url = new URL(location.href);
    url.search = "";
    url.hash = "";
    url.searchParams.set("lang", page.lang);
    if (result !== "pending") url.searchParams.set("outcome", result);
    // Some browsers only let a file: document change its fragment.
    if (url.protocol === "file:") {
      url.search = location.search;
      url.hash = "read-" + page.lang + "-" + result;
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
      for (const slip of view.querySelectorAll(".kept")) {
        const to = slip.getBoundingClientRect();
        const start = "translate(" + (from.x - to.x) + "px, " + (from.y - to.y) + "px) rotate(-6deg)";
        slip.animate([{ transform: start }, { transform: "none" }], { duration: 510, easing: "ease-out" });
      }
    } else {
      view.querySelector(".stamp b").animate([
        { transform: "scale(1.4) rotate(-11deg)", opacity: 0 },
        { transform: "scale(1) rotate(0deg)", opacity: 1 },
      ], { duration: 330, easing: "ease-out" });
    }
  }

  for (const article of pages) {
    article.querySelector(".choices").hidden = false;
    for (const button of article.querySelectorAll("[data-outcome]")) {
      button.addEventListener("click", () => select(button.dataset.outcome));
    }
    article.querySelector(".language").addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      const details = page.querySelectorAll("details");
      page = pages.find((item) => item !== article);
      page.querySelectorAll("details").forEach((item, i) => { item.open = details[i].open; });
      show();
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
})();
