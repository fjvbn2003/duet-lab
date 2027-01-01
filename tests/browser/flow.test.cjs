// Exercise the exact artifact a reader opens offline, including disabled scripts and print.
const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");
const home = resolve(__dirname, "../..");
const url = pathToFileURL(resolve(home, "docs/flow.html")).href;
const data = JSON.parse(readFileSync(resolve(home, "handbook/flows.json")));
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
let browser;
before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
});
after(async () => browser?.close());

async function open(t, width, query, options = {}) {
  const page = await browser.newPage({
    viewport: { width, height: 820 },
    offline: true,
    serviceWorkers: "block",
    reducedMotion: "reduce",
    ...options,
  });
  page.setDefaultTimeout(4500);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (req) => {
    if (!req.url().startsWith("file:")) errors.push(req.url());
  });
  t.after(async () => {
    await page.close();
    assert.deepEqual(errors, []);
  });
  await page.goto(url + query);
  return page;
}

async function accessible(page) {
  const result = await page.evaluate(async () => {
    const { violations } = await axe.run(document, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
    });
    return violations.map(({ id, nodes }) => [id, nodes.map((n) => n.target)]);
  });
  assert.deepEqual(result, []);
}

test("Keep each value with its node in the narrow transcript, even without scripts", async (t) => {
  const page = await open(t, 375, "?lang=ko", { javaScriptEnabled: false });
  for (const width of [375, 320, 412]) {
    await page.setViewportSize({ width, height: 800 });
    const checked = await page.evaluate(() => {
      const facts = [...document.querySelectorAll(".facts")];
      const split = [];
      for (const line of facts) {
        const values = line.querySelectorAll("b");
        for (const [i, label] of [".left", ".right"].entries()) {
          const reading = document.createRange();
          reading.setStartBefore(line.querySelector(label));
          reading.setEndAfter(values[i]);
          const height = reading.getBoundingClientRect().height;
          if (height > parseFloat(getComputedStyle(line).lineHeight) * 1.5) {
            split.push(line.closest("article").id + " " + values[i].textContent);
          }
        }
      }
      return { count: facts.length, split, overflow: document.documentElement.scrollWidth > innerWidth };
    });
    assert.deepEqual(checked, { count: 96, split: [], overflow: false }, "width " + width);
  }
});

for (const [lang, width] of [
  ["en", 1240],
  ["ko", 320],
]) {
  test("Every recovery choice, evidence and stop condition · " + lang, async (t) => {
    const page = await open(t, width, "?lang=" + lang);
    await page.evaluate(axe);
    const toolBar = page.locator(".bar:visible");
    assert.equal(await toolBar.count(), 1);
    assert.equal(await toolBar.getAttribute("lang"), lang);
    await accessible(page);
    for (const [name, row] of Object.entries(data)) {
      await toolBar.locator("select").selectOption(name);
      const item = page.locator("article:visible");
      assert.equal(await item.getAttribute("id"), lang + "-" + name);
      assert.equal(await item.locator(".back").isDisabled(), true);
      for (let step = 1; step <= 4; step++) {
        const expected = row.frames[step - 1];
        // At phone widths only the number fits, but each button still needs its full name.
        const name = step + " " + expected[lang][0];
        const button = item.locator(".timeline").getByRole("button", { name, exact: true });
        assert.equal(await button.getAttribute("data-scene"), String(step));
        if (step > 1) await item.locator(".next").click();
        assert.equal(await item.locator(".now").innerText(), expected[lang][0]);
        assert.equal(await item.locator(".narration").textContent(), expected[lang][1]);
        assert.equal(await item.locator(".sign-" + expected.flow).getAttribute("opacity"), "1");
        assert.equal(await item.locator(".route").textContent(), expected[lang][2]);
        assert.equal(await item.locator("[aria-current=step]").getAttribute("data-scene"), String(step));
        assert.equal(await item.locator(".question").isVisible(), step >= 3);
        const actual = await item.evaluate((el) => {
          const svg = el.querySelector(".rack");
          const overflow = [...el.querySelectorAll("button"), document.documentElement]
            .filter((n) => n.scrollWidth > n.clientWidth + 1)
            .map((n) => n.textContent.slice(0, 32));
          const values = Array.from(svg.querySelectorAll(".node-a,.node-b"), (v) => v.textContent);
          const clipped = Array.from(svg.querySelectorAll(".route,.node-a,.node-b"))
            .filter((n) => n.getBBox().width > 208)
            .map((n) => n.textContent);
          return { values, overflow, clipped, motion: svg.getAnimations({ subtree: true }).length };
        });
        assert.deepEqual(
          actual,
          { values: [expected.a, expected.b], overflow: [], clipped: [], motion: 0 },
          name + " · " + step,
        );
        if (step === 3) {
          assert.equal(await item.locator(".response").isVisible(), false);
          await item.locator("[data-answer='" + (1 - row.correct) + "']").click();
          assert.equal(await item.locator(".no").isVisible(), true);
          assert.equal(await item.locator(".yes").isVisible(), false);
          await item.locator("[data-answer='" + row.correct + "']").click();
          assert.equal(await item.locator(".yes").isVisible(), true);
          assert.equal(await item.locator(".no").isVisible(), false);
          assert.ok((await item.locator(".response").textContent()).includes(row[lang][5]));
          if (name === "sqliteduet") await accessible(page);
        }
      }
      assert.equal(await item.locator(".answers").isVisible(), false);
      assert.equal(await item.locator(".response").isVisible(), true);
      assert.equal(await item.locator(".next").isDisabled(), true);
    }
  });
}

test("Playback pauses for the decision and remembers the selected evidence in both languages", async (t) => {
  const page = await open(t, 390, "?lang=ko&tool=weedduet", { reducedMotion: "no-preference" });
  const item = page.locator("article:visible");
  await page.clock.install();
  await item.locator(".playback").click();
  assert.equal(await item.locator(".playback").getAttribute("data-mode"), "pause");
  const packet = item.locator(".parcel");
  assert.equal(await packet.evaluate((p) => getComputedStyle(p).animationDirection), "reverse");
  await item.locator(".playback").press("Escape");
  await page.clock.fastForward(30000);
  assert.equal(await packet.evaluate((p) => getComputedStyle(p).animationPlayState), "paused");
  assert.equal(await item.locator(".position span").innerText(), "1");
  await item.locator(".playback").click();
  await page.clock.runFor(30000);
  assert.equal(await item.locator(".position span").innerText(), "3");
  assert.equal(await item.locator(".playback").getAttribute("data-mode"), "reveal");
  assert.equal(await item.locator(".response").isVisible(), false);
  await item.locator("[data-answer='0']").click();
  await item.locator(".switch").click();
  assert.equal(await item.getAttribute("id"), "en-weedduet");
  assert.equal(await item.locator(".position span").innerText(), "3");
  assert.equal(await item.locator("[data-answer='0']").getAttribute("aria-pressed"), "true");
  assert.equal(await page.locator("nav:visible").count(), 1);
  await item.locator(".playback").press("ArrowRight");
  assert.equal(await item.locator(".position span").innerText(), "4");
  await page.keyboard.press("Home");
  assert.equal(await item.locator(".position span").innerText(), "1");
  await page.keyboard.press("End");
  assert.equal(await item.locator(".position span").innerText(), "4");
  await item.locator(".playback").click();
  await page.clock.runFor(16000);
  assert.equal(await item.locator(".position span").innerText(), "3");
  assert.equal(await item.locator(".response").isVisible(), false);
});

test("Deep links, print a single case and restore the current scene", async (t) => {
  const page = await open(t, 820, "?tool=etcdduet&lang=en&step=2");
  const item = page.locator("article:visible");
  assert.equal(await item.getAttribute("id"), "en-etcdduet");
  await page.evaluate(() => window.dispatchEvent(new Event("beforeprint")));
  await page.emulateMedia({ media: "print" });
  assert.equal(await item.locator(".node-b").textContent(), "259");
  assert.equal(await item.locator(".response").isVisible(), true);
  assert.equal(await item.locator(".next").isVisible(), false);
  assert.equal(await item.locator(".frame:visible").count(), 4);
  await page.emulateMedia({ media: "screen" });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  assert.equal(await item.locator(".node-b").textContent(), "?");
  await page.goto(url + "?lang=invalid&tool=__proto__&step=%3Cscript%3E");
  assert.equal(await item.getAttribute("data-tool"), "sqliteduet");
  assert.equal(await item.locator(".position span").innerText(), "1");
  await page.goto(url + "?lang=ko&tool=pgduet&step=3");
  await item.locator(".switch").click();
  await page.reload();
  assert.equal(await item.getAttribute("id"), "en-pgduet");
  assert.equal(await item.locator(".position span").innerText(), "3");
});

test("All cases remain readable without JavaScript", async (t) => {
  const page = await open(t, 320, "#ko-couchduet", { javaScriptEnabled: false });
  assert.equal(await page.locator("article:visible").count(), 24);
  assert.equal(await page.locator("button:visible,select:visible").count(), 0);
  assert.equal(await page.locator(".frame:visible").count(), 96);
  assert.equal(await page.locator(".response:visible").count(), 24);
  assert.equal(await page.locator("#contents a").count(), 24);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 320);
});

test("Print the complete language edition from any tool without losing the current view", async (t) => {
  const page = await open(t, 820, "?tool=s3duet&lang=ko&step=1");
  await page.evaluate(() => {
    window.print = () => window.dispatchEvent(new Event("beforeprint"));
  });
  const initialTitle = await page.title();
  await page.locator("article:visible .booklet").click();
  assert.equal(await page.title(), "Duet Lab · 그림으로 보는 복구 사례 12개");
  await page.emulateMedia({ media: "print" });
  assert.equal(await page.locator("article:visible").count(), 12);
  assert.equal(await page.locator("article[lang=en]:visible").count(), 0);
  assert.equal(await page.locator(".response:visible").count(), 12);
  assert.equal(await page.locator(".frame:visible").count(), 48);
  await page.emulateMedia({ media: "screen" });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  assert.equal(await page.title(), initialTitle);
  assert.equal(await page.locator("article:visible").getAttribute("id"), "ko-s3duet");
  assert.equal(await page.locator("article:visible .position span").innerText(), "1");
});

test("One downloaded file keeps both languages and the transcript, with links back to the public site", async (t) => {
  const { mkdtempSync, rmSync } = require("node:fs");
  const { tmpdir } = require("node:os");
  const site = mkdtempSync(resolve(tmpdir(), "Duet 그림 "));
  t.after(() => rmSync(site, { recursive: true, force: true }));
  const html = readFileSync(resolve(home, "docs/flow.html"));
  const server = require("node:http").createServer((req, res) => {
    if (req.method !== "GET" || req.url.split("?")[0] !== "/duet-lab/flow.html") {
      res.writeHead(404).end();
      return;
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(html);
  });
  t.after(() => server.close());
  await new Promise((ok, fail) => {
    server.once("error", fail);
    server.listen(0, "127.0.0.1", ok);
  });
  const page = await browser.newPage({ serviceWorkers: "block", viewport: { width: 390, height: 820 } });
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  t.after(async () => {
    await page.close();
    assert.deepEqual(errors, []);
  });
  await page.goto(
    "http://127.0.0.1:" + server.address().port + "/duet-lab/flow.html?lang=ko&tool=gitduet&step=3",
  );
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.locator("article:visible a[download]").press("Enter", { timeout: 2000 }),
  ]);
  const saved = resolve(site, "Duet-recovery.html");
  assert.equal(download.suggestedFilename(), "Duet-recovery.html");
  await download.saveAs(saved);
  assert.deepEqual(readFileSync(saved), readFileSync(resolve(home, "docs/flow.html")));
  await page.context().setOffline(true);
  await page.goto(pathToFileURL(saved).href + "?lang=en&tool=gitduet&step=3");
  const article = page.locator("article:visible");
  assert.equal(await article.getAttribute("id"), "en-gitduet");
  assert.equal(await article.locator(".frame").count(), 4);
  assert.equal(await article.locator(".node-b").textContent(), "retired");
  assert.equal(
    await article.locator(".switch").evaluate((el) => new URL(el.href).pathname),
    new URL(page.url()).pathname,
  );
  assert.equal(await article.locator("a[download]").isVisible(), false);
  const targets = await article
    .locator(".links a:not(.index):not([download])")
    .evaluateAll((a) => a.map((x) => x.href));
  assert.ok(targets.includes("https://fjvbn2003.github.io/duet-lab/cases/gitduet.html"));
  assert.ok(targets.every((href) => href.startsWith("https://")));
});

test("A cut draws an interruption and never animates a packet to the peer", async (t) => {
  const page = await open(t, 960, "?lang=en&tool=pgduet", { reducedMotion: "no-preference" });
  const item = page.locator("article:visible");
  const animations = () =>
    item
      .locator(".rack")
      .evaluate((el) => el.getAnimations({ subtree: true }).map((anim) => anim.animationName));
  assert.deepEqual(await animations(), []);
  await item.locator(".next").click();
  assert.deepEqual(await animations(), ["interrupt"]);
  await item.locator(".next").click();
  assert.deepEqual(await animations(), ["review"]);
  await item.locator(".next").click();
  assert.deepEqual(await animations(), ["packet"]);
  await page.emulateMedia({ reducedMotion: "reduce" });
  assert.deepEqual(await animations(), []);
});
