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
  // Short, visible alternative questions for readers who don't know our terms.
  // Keep the actual answers, commands and version numbers in the articles.
  const questions = {
    "First-restore": [
      [
        "백업 파일은 정상인데 복원한 주문이 왜 없을까요?",
        "The backup passed its checks. Why is an order missing after restore?",
      ],
      ["누락된 주문 43을 어느 시점에서 복구할 수 있나요?", "How can I recover missing order 43?"],
      ["오프라인 ZIP을 어디서 받을 수 있나요?", "Where can I download the offline ZIP?"],
    ],
    "Recovery-decisions": [
      ["A가 안 보이면 B를 열어도 될까요?", "Can I promote B when A is unreachable?"],
      [
        "장애 시 쓰기 전환 전에 A의 격리를 어떻게 확인하나요?",
        "How do I confirm isolation before switching writes during an outage?",
      ],
      ["자동 승격은 왜 하지 않나요?", "Why is automatic failover disabled?"],
    ],
    "Verify-data": [
      [
        "응답이 없는 요청을 재시도하면 중복될까요?",
        "Could a retry after a timeout create duplicate requests?",
      ],
    ],
    Pilot: [
      [
        "팀의 운영 도입 시험에서 RPO와 RTO를 어떻게 기록하나요?",
        "What RPO and RTO should we record in a production pilot?",
      ],
    ],
    "Choose-a-tool": [
      ["우리 엔진에 맞는 도구는 어떻게 비교하나요?", "How can I compare tools for my engine?"],
    ],
    "Engine-versions": [
      ["지원하는 버전과 호환성은 어디서 확인하나요?", "How do I check supported versions and compatibility?"],
    ],
    "SQLite-transfer": [
      ["두 서버 사이에 SQLite 사본을 어떻게 전송하나요?", "How do I transfer a SQLite backup between hosts?"],
    ],
    Troubleshooting: [
      [
        "설치가 안 될 때 doctor로 오류를 어떻게 찾나요?",
        "Can doctor help me diagnose a failed installation?",
      ],
    ],
    "Client-rollout": [
      [
        "클라이언트 배포나 업데이트 후 어떻게 롤백하나요?",
        "How do I deploy a client update and plan a rollback?",
      ],
    ],
    Contributing: [
      [
        "첫 기여를 위한 브랜치 전략은 무엇인가요?",
        "What branch strategy should I use for my first contribution?",
      ],
    ],
    Operations: [
      [
        "Prometheus 지표와 복제 알림을 어떻게 확인하나요?",
        "Which Prometheus metrics and replication alerts should I check?",
      ],
    ],
    pgduet: [
      [
        "PostgreSQL 복제 지연 중에 커밋이 성공하면 B에는 무엇이 보이나요?",
        "Can Postgres replication lag leave a stale row on B after commit?",
      ],
    ],
    mariaduet: [
      ["MariaDB 반동기 복제는 언제 수신을 확인하나요?", "What does MariaDB semi-sync acknowledge?"],
    ],
    valkeyduet: [["Valkey 쓰기 손실은 어떻게 확인하나요?", "How do I check for lost writes in Valkey?"]],
    weedduet: [
      ["SeaweedFS 동기화 후 파일 누락을 어떻게 찾나요?", "How do I find missing files after SeaweedFS sync?"],
    ],
    clickduet: [["ClickHouse 삽입을 재시도하면 중복될까요?", "Could a retry duplicate a ClickHouse insert?"]],
    etcdduet: [
      [
        "etcd 학습자 승격에 필요한 조건은 무엇인가요?",
        "Can I promote an etcd learner when its voter is offline?",
      ],
    ],
    sqliteduet: [
      [
        "SQLite 시점 복구가 필요하면 어떤 방식을 선택하나요?",
        "Which tool offers point-in-time recovery for SQLite?",
      ],
    ],
    natsduet: [
      [
        "NATS 미러의 메시지 누락을 어떻게 확인하나요?",
        "Can a NATS mirror have missing messages with zero lag?",
      ],
    ],
    couchduet: [
      ["CouchDB에서 삭제한 문서는 다른 서버에 남을까요?", "Does CouchDB replicate deleted documents?"],
    ],
    ociduet: [
      [
        "OCI 태그 변경 후에도 같은 이미지를 복구할 수 있나요?",
        "Can I restore the original image with a changed OCI tag?",
      ],
    ],
    gitduet: [
      ["Git 브랜치 삭제를 다른 저장소에도 반영해야 할까요?", "Should I mirror a deleted Git branch?"],
    ],
    s3duet: [["S3 덮어쓰기를 피하려면 어떻게 해야 하나요?", "Will a copy overwrite existing S3 objects?"]],
  };
  const sections = articles.map((el) => {
    const id = el.id.replace(/-KO$/, "");
    const questionsForLanguage = (questions[id] || []).map((pair) => pair[el.lang === "ko" ? 0 : 1]);
    const text = [...el.querySelectorAll("h1,h2,p,li,tr,pre")]
      .filter((r) => !r.closest(".pager, .ledger .hosts"))
      .map((node) =>
        node.tagName === "TR"
          ? [...node.cells].map((cell) => cell.textContent.trim()).join(" · ")
          : node.textContent,
      )
      .map((s) => s.normalize("NFC").trim().replace(/\s+/g, " "));
    const lines = [...text, ...questionsForLanguage].map((s, i) => ({
      text: s,
      lower: s.toLowerCase(),
      topic: i === 0 || i >= text.length,
    }));
    return { el, id, lines };
  });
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
  // Don't turn a pasted command, metric or version into unrelated word hits.
  function parseSearch(value) {
    if (/^r[pt]o\s*\/\s*r[pt]o$/.test(value)) value = value.replace(/\s*\/\s*/, " ");
    const aliases = /^sha[ -]?256$/.test(value) ? ["sha256", "sha-256", "sha 256"] : [value];
    const literalOnly = aliases.length > 1 || /[<>=_/\x00-\x1f]|--|\d\.\d/.test(value);
    const tokens = literalOnly ? [] : value.match(/[\p{L}\p{N}]+/gu) || [];
    const ignored =
      /^(a|an|b|do|i|is|can|the|after|during|for|of|to|between|how|when|why|should|with|my|at|in|시|후|두|을|를|될까요|돼요|되나요|있나요|하나요|할까요)$/;
    const words = tokens
      .map((w) =>
        w.replace(/^([가-힣]{2,}?|\d+|a|b)(했는데|는데|하는|한|번|가|이|은|는|를|을|와|과|에|의|로)$/, "$1"),
      )
      .filter((w) => !ignored.test(w));
    return { value, aliases, tokens, words: [...new Set(words)] };
  }
  function rank({ id, lines, el }, { value, aliases, tokens, words }) {
    const found = new Set();
    let score = 0,
      preview;
    for (const line of lines) {
      const { lower, text, topic } = line;
      const literal = aliases.find((part) => lower.includes(part));
      const matches = words.filter((word) => lower.includes(word));
      if (!literal && !matches.length) continue;
      for (const word of matches) found.add(word);

      // For equal coverage prefer an intact phrase, then all original words
      // on the same line, then a heading or question. Keep snippets verbatim.
      const intact = tokens.length > 1 && tokens.every((word) => lower.includes(word));
      const weight = matches.length * 8 + (literal ? 4 : 0) + (intact ? 2 : 0) + (topic ? 1 : 0);
      score = Math.max(score, weight);
      if (line !== lines[0] && (!preview || weight > preview.weight)) {
        preview = { text, terms: literal ? [literal] : matches, weight };
      }
    }
    // Require both words for a two-word query, at least two thirds for longer ones.
    if (!score || found.size * 3 < words.length * 2) return;
    const exactTool = Boolean(el.dataset.source && value === id);
    return { el, exactTool, coverage: found.size, score, preview };
  }
  function snippet({ text, terms }) {
    const sample = document.createElement("small");
    const lower = text.toLowerCase();
    const spans = terms
      .map((word) => ({ at: lower.indexOf(word), size: word.length }))
      .sort((a, b) => a.at - b.at || b.size - a.size);
    // Keep short questions intact. Bound long log lines and table rows.
    const at = spans[0]?.at || 0;
    let cursor = text.length > 110 ? Math.max(0, at - 28) : 0;
    const end = Math.max(cursor + 110, at + (spans[0]?.size || 0));
    if (cursor) sample.append("…");
    for (const { at, size } of spans) {
      if (at < cursor || at + size > end) continue;
      const mark = document.createElement("mark");
      mark.textContent = text.slice(at, at + size);
      sample.append(text.slice(cursor, at), mark);
      cursor = at + size;
    }
    sample.append(text.slice(cursor, end) + (text.length > end ? "…" : ""));
    return sample;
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
    const query = parseSearch(value);
    const results = sections
      .filter(({ el }) => el.lang === html.lang)
      .map((section) => rank(section, query))
      .filter(Boolean)
      .sort((a, b) => b.exactTool - a.exactTool || b.coverage - a.coverage || b.score - a.score);
    const count = results.length;
    for (const { el, preview } of results) {
      const a = document.createElement("a"),
        heading = document.createElement("strong");
      a.className = "hit";
      a.href = "#" + el.id;
      heading.textContent = label(el);
      a.append(heading);
      if (preview) a.append(snippet(preview));
      list.append(a);
    }
    status.textContent = count
      ? t("문서 " + count + "편을 찾았습니다.", count + " matching " + (count === 1 ? "article" : "articles"))
      : t(
          "일치하는 문서가 없습니다. “주문 복원”이나 “쓰기 전환”처럼 짧게 검색해 보세요.",
          "No matching article. Try a short query such as “restore order” or “switch writes”.",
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
  // Leaving the overlay layout re-enables the article. On entry the user
  // may have opened the menu before the media query event was delivered.
  const resize = () => {
    if (!small.matches) toggle(false, false);
  };
  if (small.addEventListener) small.addEventListener("change", resize);
  else small.addListener(resize);
  $("#print").addEventListener("click", () => {
    toggle(false, false);
    window.print();
  });
  document.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    if (event.key === "Escape") {
      if (input.value) resetSearch();
      else if (panel.classList.contains("show")) toggle(false);
    } else if (event.key === "Enter" && event.target === input) {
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
