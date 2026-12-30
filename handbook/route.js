(() => {
  "use strict";
  const pages = Array.from(document.querySelectorAll("article"));
  const url = new URL(location.href);
  const target = /^#(?:record|story|drain|prepared)-(en|ko)$/.exec(url.hash);
  const outcomes = url.searchParams.getAll("outcome");
  const initial = target && target[0].startsWith("#prepared-") && outcomes.length === 1
    ? outcomes[0] : "pending";
  const lang = target ? target[1] : url.searchParams.get("lang");
  // Keep the kit's relative links. A single saved file has no sibling pages.
  if (url.protocol === "file:" && !url.pathname.endsWith("/docs/route.html")) {
    const home = new URL(".", document.querySelector("link[rel=canonical]").href);
    for (const a of document.querySelectorAll("a[href]")) {
      const href = a.getAttribute("href");
      if (/^(index|guide|flow|xa)\.html\?/.test(href)) a.href = new URL(href, home).href;
    }
  }
  const step = url.searchParams.get("step");
  let page = pages[Number(lang === "ko" || (lang !== "en" && /^ko\b/i.test(navigator.language)))];
  let index = /^[1-8]$/.test(step) ? Number(step) - 1 : 0;
  let timer;
  const last = 7;
  function update(hash = "") {
    const stages = page.querySelectorAll(".stage");
    const items = page.querySelectorAll("[data-step]");
    const play = page.querySelector(".play");
    stages.forEach((stage, n) => {
      stage.hidden = n !== index;
      if (n === index) items[n].setAttribute("aria-current", "step");
      else items[n].removeAttribute("aria-current");
    });
    page.classList.toggle("playing", Boolean(timer));
    play.querySelector("span").textContent = play.dataset[timer ? "pause" : index === last ? "replay" : "play"];
    page.querySelector(".previous").disabled = index === 0;
    page.querySelector(".next").disabled = index === last;
    const current = stages[index];
    const status = [".counter", "h2", ".outcome"]
      .map(selector => current.querySelector(selector).textContent).join(". ");
    const output = page.querySelector("[role=status]");
    if (status !== output.textContent) output.textContent = status;
    const link = new URL(location.href);
    link.search = new URLSearchParams({lang: page.lang, step: String(index + 1)});
    if (hash === "#prepared-" + page.lang) {
      const outcome = page.querySelector(".decisions input:checked").value;
      if (outcome !== "pending") link.searchParams.set("outcome", outcome);
    }
    link.hash = hash;
    try {
      history.replaceState(null, "", link.href);
    } catch (_) {
      // Some readers forbid rewriting a local file URL. The controls still work.
    }
  }
  function pause() {
    clearInterval(timer);
    timer = undefined;
  }
  function select(to) {
    pause();
    index = Math.min(last, Math.max(0, to));
    update();
  }
  function play() {
    if (timer) return select(index);
    if (index === last) index = 0;
    timer = setInterval(() => {
      index++;
      if (index === last) pause();
      update();
    }, 5800);
    update();
  }
  // Both translations refer to the same trial. Only accept a value offered by the form.
  function showOutcome(value) {
    for (const article of pages) {
      const inputs = Array.from(article.querySelectorAll(".decisions input"));
      const selected = inputs.find(input => input.value === value) || inputs[0];
      selected.checked = true;
      const other = article.querySelector(".xa");
      const href = new URL(other.href);
      if (selected.value === "pending") href.searchParams.delete("outcome");
      else href.searchParams.set("outcome", selected.value);
      other.href = href.href;
    }
  }
  function activate(article, hash = "") {
    pause();
    pages.forEach(p => {
      p.hidden = p !== article;
      p.classList.remove("playing");
    });
    page = article;
    document.documentElement.lang = page.lang;
    document.title = page.dataset.title + " · Duet Lab";
    page.querySelectorAll(".controls").forEach(c => { c.hidden = false; });
    page.querySelector(".print-orders").hidden = typeof window.print !== "function";
    page.querySelector(".save").hidden = !/^https?:$/.test(location.protocol);
    update(hash);
  }
  for (const article of pages) {
    const el = selector => article.querySelector(selector);
    el(".language").addEventListener("click", event => {
      if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      const other = pages.find(a => a !== article);
      const comparing = location.hash === "#prepared-" + article.lang;
      activate(other, comparing ? "#prepared-" + other.lang : "");
      page.querySelector(".language").focus({preventScroll: true});
    });
    article.querySelectorAll("[data-step]").forEach((b, n) => b.addEventListener("click", () => select(n)));
    el(".previous").addEventListener("click", () => select(index - 1));
    el(".next").addEventListener("click", () => select(index + 1));
    el(".play").addEventListener("click", play);
    el(".after-revoke").addEventListener("toggle", event => {
      if (timer && article === page && event.target.open) {
        pause();
        update("#drain-" + page.lang);
      }
    });
    el(".decisions").addEventListener("change", event => {
      if (article !== page) return;
      pause();
      showOutcome(event.target.value);
      update("#prepared-" + page.lang);
    });
    el(".print-orders").addEventListener("click", () => {
      if (article !== page) return;
      if (timer) select(index);
      document.documentElement.classList.add("print-comparison");
      window.print();
    });
    el(".jump").addEventListener("click", () => select(index));
    // Some browsers leave focus on the document after a pointer click.
    // Keep the arrow keys working when the reader switches to the keyboard.
    el(".player").addEventListener("click", event => {
      const button = event.target.closest("button");
      if (!button || button === document.activeElement) return;
      const focus = button.disabled ? el("[aria-current=step]") : button;
      focus.focus({preventScroll: true});
    });
    el(".player").addEventListener("keydown", event => {
      if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
      const go = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: last};
      if (!Object.prototype.hasOwnProperty.call(go, event.key)) return;
      event.preventDefault();
      select(go[event.key]);
      article.querySelector("[aria-current=step]").focus({preventScroll: true});
    });
  }
  showOutcome(initial);
  activate(page, target ? url.hash : "");
  document.documentElement.classList.add("live");
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && timer) select(index);
  });
  window.addEventListener("pagehide", () => {
    if (timer) select(index);
  });
  window.addEventListener("afterprint", () => {
    document.documentElement.classList.remove("print-comparison");
  });
  window.addEventListener("beforeprint", () => {
    if (timer) select(index);
  });
})();
