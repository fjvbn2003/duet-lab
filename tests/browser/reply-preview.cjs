// The repository screenshot reuses the client log, both counts and the query from trial two.
const assert = require("node:assert/strict");
const { lstatSync, realpathSync, writeFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

async function capture() {
  const dir = resolve(__dirname, "../../docs");
  assert.equal(realpathSync(dir), dir);
  const source = pathToFileURL(resolve(dir, "reply.html"));
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  const browser = await chromium.launch({ ...chrome, chromiumSandbox: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1, reducedMotion: "reduce",
      offline: true, serviceWorkers: "block"
    });
    for (const lang of ["ko", "en"]) {
      await page.goto(source.href + "?lang=" + lang + "&trial=2&step=3");
      const parts = await page.evaluate(() => {
        const sheet = document.querySelector(".sheet:not([hidden])");
        const article = sheet.querySelector("article:not([hidden])");
        return {
          header: sheet.querySelector("header").outerHTML,
          question: article.querySelector("h2").textContent.split(" · ")[1],
          lead: article.querySelector('.readout[data-state="1"] h3').textContent,
          result: article.querySelector('.readout[data-state="3"] h3').textContent,
          css: document.querySelector("style").textContent,
          drawing: article.querySelector(".workbench").outerHTML,
          query: article.querySelector(".record [data-key] code").textContent
        };
      });
      assert.ok(parts.question.includes("169") && parts.query.endsWith("169;"));
      assert.ok(parts.lead.includes("168") && parts.result.includes("169"));
      const style = `
        :root { font-size:23px;line-height:1.3; }
        body { padding:22px 52px 0; }
        header { min-height:60px;gap:26px;border-color:var(--ink); }
        header a { display:none; }
        .mark { font-size:28px; }
        .edition { margin-left:auto;font-size:22px; }
        h1 { margin:24px 0 12px;font-size:60px; }
        p { font-size:32px;font-weight:600; }
        p b { color:var(--leaf); }
        .workbench { grid-template-columns:374px 110px 1fr;margin-top:31px; }
        .spool { padding:19px 26px 26px; }
        .spool li { min-height:45px; }
        .spool h3,h4 { font-size:24px; }
        .pair { gap:22px; }
        .server code { font:600 25px/1.35 var(--mono); }
        .server strong { margin-top:0; }
        .query { margin-top:29px;padding-top:18px;border-top:2px solid var(--ink);font:600 25px/1.35 var(--mono); }
      `;
      await page.goto("about:blank");
      await page.setContent(`<!doctype html><html lang="${lang}"><meta charset="utf-8"><style>${parts.css}\n${style}</style>
        <body data-stage="3">${parts.header}<h1>${parts.question}</h1>
        <p>${parts.lead} <b>${parts.result}</b></p>${parts.drawing}<div class="query">${parts.query}</div></body></html>`);
      await page.evaluate(() => document.fonts.ready);
      assert.deepEqual(await page.locator(".server strong:visible").allInnerTexts(), ["1", "1"]);
      assert.equal(await page.locator(".missing code").innerText(), "169");
      const box = await page.locator(".query").boundingBox();
      assert.ok(box.y + box.height < 610, "Partial query");
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 1200);
      const output = resolve(dir, "reply." + lang + ".png");
      const previous = lstatSync(output, { throwIfNoEntry: false });
      if (previous) assert.ok(previous.isFile() && previous.nlink === 1);
      const image = await page.screenshot({ type: "png", animations: "disabled" });
      assert.ok(image.length < 250000);
      writeFileSync(output, image);
    }
  } finally {
    await browser.close();
  }
}

capture().catch(err => { console.error(err); process.exitCode = 1; });
