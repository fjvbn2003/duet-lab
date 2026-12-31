// Compare both B reads to the original file IDs, including the exceptional early kill.
const assert = require("node:assert/strict");
const { after, before, test } = require("node:test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");
const address = pathToFileURL(resolve(__dirname, "../../docs/scans.html")).href;
const source = require("../../examples/seaweed-operations.json").experiments;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
let browser;

before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true });
});
after(async () => { if (browser) await browser.close(); });

async function open(t, query, options = {}) {
  const page = await browser.newPage({
    offline: true, serviceWorkers: "block", reducedMotion: "reduce",
    viewport: { width: 390, height: 790 }, ...options,
  });
  const errors = [];
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  await page.route(/^https?:/, r => { errors.push(r.request().url()); return r.abort(); });
  await page.goto(address + query);
  page.setDefaultTimeout(6000);
  return page;
}

async function checkFiles(article, mode, step) {
  assert.equal(await article.locator("input:checked").inputValue(), mode);
  assert.equal(await article.locator("button[aria-pressed=true]").getAttribute("data-index"), String(step));
  for (const i of [0, 1]) {
    const row = source[2 + i].runs.find(r => r.mode === mode);
    const expected = step ? row.b_after[step - 1] : row.b_before;
    const lane = article.locator(".lane").nth(i);
    assert.equal(await lane.locator(".file").count(), 12);
    const files = await lane.locator(".found").evaluateAll(nodes => nodes.map(e => Number(e.textContent)));
    assert.deepEqual(files, expected);
    assert.equal(await lane.locator(".total").innerText(), expected.length + "/12");
    assert.ok((await article.locator(".sr").textContent()).includes(expected.join(", ")));
  }
}

for (const lang of ["ko", "en"]) {
  test(lang + " | check every pair, including a second read and a language switch", async t => {
    const page = await open(t, "?lang=" + lang);
    const article = page.locator("article:visible");
    assert.equal(await article.getAttribute("lang"), lang);
    assert.equal(await article.locator(".save:visible").count(), 0);
    await checkFiles(article, "early", 1);
    for (const row of source[2].runs) {
      await article.locator('input[value="' + row.mode + '"]').press("Space");
      for (const step of [0, 1, 2]) {
        await article.locator("[data-index]").nth(step).press("Enter");
        await checkFiles(article, row.mode, step);
      }
    }
    await article.locator("summary").press("Enter");
    await article.locator(".lang").press("Enter");
    assert.notEqual(await article.getAttribute("lang"), lang);
    assert.equal(await article.locator("details[open] td[data-current]").count(), 2);
    assert.equal(await article.locator(".lang:focus").count(), 1);
    await checkFiles(article, "stop", 2);
    const last = page.url();
    await page.goto(address + "?lang=" + lang + "&mode=bad&step=-1");
    await checkFiles(article, "early", 1);
    await page.goto(last);
    await checkFiles(article, "stop", 2);
    await article.locator("summary").press("Enter");
    for (const width of [320, 439, 440, 570, 821, 1120]) {
      await page.setViewportSize({ width, height: 762 });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }
    await page.evaluate(axe);
    const violations = await page.evaluate(async () => (await axe.run(document)).violations.map(v => v.id));
    assert.deepEqual(violations, []);
  });
}

test("Play starts with B isolated. Pause, resume and the final read are distinct.", async t => {
  const page = await open(t, "?lang=en&mode=early&step=2");
  await page.clock.install();
  const article = page.locator("article:visible");
  const play = article.locator(".play");
  await play.press("Enter");
  await checkFiles(article, "early", 0);
  await page.clock.fastForward(4100);
  await checkFiles(article, "early", 1);
  await play.press("Enter");
  await page.clock.fastForward(9000);
  assert.equal(await play.innerText(), "Resume");
  await checkFiles(article, "early", 1);
  await play.press("Enter");
  await page.clock.fastForward(4100);
  assert.equal(await play.innerText(), "Replay");
  await checkFiles(article, "early", 2);
  await play.press("Enter");
  await article.locator('input[value="partial"]').press("Space");
  await page.clock.fastForward(9000);
  await checkFiles(article, "partial", 0);
});

test("Without JavaScript the two results tables remain available", async t => {
  const page = await open(t, "", { javaScriptEnabled: false });
  assert.equal(await page.locator("article:visible").count(), 2);
  assert.equal(await page.locator("article td:visible").count(), 40);
  assert.equal(await page.locator("button:visible").count(), 0);
  assert.equal(await page.locator(".answer-key:visible").count(), 2);
});
