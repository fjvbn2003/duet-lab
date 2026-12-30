// The three ledgers on the repository front page come from the same HTML as the drill.
const assert = require("node:assert/strict");
const { lstatSync, realpathSync, writeFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

async function capture() {
  const dir = resolve(__dirname, "../../docs");
  assert.equal(realpathSync(dir), dir);
  const source = pathToFileURL(resolve(dir, "xa.html"));
  const launcher = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  const browser = await chromium.launch({ ...launcher, headless: true, chromiumSandbox: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1200, height: 630 },
      deviceScaleFactor: 1, reducedMotion: "reduce", offline: true, serviceWorkers: "block",
    });
    for (const lang of ["ko", "en"]) {
      await page.goto(source.href + "?lang=" + lang);
      const { css, header, title, sheets } = await page.evaluate(() => {
        const article = document.querySelector("article:not([hidden])");
        return {
          css: document.querySelector("style").textContent,
          header: article.querySelector("header").outerHTML,
          title: article.querySelector("h1").outerHTML,
          sheets: article.querySelector(".sheets").outerHTML,
        };
      });
      await page.goto("about:blank");
      // A single still for the link card, with both outcomes visible at thumbnail size.
      const extra = `article { width: 1100px; max-width: none; }
        header { padding: 22px 0 15px; justify-content: space-between; }
        header a:first-child {font-size: 29px}
        header span {font-size: 22px}
        .language, .result { display: none }
        h1, h1:lang(ko) { font-size: 56px; margin: 34px 0 22px; }
        .sheets { display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px; }
        .sheets section { display: block; background: transparent; }
        .state { font-size: 29px; margin: 10px 0 16px; background: transparent; }
        .ledger { background: var(--stock); border-bottom: 2px solid var(--ink); }
        .ledger tbody { font-size: 32px; }
        .ledger thead th { font-size: 18px; }
        .ledger thead th:first-child {width: 19%}
        .ledger thead th:last-child {width: 28%}
        .ledger td { padding: 16px 0; }
        .slips { gap: 5%; padding-left: 9%; }
        .stamp { font-size: 20px; }
        .ticket { width: 70px; }
        .ticket b { font-size: 30px; }
        .note { font-size: 28px; margin: 28px 0 0; font-weight: 600; }
        .note b { color: var(--teal); }`;
      const note = lang === "ko"
        ? "거래 식별자를 대조해 보니 한 건이었습니다. <b>확정한 뒤에만 2번이 보입니다.</b>"
        : "The IDs matched. Both servers saw one order. <b>Only the commit kept it.</b>";
      await page.setContent(`<!doctype html><html lang="${lang}"><style>${css}\n${extra}</style>
        <article>${header}${title}${sheets}<div class="note">${note}</div></article></html>`);
      await page.evaluate(() => document.fonts.ready);
      assert.equal(await page.locator("table:visible").count(), 3);
      assert.equal(await page.locator('td[data-orders="1,2"]:visible').count(), 2);
      assert.equal(await page.locator('td[data-count="0"]:visible').count(), 4);
      const box = await page.locator(".note").boundingBox();
      assert.ok(box.y + box.height < 610, "Partial caption");
      const output = resolve(dir, "xa-mariadb." + lang + ".png");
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
