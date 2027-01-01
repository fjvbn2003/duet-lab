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
  const publicRoot = "https://fjvbn2003.github.io/duet-lab/";
  const printLinks = [];
  // A saved single guide keeps the public drill links. Inside the ZIP the
  // recorded demos are siblings. Map only known demo pages, never arbitrary paths.
  if (location.protocol === "file:" && location.pathname.endsWith("/docs/guide.html")) {
    const demos = ["index.html", "tools.html", "recovery.html", "compare.html", "orders.html", "manual.html", "pilot.html", "flow.html", "route.html", "xa.html", "receipts.html", "reply.html", "shift.html", "backup.html"];
    for (const lang of ["ko", "en"]) demos.push(`clips/backup.${lang}.mp4`, `clips/backup.${lang}.vtt`);
    for (const a of all("article[data-source][lang=en]")) {
      demos.push("animations/" + a.id + ".gif", "animations/" + a.id + ".ko.gif");
    }
    for (const prefix of ["cases/", "cases/ko/"]) {
      demos.push(prefix);
      for (const article of all("article[data-source][lang=en]")) demos.push(prefix + article.id + ".html");
    }
    for (const a of all('article a[target="_blank"]')) {
      if (!a.href.startsWith(publicRoot)) continue;
      const url = new URL(a.href);
      const file = url.pathname.slice("/duet-lab/".length) || "index.html";
      if (!demos.includes(file)) continue;
      const path = (file.endsWith("/") ? file + "index.html" : file) + url.search + url.hash;
      printLinks.push({ a, path, web: url.href });
      a.href = path;
      a.removeAttribute("target");
    }
  }
  // Only one chapter is printed. A PDF cannot follow a fragment into a
  // chapter that was left out. Keep the link local again after preview.
  const guide = publicRoot + "guide.html";
  const currentPage = location.href.split("#")[0];
  for (const a of all('article a[href^="#"]')) {
    const chapter = document.getElementById(a.hash.slice(1))?.closest("article");
    if (!chapter || chapter === a.closest("article")) continue;
    const localized = guide + "?lang=" + chapter.lang;
    // On the live site a same-document URL would still be a PDF fragment.
    const page = currentPage === localized ? guide : localized;
    printLinks.push({ a, path: a.getAttribute("href"), web: page + a.hash });
  }
  // Never leave a local folder path in a PDF annotation.
  addEventListener("beforeprint", () => {
    for (const { a, web } of printLinks) a.href = web;
  });
  addEventListener("afterprint", () => {
    for (const { a, path } of printLinks) a.href = path;
  });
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
    "Visual-drills": [
      ["주문 2번과 3번을 어느 서버가 받았나요?", "Which servers accepted orders 2 and 3?"],
      ["그림이나 애니메이션으로 복구를 연습하고 싶어요.", "Can I see a diagram or an animation of the failure?"],
      ["두 사람이 역할을 나누고 사례를 인쇄할 수 있나요?", "How do we print the cases and rehearse with a partner?"],
    ],
    Home: [
      [
        "한쪽에서 주문을 받고 다른 노드에서 읽으면 같은 결과가 나오나요?",
        "Can I read the same order on another node?",
      ],
      [
        "두 서버가 서로를 못 보는 동안 B에서는 같은 주문이 어떻게 보이나요?",
        "During a network split, can the other node still read an order?",
      ],
      [
        "두 노드의 연결이 끊어지면 B에서 주문을 읽을 수 있나요?",
        "If the link between nodes breaks, can B read my order?",
      ],
      [
        "A와 B 사이 연결을 끊어 보려면 어디서 시작하나요?",
        "What happens if the link between A and B breaks?",
      ],
    ],
    "First-restore": [
      [
        "첫 SQLite 복원 실습을 서버 없이 로컬에서 할 수 있나요?",
        "Can I try my first SQLite restore on a laptop without a server?",
      ],
      ["노트북에서 주문 데모를 따라하려면 무엇이 필요한가요?", "How do I run the two-order demo locally?"],
      [
        "백업 파일은 정상인데 복원한 주문이 왜 없을까요?",
        "The backup passed its checks. Why is an order missing after restore?",
      ],
      ["누락된 주문 43을 어느 시점에서 복구할 수 있나요?", "How can I recover missing order 43?"],
      ["같은 DB를 두 번 받으면 요청 번호를 다시 써도 되나요?", "Can I reuse the request ID if I back up the same database twice?"],
      ["오프라인 ZIP을 어디서 받을 수 있나요?", "Where can I download the offline ZIP?"],
    ],
    "Recovery-decisions": [
      [
        "이전 서버에 아직 쓸 수 있다면 전환해도 될까요?",
        "Can I switch while the old writer may still accept writes?",
      ],
      [
        "네트워크가 끊겼을 때 쓰기를 언제 재개할 수 있나요?",
        "When is it safe to resume writes after a network partition?",
      ],
      ["A가 안 보이면 B를 열어도 될까요?", "Can I promote B when A is unreachable?"],
      [
        "장애 시 쓰기 전환 전에 A의 격리를 어떻게 확인하나요?",
        "How do I confirm isolation before switching writes during an outage?",
      ],
      ["자동 승격은 왜 하지 않나요?", "Why is automatic failover disabled?"],
    ],
    "Verify-data": [
      [
        "성공 응답을 받은 요청이 복구본에 다 있는지 확인하려면요?",
        "How do I check every acknowledged request against the restored data?",
      ],
      ["같은 요청이 두 번 처리됐는지 어떻게 확인하나요?", "How can I detect a duplicate transaction?"],
      [
        "응답이 없는 요청을 재시도하면 중복될까요?",
        "Could a retry after a timeout create duplicate requests?",
      ],
    ],
    Pilot: [
      [
        "팀원에게 첫 복구 훈련을 맡길 때 무엇을 기록하나요?",
        "What should I record during a first recovery drill with teammates?",
      ],
      ["팀과 10분 동안 어떤 복구 실습을 해 볼 수 있나요?", "How do I run a ten minute team exercise?"],
      ["우리 팀에서 실제 복구 시간을 어떻게 측정하나요?", "How can our team measure recovery time?"],
      [
        "팀의 운영 도입 시험에서 RPO와 RTO를 어떻게 기록하나요?",
        "What RPO and RTO should we record in a production pilot?",
      ],
    ],
    "Choose-a-tool": [
      [
        "복제와 백업 중 우리 서비스에 어떤 방식을 써야 할까요?",
        "When should I choose backup instead of replication?",
      ],
      ["DB마다 쓰는 도구가 어떻게 다른가요?", "Which tool should I choose for my database or storage?"],
      ["우리 엔진에 맞는 도구는 어떻게 비교하나요?", "How can I compare tools for my engine?"],
    ],
    "Engine-versions": [
      ["엔진별로 테스트한 릴리스 목록은 어디에 있나요?", "Which releases of each engine were tested?"],
      ["지원하는 버전과 호환성은 어디서 확인하나요?", "How do I check supported versions and compatibility?"],
    ],
    "SQLite-transfer": [
      ["SQLite 0.2.0에서 작업 폴더가 사라졌어요", "Which sqliteduet 0.2.0 file do I have?"],
      ["SQLite 백업 중단 후 검증 기록이 없습니다", "My SQLite backup stopped before the receipt appeared"],
      ["copy.db만 남고 receipt_invalid가 나옵니다", "I see copy.db and receipt_invalid"],
      [
        "다른 호스트에서 SQLite 사본과 영수증을 어떻게 검증하나요?",
        "How does the receiving host check which copy it requested?",
      ],
      ["SQLite 백업을 다른 서버로 옮기려면요?", "Can I move a SQLite backup to another server?"],
      ["두 서버 사이에 SQLite 사본을 어떻게 전송하나요?", "How do I transfer a SQLite backup between hosts?"],
    ],
    Troubleshooting: [
      [
        "오프라인 실습 중 CLI 오류가 나면 어떻게 해결하나요?",
        "Troubleshooting an offline CLI failure. What should I check first?",
      ],
      [
        "설치 후 진단이 실패하면 무엇을 확인하나요?",
        "What should I check if diagnostics fail after installation?",
      ],
      [
        "설치가 안 될 때 doctor로 오류를 어떻게 찾나요?",
        "Can doctor help me diagnose a failed installation?",
      ],
    ],
    "Client-rollout": [
      ["버전이 같은데 파일이 달라요", "Same version but different files"],
      ["pgduet 0.1.0이 어느 사본인지 확인하려면요?", "Which copy of pgduet 0.1.0 do I have?"],
      ["전환 결과가 안 보여요. 어디에서 확인하나요?", "No output after deploy switch. What should I check?"],
      ["Broken pipe가 뜨면 다시 적용해도 되나요?", "Broken pipe after a switch. Can I retry?"],
      ["서명한 파일 두 개를 어떻게 확인하나요?", "How do I verify signed client reports?"],
      ["요청 값이 다른 기록도 쓸 수 있나요?", "The signer on B is wrong"],
      [
        "승인한 tar와 두 서버의 설치 파일을 어떻게 비교하나요?",
        "How do I compare both servers with the approved tar?",
      ],
      [
        "클라이언트를 다른 버전으로 바꾼 뒤 원래대로 돌아가려면요?",
        "How can I switch back after installing a different client version?",
      ],
      ["클라이언트를 이전 버전으로 되돌리려면요?", "How can I return to the previous client version?"],
      [
        "클라이언트 배포나 업데이트 후 어떻게 롤백하나요?",
        "How do I deploy a client update and plan a rollback?",
      ],
    ],
    Contributing: [
      [
        "번역에 오타가 있으면 어디에 수정 제안을 보내나요?",
        "Where should I send a correction for a translation typo?",
      ],
      [
        "위키 번역을 고치려면 어느 파일부터 수정하나요?",
        "Which file should I edit to correct a Wiki translation?",
      ],
      ["문서 수정 PR을 어느 브랜치로 보내나요?", "How do I submit a pull request for a documentation fix?"],
      [
        "첫 기여를 위한 브랜치 전략은 무엇인가요?",
        "What branch strategy should I use for my first contribution?",
      ],
    ],
    Operations: [
      ["Alertmanager에서 경보 해제(resolved) 알림을 받았습니다. B가 돌아왔나요?", "Alertmanager says Mismatch resolved. Is B back?"],
      ["두 서버가 모두 주 서버로 보입니다. 역할 값이 같습니다.", "Both targets say primary. Both role flags are 1."],
      ["서버가 정상인데 연결이 끊겨요.", "Why does the server look healthy but disconnected from the app?"],
      ["서버가 돌아오면 HAProxy 승인이 다시 필요한가요?", "Do I need fresh HAProxy approval after a restart?"],
      ["서버 상태와 함께 어떤 데이터를 모니터링해야 하나요?", "What should I monitor beyond server health?"],
      [
        "Prometheus 지표와 복제 알림을 어떻게 확인하나요?",
        "Which Prometheus metrics and replication alerts should I check?",
      ],
    ],
    pgduet: [
      [
        "PostgreSQL에서 주문을 쓴 직후 B에서 왜 이전 값이 읽히나요?",
        "Can a PostgreSQL standby return an older value right after a write?",
      ],
      [
        "PostgreSQL 복제 지연 중에 커밋이 성공하면 B에는 무엇이 보이나요?",
        "Can Postgres replication lag leave a stale row on B after commit?",
      ],
    ],
    mariaduet: [
      ["MariaDB 반동기 복제는 언제 수신을 확인하나요?", "What does MariaDB semi-sync acknowledge?"],
    ],
    valkeyduet: [
      ["Valkey 쓰기 손실은 어떻게 확인하나요?", "How do I check for lost writes in Valkey?"],
      [
        "Valkey 연결 단절 중 성공한 SET의 키는 어느 노드에 남았나요?",
        "Which Valkey SETs were still present after a network partition?",
      ],
    ],
    weedduet: [
      [
        "연결이 끊겨 SeaweedFS 파일이 일부만 복사되면 어디부터 확인하나요?",
        "What can I check after a partial SeaweedFS sync?",
      ],
      ["SeaweedFS 동기화 후 파일 누락을 어떻게 찾나요?", "How do I find missing files after SeaweedFS sync?"],
    ],
    clickduet: [
      ["ClickHouse 삽입을 재시도하면 중복될까요?", "Could a retry duplicate a ClickHouse insert?"],
      [
        "ClickHouse 삽입 쿼리 시간 초과 후 같은 데이터를 다시 넣어도 될까요?",
        "After a ClickHouse insert query timeout, should I send the same data again?",
      ],
    ],
    etcdduet: [
      [
        "etcd 학습자 승격에 필요한 조건은 무엇인가요?",
        "Can I promote an etcd learner when its voter is offline?",
      ],
    ],
    sqliteduet: [
      [
        "SQLite에서 integrity_check 결과가 ok인데 주문 한 건이 왜 없나요?",
        "My SQLite backup passed integrity_check. Why is an order missing?",
      ],
      [
        "백업 사이에 사라진 주문을 복구하려면 Litestream이 필요한가요?",
        "When would I need Litestream to restore an order between snapshots?",
      ],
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
        "Skopeo로 이미지를 복사할 때 태그 대신 다이제스트를 쓰는 이유는요?",
        "Why use an image digest when copying a tag with Skopeo?",
      ],
      [
        "OCI 태그 변경 후에도 같은 이미지를 복구할 수 있나요?",
        "Can I restore the original image with a changed OCI tag?",
      ],
    ],
    gitduet: [
      ["Git 브랜치 삭제를 다른 저장소에도 반영해야 할까요?", "Should I mirror a deleted Git branch?"],
    ],
    s3duet: [
      [
        "같은 키의 내용이 다르면 rclone과 s3duet의 복사 결과는 어떻게 다른가요?",
        "How does rclone copy behave if an object already exists with different contents?",
      ],
      [
        "S3에 올린 파일이 원본과 일치하는지 어떻게 확인하나요?",
        "How can I verify S3 object contents against the original files?",
      ],
      ["S3 덮어쓰기를 피하려면 어떻게 해야 하나요?", "Will a copy overwrite existing S3 objects?"],
    ],
  };
  const sections = articles.map((el) => {
    const id = el.id.replace(/-KO$/, "");
    const questionsForLanguage = (questions[id] || []).map((pair) => pair[el.lang === "ko" ? 0 : 1]);
    const text = [...el.querySelectorAll("h1,h2,p,li,tr,pre,.role-drill samp,.notice-drill samp")]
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
  // When a product also appears on the comparison page, prefer its own case.
  // Match the product as a whole query word so “digital” cannot select Git.
  const products = {
    pgduet: ["postgres", "postgresql"],
    mariaduet: ["mariadb"],
    clickduet: ["clickhouse"],
    valkeyduet: ["valkey"],
    etcdduet: ["etcd"],
    weedduet: ["seaweedfs"],
    natsduet: ["nats", "jetstream"],
    ociduet: ["oci", "registry", "레지스트리", "skopeo"],
    sqliteduet: ["sqlite", "litestream"],
    couchduet: ["couchdb"],
    s3duet: ["s3", "rclone"],
    gitduet: ["git"],
  };
  // Only skip common words when looking for related text. Literal phrases
  // still include them, even when every word in the phrase is common.
  const ignored = new Set([
    ..."a after am an and are as at b between both but can did do does during for from have how i if in is it me my of on should the to using was what when where which why with you".split(
      " ",
    ),
    ..."나요 내 돼요 되나요 될까요 두 뒤 때 를 법 시 어느 어떤 우리 을 있나요 있어요 있을 저희 제 하나요 할까요 합니다 혹시 후".split(
      " ",
    ),
  ]);
  function parseSearch(value) {
    if (/^r[pt]o\s*\/\s*r[pt]o$/.test(value)) value = value.replace(/\s*\/\s*/, " ");
    const aliases = /^sha[ -]?256$/.test(value) ? ["sha256", "sha-256", "sha 256"] : [value];
    const literalOnly = aliases.length > 1 || /[<>=/\x00-\x1f]|--|\d\.\d|^-\d+$/.test(value);
    const tokens = literalOnly ? [] : value.match(/[\p{L}\p{N}_]+/gu) || [];
    const words = tokens
      // Korean particles can attach directly to product names, acronyms and numbers.
      .map((w) =>
        w.replace(
          /^([가-힣]{2,}?|[a-z0-9_]+)(했는데|는데|하는|으로|에서|에만|에는|마다|한|번|가|이|은|는|를|을|와|과|에|의|로)$/,
          "$1",
        ),
      )
      .filter((w) => !ignored.has(w));
    const unique = [...new Set(words)];
    const tools = Object.keys(products).filter((key) =>
      unique.some((w) => w === key || products[key].includes(w)),
    );
    return { value, aliases, tokens, words: unique, tool: tools.length === 1 ? tools[0] : null };
  }
  // Skip partial codes even when the same line contains a later exact hit.
  // A search for 19 should not highlight the end of ClickHouse error 319.
  function matchAt(line, term) {
    let i = line.indexOf(term);
    if (i < 0 || !/\d|_/.test(term)) return i;
    while (i >= 0) {
      const left = line.charAt(i - 1),
        right = line.charAt(i + term.length);
      if (!/[a-z0-9_]/.test(left + right)) return i;
      i = line.indexOf(term, i + 1);
    }
    return -1;
  }
  function rank({ id, lines, el }, { value, aliases, tokens, words, tool }) {
    const found = new Set();
    let score = 0,
      preview,
      topicCount = 0;
    for (const line of lines) {
      const { lower, text, topic } = line;
      const literal = aliases.find((part) => matchAt(lower, part) >= 0);
      const matches = words.filter((word) => matchAt(lower, word) >= 0);
      if (!literal && !matches.length) continue;
      for (const word of matches) found.add(word);
      if (topic) topicCount = Math.max(topicCount, matches.length);
      const intact = tokens.length > 1 && tokens.every((word) => matchAt(lower, word) >= 0);
      const weight = matches.length * 8 + (literal ? 4 : 0) + (intact ? 2 : 0) + (topic ? 1 : 0);
      score = Math.max(score, weight);
      if (line !== lines[0] && (!preview || weight > preview.weight)) {
        preview = { text, terms: literal ? [literal] : matches, weight };
      }
    }
    // A version, code or identifier must actually occur in the article.
    if (!score || words.some((w) => /^\d+$|_/.test(w) && !found.has(w))) return;
    // A product may occur anywhere in a long question. Avoid leading with
    // pages that only match generic words such as “copy” and “already”.
    const mentionsProduct =
      tool !== null && words.some((w) => (w === tool || products[tool].includes(w)) && found.has(w));
    const named = id === tool && mentionsProduct && (words.length === 1 || found.size > 1);
    // Short queries require every term. Longer questions need two matches
    // and at least half the terms, or two matches in the named engine's case.
    const enough = words.length <= 2 ? found.size === words.length : found.size * 2 >= words.length;
    if (!named && !enough) return;
    const exactTool = Boolean(el.dataset.source && value === id);
    // On a long question, a case for the named engine and a heading with
    // several of the terms are stronger signals than a passing mention.
    let relevance = found.size;
    if (words.length >= 3) {
      // A procedure with the product in its title is also a direct match.
      const inTitle =
        mentionsProduct && products[tool].some((w) => words.includes(w) && matchAt(lines[0].lower, w) >= 0);
      if (named) relevance += 2;
      else if (inTitle && topicCount >= 2) relevance++;
      if (topicCount >= 2) relevance++;
    }
    return { el, exactTool, mentionsProduct, relevance, score, preview, partial: found.size < words.length };
  }
  function snippet({ text, terms }) {
    const sample = document.createElement("small");
    const lower = text.toLowerCase();
    const spans = terms
      .map((word) => ({ at: matchAt(lower, word), size: word.length }))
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
      .sort(
        (a, b) =>
          b.exactTool - a.exactTool ||
          b.mentionsProduct - a.mentionsProduct ||
          b.relevance - a.relevance ||
          b.score - a.score,
      );
    const count = results.length;
    for (const { el, preview, partial } of results) {
      const a = document.createElement("a"),
        heading = document.createElement("strong");
      a.className = "hit";
      const stop = el.querySelector("h2[data-section]");
      const interrupted = stop?.id.startsWith("SQLite-stop") && /receipt_invalid|copy\.db|\.sqliteduet-/.test(value);
      const signed = stop?.id.startsWith("Signed-clients") &&
        /compare-signed|서명|요청 값|signed (?:client|report)|signer/i.test(value);
      const output = el.querySelector('h2[id^="Switch-output"]');
      const lost = output && /broken pipe|switch output|no output|전환 결과|출력이 없|응답이 끊/.test(value);
      const notice = el.querySelector('h2[id^="Role-notices"]');
      const delivery = notice && /duetpairrolereview|alertmanager|\bresolved\b|경보 해제|알림 해제|118\.8|검토 요청/i.test(value);
      const roles = !delivery && stop?.id.startsWith("Pair-roles") &&
        /DuetPairRole|local_primary|주 서버로|역할 값|both targets say primary|role flag/i.test(value);
      const sameData = stop?.id.startsWith("Same-data") &&
        /--same-data|같은 db|같은 본문|요청 번호를 다시|same database|same bytes|reuse the request id/i.test(value);
      const files = el.querySelector('h2[id^="Identify-files"]');
      const identify = files && /\bidentify\b|--checkouts|lib\/serve\.py|0\.1\.0|버전이 같은데|same version/i.test(value);
      const target = interrupted || signed || roles || sameData ? stop : identify ? files : el;
      a.href = "#" + (delivery ? notice : lost ? output : target).id;
      if (delivery) {
        a.addEventListener("click", () => {
          const resolved = value.includes("resolved") && value.includes("duetpairrolereview");
          const scene = resolved ? "aligned" : "gap";
          el.querySelector(`.notice-drill input[value="${scene}"]`).checked = true;
        });
      }
      // The same heading covers all six scenes. Take someone who pasted
      // an alert name to the first observation that actually shows it.
      if (roles) {
        const signal = [...el.querySelectorAll(".role-drill samp")].find(
          (item) => item.textContent.startsWith("DuetPair") && value.includes(item.textContent.toLowerCase()),
        );
        if (signal) {
          const scene = signal.closest("[data-pair]").dataset.pair;
          a.addEventListener("click", () => {
            el.querySelector(`.role-drill input[value="${scene}"]`).checked = true;
          });
        }
      }
      heading.textContent = (partial ? t("관련 문서 · ", "Related · ") : "") + label(el);
      a.append(heading);
      if (preview) a.append(snippet(preview));
      list.append(a);
    }
    const related = results.filter((result) => result.partial).length;
    if (related) {
      status.textContent = t(
        "문서 " + count + "편 중 " + related + "편은 검색어 일부가 일치하는 관련 문서입니다.",
        count +
          (count === 1 ? " result" : " results") +
          " · " +
          related +
          " related " +
          (related === 1 ? "article" : "articles") +
          " with a partial match.",
      );
      return;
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
    const target = document.getElementById(id);
    const section = target?.matches("article h2[data-section]") ? target : null;
    const article = section?.closest("article") || articles.find((a) => a.id === id) || document.getElementById(home());
    const switched = active && article.id === other(active.id);
    if (switched && ["Home-KO", "Home"].includes(article.id)) {
      setBackup(article.querySelector(".ledger"), active.querySelector(".hosts").dataset.state);
    }
    if (switched) {
      for (const selector of [".interruption", ".signed-drill", ".switch-drill", ".role-drill", ".notice-drill", ".request-drill"]) {
        const choice = active.querySelector(selector + " input:checked");
        if (!choice) continue;
        for (const option of article.querySelectorAll(selector + " input"))
          if (option.value === choice.value) option.checked = true;
      }
    }
    active = article;
    ko = article.lang === "ko";
    html.lang = active.lang;
    for (const el of articles) el.hidden = el !== active;
    document.title = label(article) + " | Duet Lab";
    input.placeholder = t("문서 검색", "Search the guide");
    input.setAttribute("aria-label", input.placeholder);
    clear();
    language.href = "#" + other(section ? section.id : active.id);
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
    if (!start) (section || article.querySelector("h1")).focus({ preventScroll: true });
    if (section) section.scrollIntoView();
    else window.scrollTo(0, 0);
  }
  function resetSearch() {
    clear();
    input.focus();
  }
  for (const trial of all(".interruption, .signed-drill, .switch-drill, .role-drill, .notice-drill, .request-drill")) {
    trial.addEventListener("change", () => {
      // A chapter can contain several drills. Link to the one the reader used.
      const headings = trial.closest("article").querySelectorAll("h2[data-section]");
      const section = [...headings]
        .reverse()
        .find((h) => h.compareDocumentPosition(trial) & Node.DOCUMENT_POSITION_FOLLOWING);
      language.href = "#" + other(section.id);
    });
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
    // Move focus without changing the selected step. Leave browser shortcuts alone.
    if (
      (event.key === "ArrowLeft" || event.key === "ArrowRight") &&
      !event.altKey && !event.metaKey && !event.ctrlKey && !event.shiftKey &&
      event.target instanceof HTMLButtonElement && event.target.closest(".host-stops")
    ) {
      event.preventDefault();
      const from = event.target;
      const to = event.key === "ArrowLeft" ? from.previousElementSibling : from.nextElementSibling;
      if (to) to.focus();
      return;
    }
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
    // The initial URL has no fragment, but Home is already open. Keep the
    // same URL so a second, asynchronous navigation cannot steal focus.
    const here = location.hash || "#" + active.id;
    if (link && link.hash === here && !event.metaKey && !event.ctrlKey) {
      event.preventDefault();
      route();
      return;
    }
    const step = event.target.closest(".rollout [data-select]");
    if (step) {
      const frame = step.closest(".rollout");
      frame.dataset.step = step.dataset.select;
      for (const button of frame.querySelectorAll("[data-select]"))
        button.setAttribute("aria-pressed", String(button === step));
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
  // Without scripts the figure is a static chart with all five captions.
  for (const cell of document.querySelectorAll(".rollout [data-select]")) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.select = cell.dataset.select;
    // Keep the number and both visible versions in the name for voice input.
    const description = document.createElement("span");
    description.id = cell.closest("article").id + "-stop-" + cell.dataset.select;
    description.hidden = true;
    description.textContent = cell.dataset.description;
    cell.closest(".rollout").append(description);
    button.setAttribute("aria-describedby", description.id);
    button.setAttribute("aria-pressed", String(cell.dataset.select === "0"));
    button.append(...cell.children);
    cell.replaceWith(button);
  }
  html.classList.add("ready");
  route(true);
})();
