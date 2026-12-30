// The kit, the public page and its single-file download must work independently.
const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { mkdtempSync, readFileSync, rmSync, existsSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { createServer } = require("node:http");
const { once } = require("node:events");
const { resolve } = require("node:path");
const { pathToFileURL, fileURLToPath } = require("node:url");
const { chromium } = require("playwright-core");
const file = resolve(__dirname, "../../docs/shift.html");
const url = pathToFileURL(file).href;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
let browser;

before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
});
after(async () => browser?.close());

async function open(t, address, options = {}) {
  const page = await browser.newPage({
    viewport: { width: 390, height: 800 }, reducedMotion: "reduce",
    offline: address.startsWith("file:"), serviceWorkers: "block", ...options,
  });
  page.setDefaultTimeout(5000);
  const failures = [];
  await page.route(/^https?:/, r => {
    if (!address.startsWith("file:") && new URL(r.request().url()).origin === new URL(address).origin)
      return r.continue();
    failures.push(r.request().url());
    return r.abort();
  });
  page.on("pageerror", e => failures.push(e.message));
  page.on("console", m => { if (m.type() === "error") failures.push(m.text()); });
  t.after(async () => { await page.close(); assert.deepEqual(failures, []); });
  await page.goto(address);
  return page;
}

for (const lang of ["ko", "en"]) {
  test(lang + " | read all five records, switch languages and start over", async t => {
    const page = await open(t, url + "?lang=" + lang);
    const main = page.locator("[data-language]:visible");
    const article = main.locator("article:visible");
    assert.equal(await main.getAttribute("lang"), lang);
    assert.equal(await main.locator(".save:visible, .network:visible").count(), 0);
    for (let i = 1; i <= 5; ++i) {
      const hash = "#" + lang + "-" + i + "-open";
      const toggle = article.locator(".toggle");
      assert.equal(await article.getAttribute("id"), lang + "-" + i);
      assert.equal(await toggle.getAttribute("aria-expanded"), "false");
      assert.equal(await article.locator(".answer:visible").count(), 0);
      await toggle.press("Space");
      assert.equal(await toggle.getAttribute("aria-expanded"), "true");
      assert.equal(await article.locator(".answer:visible").count(), 1);
      assert.equal(new URL(page.url()).hash, hash);
      await main.locator(".switch").press("Enter");
      assert.notEqual(await main.getAttribute("lang"), lang);
      await main.locator(".switch").press("Enter");
      assert.equal(new URL(page.url()).hash, hash);
      assert.equal(await article.locator("h2:focus").count(), 1);
      const link = await article.locator("a.more").evaluate(a => a.href);
      assert.ok(link.startsWith(new URL(".", url).href));
      assert.ok(existsSync(fileURLToPath(link)), link);
      await article.locator("summary").press("Enter");
      for (const width of [320, 390, 821, 1280]) {
        await page.setViewportSize({ width, height: 810 });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), hash + " / " + width);
      }
      await article.locator(".next").press("Enter");
    }
    assert.equal(await main.locator("li.visited").count(), 5);
    await main.locator("[data-go='2']").press("Enter");
    assert.equal(await article.locator(".answer:visible").count(), 1);
    await main.locator("nav a[data-case='4']").press("Enter");
    await article.locator(".next").press("Enter");
    await main.locator(".restart").press("Enter");
    assert.equal(await page.locator(".visited, details[open]").count(), 0);
    assert.equal(await article.getAttribute("id"), lang + "-1");
    assert.equal(await article.locator(".answer:visible").count(), 0);
    await page.emulateMedia({ media: "print" });
    assert.equal(await page.locator(".paper .page:visible").count(), 2);
    assert.equal(await page.locator(".paper section:visible").count(), 10);
    assert.equal(await page.locator("button:visible").count(), 0);
  });

  test(lang + " | direct links override the browser language", async t => {
    const page = await open(t, url + "#" + lang + "-3-open", {
      locale: lang === "en" ? "ko-KR" : "en-US", bypassCSP: true,
    });
    assert.equal(await page.locator("article:visible").getAttribute("id"), lang + "-3");
    assert.equal(await page.locator(".trace:visible").evaluate(e => getComputedStyle(e).animationName), "none");
    await page.addScriptTag({ content: axe });
    assert.deepEqual(await page.evaluate(async () => (await axe.run()).violations.map(v => v.id)), []);
  });
}

test("a saved workbook keeps the evidence and uses public links for the other demos", async t => {
  const dir = mkdtempSync(resolve(tmpdir(), "duet-shift-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const bytes = readFileSync(file);
  const server = createServer((req, res) => {
    if (req.url.split("?")[0] !== "/duet-lab/shift.html") return res.writeHead(404).end();
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(bytes);
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  try {
    const address = "http://127.0.0.1:" + server.address().port + "/duet-lab/shift.html?lang=ko";
    const page = await open(t, address);
    const saved = page.waitForEvent("download");
    await page.locator(".save:visible").click();
    const file = await saved;
    assert.equal(file.suggestedFilename(), "Duet-Shift.html");
    const path = resolve(dir, file.suggestedFilename());
    await file.saveAs(path);
    assert.ok(readFileSync(path).equals(bytes));
    const offline = await open(t, pathToFileURL(path).href, { locale: "ko-KR" });
    assert.equal(await offline.locator("[data-language]:visible").getAttribute("lang"), "ko");
    assert.equal(await offline.locator(".save:visible").count(), 0);
    assert.equal(await offline.locator(".network:visible").count(), 1);
    const demos = offline.locator("a.more[href^='https://fjvbn2003.github.io/duet-lab/']");
    assert.equal(await demos.count(), 10);
    await offline.locator(".toggle:visible").press("Enter");
    assert.equal(await offline.locator(".answer:visible").count(), 1);
  } finally {
    server.close();
    server.closeAllConnections();
  }
});

test("all records and answers are available without JavaScript", async t => {
  const page = await open(t, url, { javaScriptEnabled: false });
  assert.equal(await page.locator("article:visible").count(), 10);
  assert.equal(await page.locator(".answer:visible").count(), 10);
  assert.equal(await page.locator("figure:visible").count(), 20);
  assert.equal(await page.locator("button:visible").count(), 0);
});
