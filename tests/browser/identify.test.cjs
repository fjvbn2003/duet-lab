// The browser reads at most one executable. Full folder checks belong to the CLI.
const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");
const url = pathToFileURL(resolve(__dirname, "../../docs/identify.html")).href;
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

for (const enabled of [false, true]) {
  test("pgduet rollback by keyboard, JS " + enabled, async t => {
    const p = await open(t, "?lang=en", { javaScriptEnabled: enabled });
    await p.locator("#step2").focus();
    assert.equal(await p.locator("tr.diff:visible").innerText().then(text => text.includes("lib/serve.py")), true);
    await p.keyboard.press("ArrowLeft");
    assert.equal(await p.locator("tr.diff:visible").count(), 3);
    await p.keyboard.press("ArrowRight");
    await p.keyboard.press("ArrowRight");
    assert.equal(await p.locator("tr.diff:visible").count(), 0);
    assert.match(await p.locator(".answer:visible").innerText(), /rc1, rc2/);
    await p.locator("#korean").press("Space");
    assert.match(await p.locator(".answer:visible").innerText(), /다른 도구/);
    assert.equal(await p.locator("#picker").isVisible(), enabled);
    await p.emulateMedia({ media: "print" });
    assert.equal(await p.locator(".panel:visible").count(), 3);
    assert.equal(await p.locator("#mine").isVisible(), false);
  });
}

test("Korean and English controls fit each example and do not fetch scripts", async t => {
  const p = await open(t, "?lang=ko&step=3");
  assert.equal(await p.locator("#step3").isChecked(), true);
  await p.evaluate(axe);
  for (const lang of ["ko", "en"]) {
    assert.equal(await p.locator("html").getAttribute("lang"), lang);
    for (const width of [320, 390, 710, 711, 960]) {
      await p.setViewportSize({ width, height: 780 });
      for (const step of [1, 2, 3]) {
        await p.locator('label[for="step' + step + '"]').click();
        await p.locator("#view" + step).waitFor();
        assert.deepEqual(await p.evaluate(() =>
          [...document.querySelectorAll("html, table, pre")].filter(el => el.scrollWidth > el.clientWidth + 1)
            .map(el => el.tagName)), []);
      }
    }
    const issues = await p.evaluate(async () => (await axe.run()).violations.map(x => x.id));
    assert.deepEqual(issues, []);
    await p.locator("#korean").press("Space");
  }
});

const pick = (page, buffer) => page.locator("#file").setInputFiles({
  name: "private-name", mimeType: "application/octet-stream", buffer,
});

test("a late read cannot replace a later result or undo Clear", async t => {
  const p = await open(t, "?lang=en");
  const sha = require("../../examples/rc2/clients.lock.json").s3duet.files["bin/s3duet"];
  // Keep the client code out of the checkout. Model a paused read and its reviewed digest.
  await p.evaluate(digest => {
    window.resume = [];
    File.prototype.arrayBuffer = function () {
      return new Promise(done => window.resume.push(() => done(new ArrayBuffer(this.size))));
    };
    crypto.subtle.digest = async () => Uint8Array.from(digest.match(/../g), b => parseInt(b, 16)).buffer;
  }, sha);
  const result = p.locator("#result");
  await pick(p, Buffer.alloc(12));
  await pick(p, Buffer.alloc(0));
  await p.evaluate(() => window.resume.shift()());
  assert.match(await result.innerText(), /1 MiB/);
  assert.equal(await result.locator("a").count(), 0);
  await pick(p, Buffer.alloc(33));
  await p.locator("#clear").click();
  await p.evaluate(() => window.resume.shift()());
  assert.equal(await result.innerText(), "");
  await pick(p, Buffer.alloc(17));
  await p.evaluate(() => window.resume.shift()());
  await p.locator("#warning").waitFor();
  assert.equal(await result.locator("a").count(), 2);
  await p.locator("#korean").press("Space");
  assert.match(await p.locator("#warning").innerText(), /원래 마감/);
  assert.doesNotMatch(await p.locator("body").innerText(), /private-name/);
  await pick(p, Buffer.alloc(1048577));
  assert.equal(await p.locator("#warning").isVisible(), false);
  assert.equal(await result.locator("a").count(), 0);
  await p.locator("#clear").click();
  assert.equal(await p.locator("#file:focus").count(), 1);
});
