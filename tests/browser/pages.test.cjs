// Exercise the generated files exactly as a reader would open them offline.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { before, after, test } = require("node:test");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

const root = resolve(__dirname, "../..");
const example = (name) => JSON.parse(readFileSync(resolve(root, "examples", name), "utf8"));
const axeScript = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const layouts = [["en", 1280], ["ko", 320]];
const engines = example("results.json").runs.map((run) => run.engine);

let browser;
before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
});
after(async () => browser?.close());

async function open(t, file, lang, width) {
  const page = await browser.newPage({
    viewport: { width, height: 840 },
    reducedMotion: "reduce",
    offline: true,
    serviceWorkers: "block",
  });
  page.setDefaultTimeout(5000);
  const issues = [];
  page.on("pageerror", (error) => issues.push(error.message));
  page.on("request", (request) => {
    const scheme = new URL(request.url()).protocol;
    if (!["file:", "data:", "blob:"].includes(scheme)) issues.push("Network request from " + file);
  });
  t.after(async () => {
    await page.close();
    assert.deepEqual(issues, []);
  });
  const url = pathToFileURL(resolve(root, "docs", file));
  url.searchParams.set("lang", lang);
  await page.goto(url.href);
  assert.equal(await page.getAttribute("html", "lang"), lang);
  await page.evaluate(axeScript);
  await audit(page);
  return page;
}

async function audit(page) {
  const violations = await page.evaluate(async () => {
    const results = await axe.run(document, {
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"] },
    });
    return results.violations.map(({ id, nodes }) => [id, nodes.map((node) => node.target)]);
  });
  assert.deepEqual(violations, []);
  await checkWidth(page);
}

async function checkWidth(page) {
  const overflow = await page.evaluate(() =>
    // The timeline draws a connector across adjacent buttons. Check the
    // enclosing figure and timeline, including their labels, as a unit.
    Array.from(document.querySelectorAll("html,main,header,figure,#steps,button:not(#steps button),footer,nav"))
      .filter((el) => el.scrollWidth > el.clientWidth + 1)
      .map((el) => el.id || el.className || el.tagName),
  );
  assert.deepEqual(overflow, []);
}

for (const [lang, width] of layouts) {
  test("manual recovery, " + lang, async (t) => {
    const page = await open(t, "manual.html", lang, width);
    const next = page.locator("#next");
    assert.equal(await page.locator("#engines button").count(), engines.length);
    for (const engine of engines) {
      await page.locator('[data-engine="' + engine + '"]').click();
      const promotion = ["valkey", "etcd", "clickhouse"].includes(engine);
      const correct = promotion ? [1, 0, 2, 1] : [2, 1, 0, 2];
      assert.equal(await page.getAttribute("#monitor", "data-mode"), "down");
      for (const [step, answer] of correct.entries()) {
        const choices = page.locator(".decision");
        assert.equal(await choices.count(), 3);
        for (const i of [0, 1, 2].filter((index) => index !== answer)) {
          await choices.nth(i).press("Enter");
          assert.equal(await next.isVisible(), false);
          assert.equal(await page.isVisible("#feedback b"), true);
          assert.equal(await page.isVisible(".decision.selected"), true);
          assert.equal(await page.locator(".filled").count(), step + 1);
        }
        await checkWidth(page);
        await choices.nth(answer).press("Space");
        assert.equal(await page.isVisible("#feedback.good"), true);
        assert.equal(await page.isVisible("#actions"), false);
        assert.equal(await page.evaluate(() => document.activeElement.id), "next");
        await page.keyboard.press("Enter");
        assert.equal(await page.evaluate(() => document.activeElement.id), "prompt");
      }
      assert.equal(await page.isVisible("#outcome"), true);
      assert.equal(await page.getAttribute("#monitor", "data-mode"), "ok");
      assert.ok((await page.getAttribute("#restore", "href")).includes("engine=" + engine + "&lang=" + lang));
      await page.click("#language");
      assert.equal(await page.isVisible("#outcome"), true);
      await page.click("#language");
      await checkWidth(page);
      await page.click("#start");
      assert.equal(await page.isVisible("#actions"), true);
      assert.equal(await page.locator(".filled").count(), 1);
    }
    await audit(page);
  });

  test("partition and restore, " + lang, async (t) => {
    const replay = await open(t, "index.html", lang, width);
    const restore = await open(t, "recovery.html", lang, width);
    const reports = example("restores.json").drills;
    for (const [i, engine] of engines.entries()) {
      await replay.locator("#engines button").nth(i).click();
      await restore.locator("#engines button").nth(i).click();
      for (const page of [replay, restore]) {
        const link = new URL(await page.getAttribute("#manual", "href"));
        assert.ok(link.pathname.endsWith("/manual.html"));
        assert.equal(link.searchParams.get("engine"), engine);
        assert.equal(link.searchParams.get("lang"), lang);
      }
      const report = reports.find((entry) => entry.engine === engine);
      for (const [step, sample] of report.restores.entries()) {
        await restore.click(step === 0 ? "#old" : "#fresh");
        assert.equal(await restore.textContent("#found"), String(sample.records));
        assert.equal(await restore.locator("[data-state=missing]").count(), sample.missing);
      }
      for (const [step, pair] of [["v1", "v1"], ["v2", "v1"], ["v2", "v2"]].entries()) {
        await replay.locator("#steps button").nth(step).click();
        assert.deepEqual(await replay.locator(".node text").allTextContents(), pair);
      }
      await checkWidth(replay);
      await checkWidth(restore);
    }
  });

  test("field guide, " + lang, async (t) => {
    const page = await open(t, "tools.html", lang, width);
    const records = example("fieldwork.json");
    assert.equal(await page.locator("#picker button").count(), 12);
    for (const [tool, record] of Object.entries(records)) {
      if (width <= 800) await page.selectOption("#select", tool);
      else await page.locator('button[data-tool="' + tool + '"]').press("Enter");
      assert.ok((await page.textContent("#digest")).includes(record.source_sha256));
      await page.click("#risk");
      const risk = await page.textContent("#lesson");
      await page.click("#checked");
      const verified = await page.textContent("#lesson");
      const hasStandby = Object.hasOwn(record.facts, "reboots") === false;
      assert.equal(await page.locator("#alone").isVisible(), hasStandby);
      if (hasStandby) {
        await page.locator("#alone").press("Enter");
        assert.equal(await page.getAttribute("#alone", "aria-pressed"), "true");
        assert.equal(await page.getAttribute("#risk", "aria-pressed"), "false");
        assert.equal(await page.getAttribute("#checked", "aria-pressed"), "false");
        const lesson = await page.textContent("#lesson");
        assert.notEqual(lesson, verified);
        assert.ok(!lesson.includes("{") && !lesson.includes("NaN"));
        assert.ok((await page.getAttribute("#primary", "href")).endsWith(
          (lang === "ko" ? "/standby.ko.md#" : "/standby.md#") + tool,
        ));
        await audit(page);
      }
      assert.notEqual(await page.textContent("#lesson"), risk);
      await checkWidth(page);
    }
  });
}
