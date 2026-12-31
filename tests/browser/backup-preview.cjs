// Keep the three drawings together in a link preview, without giving away the answers.
const assert = require("node:assert/strict");
const { lstatSync, realpathSync, writeFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

async function capture() {
  const dir = resolve(__dirname, "../../docs");
  assert.equal(realpathSync(dir), dir);
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  const browser = await chromium.launch({ ...chrome, chromiumSandbox: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1, reducedMotion: "reduce",
      offline: true, serviceWorkers: "block", javaScriptEnabled: false,
    });
    await page.goto(pathToFileURL(resolve(dir, "backup.html")).href);
    const source = await page.evaluate(() => ({
      brand: document.querySelector(".brand").outerHTML,
      css: document.querySelector("style").textContent,
      title: document.querySelector("#en h1").textContent,
      korean: document.querySelector("#ko h1").textContent,
      drawings: [...document.querySelectorAll("#en .trial")].map(trial => ({
        n: trial.querySelector("h2 span").textContent,
        svg: trial.querySelector("svg.copy").outerHTML,
        rows: [...trial.querySelectorAll(".ledger text")].map(t => t.textContent),
      })),
    }));
    assert.deepEqual(source.drawings.map(x => x.rows.slice(1)), [["42"], ["42", "43"], ["42", "43"]]);
    const panels = source.drawings.map(d => `<figure><b>${d.n}</b>${d.svg}</figure>`).join("");
    await page.goto("about:blank");
    await page.setContent(`<!doctype html><html lang="en"><meta charset="utf-8">
      <style>${source.css}
      body { padding: 20px 50px 0; }
      header { padding-block: 8px 15px; border-width: 3px; }
      .brand { font-size: 30px; }
      .brand svg { width: 46px; }
      header b { font: 700 26px var(--mono); }
      h1 { margin: 38px 0 7px; font-size: 74px; }
      p { font-size: 39px; font-weight: 730; letter-spacing: -.04em; color: var(--blue); }
      section { display: grid; margin-top: 33px; grid-template-columns: repeat(3, 1fr); gap: 20px; }
      figure { border-width: 3px; padding: 13px 13px 22px; }
      figure b { font: 700 25px var(--mono); color: var(--blue); padding-left: 7px; }
      .copy { margin: 14px 0 0; }
      </style><body>
      <header>${source.brand}<b>SQLite</b></header>
      <h1>${source.title}</h1><p lang="ko">${source.korean}</p>
      <section>${panels}</section></body></html>`);
    await page.evaluate(() => document.fonts.ready);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 1200);
    const panel = await page.locator("section").boundingBox();
    assert.ok(panel.height > 225 && panel.y + panel.height < 610);
    const output = resolve(dir, "backup.png");
    const previous = lstatSync(output, { throwIfNoEntry: false });
    if (previous) assert.ok(previous.isFile() && previous.nlink === 1);
    const png = await page.screenshot({ type: "png", animations: "disabled" });
    assert.ok(png.length < 240000);
    writeFileSync(output, png);
  } finally {
    await browser.close();
  }
}

capture().catch(error => { console.error(error); process.exitCode = 1; });
