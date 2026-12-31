// Keep the match in memory. Never display the filename or open the file as code.
(() => {
  "use strict";
  if (!window.crypto?.subtle?.digest || !window.File?.prototype?.arrayBuffer) return;
  const articles = [...document.querySelectorAll("article")];
  const choices = article => [...article.querySelectorAll(".checksums li")];
  let ticket = 0;

  function show(state, index) {
    for (const article of articles) {
      const ko = article.lang === "ko";
      const result = article.querySelector(".identified");
      const row = choices(article)[index];
      const messages = {
        empty: "",
        reading: ko ? "파일을 확인하고 있습니다." : "Checking the file.",
        size: ko ? "세 파일과 크기가 다릅니다. 압축을 푼 폴더에서 bin/sqliteduet을 고르세요."
                 : "The size differs from all three builds. Select bin/sqliteduet in the extracted folder.",
        unknown: ko ? "세 파일 중 일치하는 것이 없습니다. 이 시험 결과를 적용할 수 없습니다."
                    : "None of the three files match. These results may not apply to your copy.",
        error: ko ? "파일을 읽지 못했습니다. 아래의 SHA-256과 직접 비교하세요."
                  : "Couldn’t read the file. Compare the SHA-256 with the list below.",
      };
      result.dataset.state = state;
      result.textContent = row ? row.querySelector("a").textContent + " · " + row.dataset.note : messages[state];
    }
  }

  for (const article of articles) {
    const box = article.querySelector(".local");
    const input = box.querySelector("input");
    const expected = choices(article);
    box.querySelector("button").addEventListener("click", () => {
      ++ticket;
      show("empty");
      input.click();
    });
    input.addEventListener("change", async () => {
      const file = input.files[0];
      const request = ++ticket;
      input.value = "";
      if (!file) return show("empty");
      if (!expected.some(row => Number(row.dataset.size) === file.size)) return show("size");
      show("reading");
      try {
        const bytes = await file.arrayBuffer();
        if (request !== ticket) return;
        if (bytes.byteLength !== file.size) return show("error");
        const hashed = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
        if (request !== ticket) return;
        const hex = Array.from(hashed, b => b.toString(16).padStart(2, "0")).join("");
        const index = expected.findIndex(row =>
          Number(row.dataset.size) === file.size && row.querySelector(".hash").textContent === hex);
        if (index < 0) show("unknown");
        else show("match", index);
      } catch {
        if (request === ticket) show("error");
      }
    });
    article.querySelector(".reset").addEventListener("click", () => {
      ++ticket;
      show("empty");
    });
    box.hidden = false;
  }

  window.addEventListener("pagehide", () => {
    ++ticket;
    show("empty");
  });
})();
