// Use only the baked-in sample, both on disk and with scripts disabled.
const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");
const url = pathToFileURL(resolve(__dirname, "../../docs/receipts.html")).href;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
let browser;

before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
});
after(async () => browser?.close());

async function open(t, query, options = {}) {
  const page = await browser.newPage({
    viewport: { width: 360, height: 800 }, reducedMotion: "reduce",
    offline: true, serviceWorkers: "block", ...options,
  });
  page.setDefaultTimeout(5000);
  const failures = [];
  page.on("request", r => { if (!r.url().startsWith("file:")) failures.push(r.url()); });
  page.on("pageerror", e => failures.push(e.message));
  page.on("console", m => { if (m.type() === "error") failures.push(m.text()); });
  t.after(async () => { await page.close(); assert.deepEqual(failures, []); });
  await page.goto(url + query);
  return page;
}

async function layout(page) {
  for (const width of [320, 390, 561, 812, 1280]) {
    await page.setViewportSize({ width, height: 810 });
    const overlong = await page.locator("article:visible, table:visible, pre:visible").evaluateAll(
      items => items.filter(node => node.scrollWidth > node.clientWidth + 1).map(e => e.tagName)
    );
    assert.deepEqual(overlong, [], "overflow at " + width);
  }
  const issues = await page.evaluate(async () => (await axe.run()).violations.map(x => x.id));
  assert.deepEqual(issues, []);
}

for (const lang of ["ko", "en"]) {
  test(lang + " | align the missing receipt with the keyboard, switch languages and return", async t => {
    const page = await open(t, "?lang=" + lang);
    const article = page.locator("article:visible");
    assert.equal(await article.getAttribute("lang"), lang);
    const ids = article.locator("tbody tr:visible th");
    const btn = article.getByRole("button");
    assert.deepEqual(await ids.allTextContents(), ["r-001", "r-002", "r-004", "r-005"]);
    assert.equal(await article.locator(".number:visible b").textContent(), "2");
    await page.evaluate(axe);
    await layout(page);
    await btn.focus();
    await page.keyboard.press("Enter");
    await page.waitForURL("**#r-003");
    await article.locator("tr.omission").waitFor();
    assert.equal(await btn.getAttribute("aria-expanded"), "true");
    assert.equal(await article.locator("button:focus").count(), 1);
    assert.equal(await article.locator(".number:visible b").textContent(), "3");
    assert.equal(await ids.nth(2).textContent(), "r-003");
    const cells = article.locator("tr.omission td");
    assert.deepEqual(await cells.locator("span[aria-hidden]").allTextContents(), ["—", "—"]);
    assert.equal(await cells.last().textContent(), "charge-3");
    assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
    await layout(page);
    await page.goBack();
    await article.locator("tr.omission").waitFor({ state: "hidden" });
    await page.goForward();
    await article.locator("tr.omission").waitFor();
    const other = lang === "ko" ? "en" : "ko";
    await article.locator(".switch").click();
    await page.waitForURL("**?lang=" + other + "#r-003");
    assert.equal(await article.getAttribute("lang"), other);
    await article.locator("tr.omission").waitFor();
    await btn.press("Space");
    await article.locator("tr.omission").waitFor({ state: "hidden" });
    assert.equal(await btn.getAttribute("aria-expanded"), "false");
    await page.emulateMedia({ media: "print" });
    assert.equal(await article.locator("tr.omission:visible").count(), 1);
    assert.equal(await article.locator(".number:visible b").textContent(), "3");
    assert.equal(await btn.count(), 0);
  });
}

test("both languages show the full receipt and a separate CLI example without JavaScript", async t => {
  const page = await open(t, "", { javaScriptEnabled: false });
  assert.equal(await page.locator("article:visible").count(), 2);
  assert.equal(await page.locator("button:visible").count(), 0);
  for (const lang of ["ko", "en"]) {
    const a = page.locator("article#" + lang);
    assert.equal(await a.locator("tr.omission:visible").count(), 1);
    assert.match(await a.locator("pre.lines").textContent(), /r-003\tack\tmissing\tmissing\tequal/);
    assert.equal(await a.locator(".command").textContent(), "python3 -B examples/acknowledgements.py");
  }
});
