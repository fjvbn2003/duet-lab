(() => {
  "use strict";
  const $ = (s) => document.querySelector(s),
    all = (s) => Array.from(document.querySelectorAll(s));
  const articles = all("article"),
    html = document.documentElement,
    menu = $("#menu"),
    panel = $("#panel");
  const input = $("#query"),
    list = $("#contents"),
    status = $("#found"),
    reset = $("#reset"),
    small = matchMedia("(max-width:880px)");
  const language = $("#language"),
    main = $("#read"),
    links = all("#contents a"),
    chapters = all(".chapters");
  // Save the exact static response. The local file needs no download control.
  if (location.protocol === "https:" || location.protocol === "http:") {
    $("#download").hidden = false;
    $("#save").hidden = false;
  }
  // A saved single guide keeps the public drill links. Inside the ZIP the
  // recorded demos are siblings. Map only known demo pages, never arbitrary paths.
  if (location.protocol === "file:" && location.pathname.endsWith("/duet-lab/docs/guide.html")) {
    const root = "https://fjvbn2003.github.io/duet-lab/";
    const demos = ["index.html", "tools.html", "recovery.html", "compare.html", "orders.html", "manual.html", "pilot.html"];
    for (const prefix of ["cases/", "cases/ko/"]) {
      demos.push(prefix);
      for (const article of all("article[data-source][lang=en]")) demos.push(prefix + article.id + ".html");
    }
    for (const a of all('article a[target="_blank"]')) {
      if (!a.href.startsWith(root)) continue;
      const url = new URL(a.href);
      const file = url.pathname.slice("/duet-lab/".length) || "index.html";
      if (!demos.includes(file)) continue;
      a.href = (file.endsWith("/") ? file + "index.html" : file) + url.search + url.hash;
      a.removeAttribute("target");
    }
  }
  // A deep link to an article always takes priority over the initial locale.
  const requested = new URLSearchParams(location.search).get("lang");
  const korean = requested === "ko" || (requested !== "en" && /^ko(?:-|$)/i.test(navigator.language));
  let active,
    ko = korean;
  const t = (k, e) => (ko ? k : e);
  const other = (id) => (id.endsWith("-KO") ? id.slice(0, -3) : id + "-KO");
  const home = () => "Home" + t("-KO", "");
  const label = (el) => el.querySelector("h1").textContent;
  const sections = articles.map((el) => ({
    el,
    body: [...el.querySelectorAll("h1,h2,p,li,tr,pre")]
      .filter((r) => !r.closest(".pager"))
      .map((node) => node.textContent.normalize("NFC").trim().replace(/\s+/g, " ")),
  }));
  function toggle(open, focus = true) {
    panel.classList.toggle("show", open);
    menu.setAttribute("aria-expanded", String(open));
    main.inert = open;
    if (open) {
      input.focus();
      panel.scrollTop = 0;
    } else if (focus) menu.focus();
  }
  function setBackup(ledger, code) {
    const next = code === "new";
    for (const b of ledger.querySelectorAll("button[data-backup]"))
      b.setAttribute("aria-pressed", String(b.dataset.backup === code));
    ledger.querySelector(".missing").hidden = next;
    ledger.querySelector(".present").hidden = !next;
    ledger.querySelector(".hosts").dataset.state = code;
    ledger.querySelector(".early").hidden = next;
    ledger.querySelector(".latest").hidden = !next;
  }
  function search() {
    const value = input.value.normalize("NFC").trim().slice(0, 120).toLowerCase();
    status.hidden = !value;
    reset.hidden = !input.value;
    list.querySelectorAll(".hit").forEach((a) => a.remove());
    chapters.forEach((c) => (c.hidden = !!value));
    list.setAttribute("aria-label", value ? t("검색 결과", "Search results") : t("목차", "Contents"));
    if (!value) {
      status.textContent = "";
      return;
    }
    let count = 0;
    // Surface an exact tool name ahead of chapters which only mention it.
    const exact = sections.find(
      ({ el }) => el.lang === html.lang && el.dataset.source && el.id.replace(/-KO$/, "") === value,
    );
    const ordered = exact ? [exact, ...sections.filter((item) => item !== exact)] : sections;
    for (const { el, body } of ordered) {
      if (el.lang !== html.lang) continue;
      const aliases = /^sha[ -]?256$/.test(value) ? ["sha256", "sha-256", "sha 256"] : [value];
      const hit = body.find((s) => aliases.some((term) => s.toLowerCase().includes(term)));
      if (!hit) continue;
      const term = aliases.find((query) => hit.toLowerCase().includes(query));
      count++;
      const a = document.createElement("a"),
        heading = document.createElement("strong");
      a.className = "hit";
      a.href = "#" + el.id;
      heading.textContent = label(el);
      a.append(heading);
      const i = hit.toLowerCase().indexOf(term),
        side = 24;
      const sample = document.createElement("small"),
        emphasis = document.createElement("mark");
      emphasis.textContent = hit.slice(i, i + term.length);
      sample.append(
        (i > side ? "…" : "") + hit.slice(Math.max(0, i - side), i),
        emphasis,
        hit.slice(i + term.length, i + term.length + side) + (hit.length > i + term.length + side ? "…" : ""),
      );
      a.append(sample);
      list.append(a);
    }
    status.textContent = count
      ? t("문서 " + count + "편을 찾았습니다.", count + " matching " + (count === 1 ? "article" : "articles"))
      : t(
          "일치하는 문서가 없습니다. 짧은 검색어로 다시 시도하세요.",
          "No matching article. Try a shorter word.",
        );
  }
  function clear() {
    input.value = "";
    search();
  }
  function route(start = false) {
    const id = location.hash.slice(1);
    if (id === "read" && active) {
      active.querySelector("h1").focus();
      return;
    }
    const article = articles.find((a) => a.id === id) || document.getElementById(home());
    const switched = active && article.id === other(active.id);
    if (switched && ["Home-KO", "Home"].includes(article.id)) {
      setBackup(article.querySelector(".ledger"), active.querySelector(".hosts").dataset.state);
    }
    active = article;
    ko = article.lang === "ko";
    html.lang = active.lang;
    for (const el of articles) el.hidden = el !== active;
    document.title = label(article) + " | Duet Lab";
    input.placeholder = t("문서 검색", "Search the guide");
    input.setAttribute("aria-label", input.placeholder);
    clear();
    language.href = "#" + other(active.id);
    const sw = language.querySelector("span");
    sw.lang = t("en", "ko");
    sw.textContent = t("English", "한국어");
    $("#topic").textContent = active.dataset.group;
    $("#brand").href = "#" + home();
    $("#source").href =
      article.dataset.source ||
      "https://github.com/fjvbn2003/duet-lab/wiki" + (article.id === home() ? "" : "/" + article.id);
    links.forEach((a) => {
      if (a.hash === "#" + article.id) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    toggle(false, false);
    if (!small.matches) {
      const selected = $("#contents [aria-current]");
      const rect = selected.getBoundingClientRect(),
        pane = panel.getBoundingClientRect();
      if (rect.bottom > pane.bottom || rect.top < pane.top) panel.scrollTop += rect.top - pane.top - 75;
    }
    if (!start) article.querySelector("h1").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
  function resetSearch() {
    clear();
    input.focus();
  }
  input.addEventListener("input", search);
  reset.addEventListener("click", resetSearch);
  menu.addEventListener("click", () => toggle(!panel.classList.contains("show")));
  const resize = () => toggle(false, false);
  if (small.addEventListener) small.addEventListener("change", resize);
  else small.addListener(resize);
  $("#print").addEventListener("click", () => {
    toggle(false, false);
    window.print();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (input.value) resetSearch();
      else if (panel.classList.contains("show")) toggle(false);
    } else if (event.key === "Enter" && event.target === input && !event.isComposing) {
      const first = $(".hit");
      if (first) {
        event.preventDefault();
        first.click();
      }
    }
  });
  document.addEventListener("click", async (event) => {
    const link = event.target.closest('a[href^="#"]');
    if (link && link.hash === "#" + active.id && !event.metaKey && !event.ctrlKey) {
      event.preventDefault();
      clear();
      toggle(false, false);
      active.querySelector("h1").focus({ preventScroll: true });
      window.scrollTo(0, 0);
      return;
    }
    const tab = event.target.closest("[data-backup]");
    if (tab) {
      setBackup(tab.closest(".ledger"), tab.dataset.backup);
      return;
    }
    const copy = event.target.closest(".copy");
    if (!copy) return;
    const code = copy.closest(".listing").querySelector("pre code"),
      out = copy.querySelector("span");
    let ok = false;
    try {
      await navigator.clipboard.writeText(code.textContent);
      ok = true;
    } catch (_) {
      const range = document.createRange(),
        selection = window.getSelection();
      range.selectNodeContents(code);
      selection.removeAllRanges();
      selection.addRange(range);
      try {
        ok = document.execCommand("copy");
      } catch (_) {}
      if (ok) selection.removeAllRanges();
    }
    if (ok) copy.dataset.success = "true";
    out.textContent = ok ? copy.dataset.done : copy.dataset.note;
    clearTimeout(copy.restore);
    copy.restore = setTimeout(() => {
      out.textContent = copy.dataset.default;
      delete copy.dataset.success;
    }, 2400);
  });
  window.addEventListener("hashchange", () => route(false));
  html.classList.add("ready");
  route(true);
})();
