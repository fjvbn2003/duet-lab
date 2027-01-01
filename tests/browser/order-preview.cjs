// Compose the public link preview from the recorded receipts, without running the exercise.
const assert = require("node:assert/strict");
const { lstatSync, realpathSync, writeFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

async function render() {
  const doc = resolve(__dirname, "../../docs");
  assert.equal(realpathSync(doc), doc);
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  const browser = await chromium.launch({ ...chrome, chromiumSandbox: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1200, height: 630 },
      deviceScaleFactor: 1, reducedMotion: "reduce", javaScriptEnabled: false,
      offline: true, serviceWorkers: "block",
    });
    await page.goto(pathToFileURL(resolve(doc, "order-43.html")).href);
    const parts = await page.evaluate(() => {
      const en = document.querySelector("#en");
      return {
        brand: en.querySelector(".home").innerHTML,
        style: document.querySelector("style").textContent,
        en: en.querySelector("h1").textContent,
        ko: document.querySelector("#ko h1").textContent,
        paper: en.querySelector(".track").outerHTML,
        ids: [...en.querySelectorAll(".slip")].map(
          slip => [...slip.querySelectorAll(".present strong")].map(node => node.textContent)
        ),
        names: [...en.querySelectorAll(".slip")].map(node => node.dataset.file),
        arrows: en.querySelector("[data-act=swap] svg").outerHTML,
      };
    });
    assert.deepEqual(parts.ids, [["42"], ["42", "43"]]);
    assert.deepEqual(parts.names, ["b.after", "b.at-close"]);
    await page.goto("about:blank");
    await page.setContent(`<!doctype html><html lang="en"><meta charset="utf-8">
      <style>${parts.style}
        :root { background: var(--plane); }
        body { padding: 56px; display: grid; grid-template-columns: 452px 1fr; gap: 24px; }
        .home { font-size: 32px; gap: 14px; }
        .home svg { width: 45px; height: 39px; }
        h1 { font-size: 86px; font-weight: 680; letter-spacing: -.022em; line-height: 1.04; margin: 72px 0 20px; text-wrap: balance; }
        p[lang] { font-size: 37px; letter-spacing: -.04em; color: var(--blue); font-weight: 690; }
        .files { margin-top: 54px; display: flex; align-items: center; gap: 17px; }
        .files code { display: block; font-size: 24px; }
        .files svg { width: 39px; height: 39px; color: var(--blue); }
        .track { width: 100%; height: 425px; margin: 34px 0 0; max-width: none; }
        .slip { padding: 29px 25px 16px; border-top-width: 7px; }
        .slip.incomplete { transform: translate(0, 8%) rotate(-4deg); border-color: var(--berry); }
        .slip.complete { transform: translate(103%, -2%) rotate(3deg); border-color: var(--blue); }
        .slip header { padding-bottom: 20px; }
        .slip h3 { font-size: 32px; }
        .slip code { font-size: 23px; }
        .line { margin: 8px 0; }
        .line strong { font-size: 57px; }
        .mark { font-size: 34px; }
        .line span:last-child, .slip .state { font-size: 23px; }
        .slip .state { margin-top: 25px; padding-block: 19px 8px; }
      </style><body>
      <section><div class="home">${parts.brand}</div>
        <h1>${parts.en}</h1><p lang="ko">${parts.ko}</p>
        <div class="files">${parts.arrows}<div>${parts.names.map(n => "<code>--b " + n + "</code>").join("")}</div></div>
      </section>
      ${parts.paper}</body></html>`);
    await page.evaluate(() => document.fonts.ready);
    for (const part of [".home", "h1", "p[lang]", ".files", ".incomplete", ".complete"]) {
      const box = await page.locator(part).boundingBox();
      assert.ok(box.x >= 32 && box.y >= 30 && box.x + box.width <= 1170 && box.y + box.height <= 585, part);
    }
    const png = await page.screenshot({ type: "png", animations: "disabled" });
    assert.ok(png.length < 200000);
    const file = resolve(doc, "order-43.png");
    const prior = lstatSync(file, { throwIfNoEntry: false });
    if (prior) assert.ok(prior.isFile() && prior.nlink === 1);
    writeFileSync(file, png);
  } finally {
    await browser.close();
  }
}

render().catch(error => { console.error(error); process.exitCode = 1; });
