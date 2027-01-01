(() => {
  "use strict";
  const one = (selector) => document.querySelector(selector);
  const root = document.documentElement;
  const input = one("#file");
  const reset = one("#reset");
  const status = one("#result");
  const source = one("#sha");
  const { release, prev, prevSha } = source.dataset;
  const size = Number(source.dataset.size);
  const oldSize = Number(source.dataset.prevSize);
  // The same release can move from current to previous. Tie advice to its tag.
  function releaseMessage(tag, older) {
    const text = [
      "Size and SHA-256 match " + tag + ". Check the build source.",
      tag + " 파일의 크기와 SHA-256이 일치합니다. 빌드 출처를 확인하세요.",
    ];
    if (older) {
      text[0] += " Follow the instructions for that release.";
      text[1] += " 해당 버전의 안내를 따르세요.";
    }
    if (tag === "v0.1.0-rc.1") {
      text[0] += " RC1 lacks doctor --evidence.";
      text[1] += " RC1에는 doctor --evidence가 없습니다.";
    }
    if (tag === "v0.1.0-rc.1" || tag === "v0.1.0-rc.2") {
      text[0] += " If you use s3duet, check for missing metadata against the original record.";
      text[1] += " s3duet을 쓴다면 원래 기록과 대조해 빠진 메타데이터가 있는지 확인하세요.";
    }
    return text;
  }
  const messages = {
    idle: ["Choose the downloaded ZIP to compare it here.", "받은 ZIP을 선택하면 여기에 대조 결과가 나옵니다."],
    checking: ["Reading the selected file…", "선택한 파일을 읽고 있습니다…"],
    size: [
      "Different size. Stop before extracting. Check that the download finished and you selected Duet-offline.zip.",
      "크기가 다릅니다. 압축을 풀지 마세요. 다운로드가 끝났는지, Duet-offline.zip을 골랐는지 확인하세요.",
    ],
    mismatch: [
      "SHA-256 mismatch. Do not extract or run this file. Check the version and obtain a fresh copy.",
      "SHA-256이 다릅니다. 이 파일을 풀거나 실행하지 마세요. 버전을 확인하고 다시 받으세요.",
    ],
    previous: releaseMessage(prev, true),
    matched: releaseMessage(release, false),
    unavailable: [
      "Local hashing is unavailable. Use the HTTPS page or compare the hash with a trusted local tool.",
      "이 환경에서 대조할 수 없습니다. HTTPS 페이지를 열거나 신뢰하는 로컬 도구로 해시를 확인하세요.",
    ],
    failed: [
      "Could not read or hash this file. Keep it closed and retry with a local copy.",
      "파일을 읽거나 해시를 계산하지 못했습니다. 열지 말고 로컬 사본으로 다시 확인하세요.",
    ],
  };
  const supported = Boolean(window.crypto?.subtle?.digest && window.File?.prototype?.arrayBuffer);
  const initial = supported ? "idle" : "unavailable";
  let generation = 0;
  let state = initial;

  function display(next) {
    state = next;
    status.dataset.state = state;
    status.textContent = messages[state][root.lang === "ko" ? 1 : 0];
    reset.hidden = state === initial;
    one("#old-release").hidden = state !== "previous";
  }

  // Copy only the visible code under this control, never the filename or file contents.
  for (const row of document.querySelectorAll(".copy-row")) {
    row.hidden = false;
    row.querySelector(".copy").addEventListener("click", async () => {
      const feedback = row.querySelector(".feedback");
      const lang = root.lang;
      const code = row.parentElement.querySelector('pre:not([lang]) code, pre[lang="' + lang + '"] code');
      try {
        await navigator.clipboard.writeText(code.textContent);
        if (lang === root.lang) feedback.textContent = lang === "ko" ? "복사했습니다." : "Copied.";
      } catch {
        if (lang !== root.lang) return;
        const selection = window.getSelection();
        selection.selectAllChildren(code);
        feedback.textContent = lang === "ko" ? "선택한 명령을 직접 복사하세요." : "Text selected. Copy it manually.";
      }
    });
  }

  const links = Array.from(document.querySelectorAll("[data-local]"),
    (link) => [link, link.getAttribute("href").split("#")[0]]);
  function setLanguage(lang) {
    root.lang = lang;
    for (const item of document.querySelectorAll(".feedback")) item.textContent = "";
    document.title = (lang === "ko" ? "오프라인 실습 시작하기" : "Get the offline kit") + " · Duet Lab";
    for (const [link, target] of links) {
      const anchor = link.hasAttribute("data-guide") ? "#First-restore" + (lang === "ko" ? "-KO" : "") : "";
      link.setAttribute("href", target + "?lang=" + lang + anchor);
    }
    display(state);
  }
  one("#language").addEventListener("click", () => {
    setLanguage(root.lang === "en" ? "ko" : "en");
    if (location.protocol === "https:" || location.protocol === "http:") {
      history.replaceState(null, "", "?lang=" + root.lang + location.hash);
    }
  });

  function clear() {
    generation += 1;
    input.value = "";
    display(initial);
  }
  reset.addEventListener("click", () => {
    clear();
    input.focus();
  });
  window.addEventListener("pagehide", clear);
  window.addEventListener("pageshow", (event) => { if (event.persisted) clear(); });
  input.addEventListener("cancel", clear);
  input.addEventListener("change", async () => {
    const ticket = ++generation;
    const file = input.files[0];
    input.value = "";
    if (!file || !supported) return display(initial);
    // Never allocate a buffer for an unknown size. Do not read, display or retain filenames.
    if (file.size !== size && file.size !== oldSize) return display("size");
    display("checking");
    try {
      const bytes = await file.arrayBuffer();
      if (ticket !== generation) return;
      if (bytes.byteLength !== file.size) return display("failed");
      const result = await crypto.subtle.digest("SHA-256", bytes);
      if (ticket !== generation) return;
      const hex = Array.from(new Uint8Array(result), (v) => v.toString(16).padStart(2, "0")).join("");
      if (file.size === size && hex === source.textContent) return display("matched");
      if (file.size === oldSize && hex === prevSha) return display("previous");
      display("mismatch");
    } catch {
      if (ticket === generation) display("failed");
    }
  });
  const requested = new URLSearchParams(location.search).get("lang");
  const korean = requested === "ko" || (requested !== "en" && navigator.language.startsWith("ko"));
  input.value = "";
  one("#language").hidden = false;
  one(".controls").hidden = !supported;
  setLanguage(korean ? "ko" : "en");
})();
