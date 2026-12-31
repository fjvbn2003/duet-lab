// Read the same three trials on a small screen, on paper and without a network.
const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");
const file = pathToFileURL(resolve(__dirname, "../../docs/reply.html")).href;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const runs = JSON.parse(readFileSync(resolve(__dirname, "../../handbook/reply.json"), "utf8")).runs;
let browser;
before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
});
after(async () => browser.close());

async function open(t, query, options = {}) {
  const page = await browser.newPage({
    viewport: { width: 320, height: 780 }, offline: true, serviceWorkers: "block",
    reducedMotion: "reduce", locale: "ko-KR", ...options
  });
  page.setDefaultTimeout(6000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("request", r => { if (r.url().split(/[?#]/)[0] !== file) errors.push(r.url()); });
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(file + query);
  return page;
}

async function check(page, lang, trial, step) {
  const row = runs[trial - 1];
  const main = page.locator(".sheet:visible");
  const article = main.locator("article:visible");
  assert.equal(await main.getAttribute("lang"), lang);
  assert.equal(await page.locator("html").getAttribute("lang"), lang);
  assert.equal(await main.getAttribute("data-stage"), String(step));
  assert.equal(await main.locator("[aria-current=step]").getAttribute("data-step"), String(step));
  assert.equal(await article.getAttribute("id"), await main.locator("[data-run][aria-pressed=true]").getAttribute("aria-controls"));
  assert.equal(await article.getAttribute("data-trial"), String(trial));
  assert.equal(await article.locator(".missing code").innerText(), String(row.next_key));
  assert.equal(await article.locator(".spool li:nth-child(3) code").innerText(), String(row.last_reply));
  assert.equal(await article.locator(".readout:visible").count(), 1);
  assert.equal(await article.locator(".record>div:visible").count(), 1);
  const expected = [["—", "—"], ["—", String(row.b_confirmed_keys)], [String(row.next_on_a), String(row.next_on_b)]];
  assert.deepEqual(await article.locator(".server strong:visible").allInnerTexts(), expected[step - 1]);
  if (step === 2) assert.match(await article.locator(".record").innerText(), new RegExp("BETWEEN 1 AND " + row.last_reply));
  if (step === 3) assert.match(await article.locator(".record").innerText(), new RegExp("WHERE id = " + row.next_key));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
}

test("Check all nine readings with keys alone and keep the current number when switching languages", async t => {
  const page = await open(t, "?lang=ko&trial=0&step=4");
  await check(page, "ko", 2, 1);
  for (const lang of ["ko", "en"]) {
    const main = page.locator(".sheet:visible");
    await main.locator("[data-run='2']").press("Home");
    for (const trial of [1, 2, 3]) {
      if (trial > 1) await main.locator('[data-run="' + (trial - 1) + '"]').press("ArrowRight");
      assert.equal(await main.locator("[data-run]:focus").getAttribute("data-run"), String(trial));
      for (const step of [1, 2, 3]) {
        if (step > 1) await main.locator('.action').press("Enter");
        await check(page, lang, trial, step);
        assert.match(await main.locator("[role=status]").textContent(), new RegExp(String(runs[trial - 1].next_key)));
      }
      await main.locator("[data-step='3']").press("ArrowLeft");
      await check(page, lang, trial, 2);
    }
    if (lang === "ko") await main.locator("summary").press("Enter");
    await main.locator("[data-lang]").press("Enter");
    await check(page, lang === "ko" ? "en" : "ko", 3, 2);
    assert.equal(await page.locator(".sheet:visible details[open]").count(), 1);
    assert.equal(await page.locator(".sheet:visible [data-lang]:focus").count(), 1);
  }
  assert.equal(await page.locator(".save:visible").count(), 0);
});

test("Printing at any step shows all three outcomes and the last line of each log", async t => {
  const page = await open(t, "?lang=en&trial=3&step=2");
  const main = page.locator(".sheet:visible");
  await check(page, "en", 3, 2);
  await page.emulateMedia({ media: "print" });
  assert.deepEqual(await main.locator(".spool li:visible code").allInnerTexts(), ["165", "168", "172"]);
  assert.deepEqual(await main.locator(".server strong:visible").allInnerTexts(), ["0", "0", "1", "1", "0", "0"]);
  assert.equal(await page.locator("button:visible").count(), 0);
  assert.equal(await main.locator(".record code:visible").count(), 3);
  // Printing reveals results hidden on screen. Their key, count and unit must stay on one line.
  const lines = await main.locator(".server [data-state='3']").evaluateAll(nodes =>
    nodes.map(node => {
      const rects = Array.from(node.children, part => part.getBoundingClientRect());
      return Math.max(...rects.map(r => r.top)) < Math.min(...rects.map(r => r.bottom));
    })
  );
  assert.deepEqual(lines, [true, true, true, true, true, true]);
  await page.emulateMedia({ media: "screen" });
  await check(page, "en", 3, 2);
});

test("The page plays only on request, stops for the notes, and holds the result", async t => {
  const page = await open(t, "?lang=en");
  const main = page.locator(".sheet:visible");
  await page.clock.install({ time: new Date("2030-01-01T12:00:00Z") });
  await page.clock.pauseAt(new Date("2030-01-01T12:00:05Z"));
  await page.clock.runFor(20000);
  await check(page, "en", 2, 1);
  const click = selector => main.locator(selector).evaluate(b => b.click());
  await click(".play");
  await page.clock.runFor(6500);
  await check(page, "en", 2, 2);
  await click("summary");
  await page.clock.runFor(20000);
  await check(page, "en", 2, 2);
  await click("summary");
  await click(".play");
  await page.clock.runFor(16000);
  await check(page, "en", 2, 3);
  assert.equal(await main.locator(".play").getAttribute("aria-pressed"), "false");
  await click(".play");
  await page.clock.runFor(500);
  await click(".play");
  await page.clock.runFor(15000);
  await check(page, "en", 2, 1);
});

test("Read the client log and count the rows on a phone or desktop", async t => {
  const page = await open(t, "?lang=ko&trial=2&step=3");
  await page.evaluate(axe);
  for (const width of [320, 760, 761, 1160]) {
    await page.setViewportSize({ width, height: 800 });
    const main = page.locator(".sheet:visible");
    for (const lang of ["ko", "en"]) {
      await check(page, lang, 2, 3);
      assert.equal(await main.locator("article:visible .server h4 b[aria-hidden=true]").count(), 2);
      const heights = await main.locator("nav button").evaluateAll(bs => bs.map(b => b.clientHeight));
      assert.equal(new Set(heights).size, 1);
      if ([320, 1160].includes(width)) {
        assert.deepEqual(await page.evaluate(async () => (await axe.run()).violations.map(v => v.id)), []);
      }
      await main.locator("[data-lang]").click();
    }
  }
});

test("Both languages remain readable when scripts are disabled", async t => {
  const page = await open(t, "", { javaScriptEnabled: false });
  assert.equal(await page.locator("button:visible").count(), 0);
  for (const lang of ["ko", "en"]) {
    const main = page.locator('.sheet[lang="' + lang + '"]');
    assert.equal(await main.locator("article:visible").count(), 3);
    assert.equal(await main.locator(".readout:visible").count(), 9);
    assert.equal(await main.locator(".record code:visible").count(), 6);
    assert.equal(await main.locator("article [data-key='169'][data-count='1']:visible").count(), 1);
  }
});

test("The offline bundle keeps the step on refresh and opens its own companion pages", async t => {
  const page = await open(t, "#read-en-1-2");
  await check(page, "en", 1, 2);
  const main = page.locator(".sheet:visible");
  await main.locator(".action").click();
  await main.locator("[data-lang]").click();
  assert.equal(new URL(page.url()).hash, "#read-ko-1-3");
  await page.reload();
  await check(page, "ko", 1, 3);
  assert.deepEqual(await main.locator("[data-local]").evaluateAll(as => as.map(a => a.href)), [
    new URL("receipts.html?lang=ko", file).href,
    new URL("xa.html?lang=ko", file).href
  ]);
});

test("A shared lookup survives reload. The download contains every trial in both languages", async t => {
  const { mkdtempSync, rmSync } = require("node:fs");
  const { tmpdir } = require("node:os");
  const { createServer } = require("node:http");
  const html = readFileSync(new URL(file));
  const dir = mkdtempSync(resolve(tmpdir(), "duet-replies-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const requests = [];
  const server = createServer((request, response) => {
    if (request.method !== "GET" || request.url.split("?")[0] !== "/duet-lab/reply.html") {
      requests.push(request.url);
      return response.writeHead(404).end();
    }
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(html);
  });
  t.after(() => server.close());
  await new Promise((ok, fail) => {
    server.once("error", fail);
    server.listen(0, "127.0.0.1", ok);
  });
  const page = await browser.newPage({ locale: "ko-KR", serviceWorkers: "block", reducedMotion: "reduce" });
  t.after(async () => { await page.close(); assert.deepEqual(requests, []); });
  page.setDefaultTimeout(6000);
  page.on("pageerror", err => requests.push(err.message));
  const base = "http://127.0.0.1:" + server.address().port + "/duet-lab/reply.html";
  const sheet = page.locator(".sheet:visible");
  await page.goto(base + "?lang=en&trial=1&trial=3&step=2");
  await check(page, "en", 2, 2);
  await sheet.locator(".action").click();
  assert.equal(page.url(), base + "?lang=en&trial=2&step=3");
  await page.reload();
  await check(page, "en", 2, 3);
  const waiting = page.waitForEvent("download");
  await sheet.locator(".save").click();
  const download = await waiting;
  assert.equal(download.suggestedFilename(), "Duet-Reply.html");
  const saved = resolve(dir, download.suggestedFilename());
  await download.saveAs(saved);
  assert.deepEqual(readFileSync(saved), html);
  await page.context().setOffline(true);
  await page.goto(pathToFileURL(saved).href);
  await check(page, "ko", 2, 1);
  assert.equal(await page.locator(".save:visible").count(), 0);
  await sheet.locator('[data-run="1"]').click();
  await sheet.locator('[data-step="3"]').click();
  await sheet.locator("[data-lang]").click();
  await page.reload();
  await check(page, "en", 1, 3);
  assert.deepEqual(await sheet.locator("[data-local]").evaluateAll(links => links.map(a => a.href)), [
    "https://fjvbn2003.github.io/duet-lab/receipts.html?lang=en",
    "https://fjvbn2003.github.io/duet-lab/xa.html?lang=en"
  ]);
});

test("Printing from the page pauses playback without changing the lookup", async t => {
  const page = await open(t, "?lang=ko&trial=1&step=2", { viewport: { width: 390, height: 800 } });
  const main = page.locator(".sheet:visible");
  await page.evaluate(() => {
    window.print = () => {
      const sheet = document.querySelector(".sheet:not([hidden])");
      window.printed = [sheet.lang, sheet.dataset.stage, sheet.querySelector(".play").getAttribute("aria-pressed")];
    };
  });
  await main.locator(".play").click();
  assert.equal(await main.locator(".print-all").count(), 1);
  await main.locator(".print-all").press("Enter");
  assert.deepEqual(await page.evaluate(() => window.printed), ["ko", "2", "false"]);
  await check(page, "ko", 1, 2);
});
