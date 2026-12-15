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

const pairs = Object.fromEntries(example("results.json").runs.map((run) => [run.steps[0].check.tool, run.engine]));

async function checkComparisonLink(page, engine, lang) {
  const locator = page.locator("#compare");
  assert.equal(await locator.count(), 1);
  const link = new URL(await locator.getAttribute("href"), page.url());
  assert.ok(link.pathname.endsWith("/compare.html"));
  assert.equal(pairs[link.searchParams.get("tool")], engine);
  assert.equal(link.searchParams.get("lang"), lang);
}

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
      await checkComparisonLink(page, engine, lang);
      const promotion = ["valkey", "etcd", "clickhouse"].includes(engine);
      const incident = page.locator("#incident");
      assert.equal(await incident.isVisible(), !promotion);
      if (!promotion) {
        assert.deepEqual(await incident.locator("strong").allTextContents(), ["12", "2", "12 + 12", "13 + 13"]);
        const href = "https://github.com/fjvbn2003/duet-lab/blob/main/docs/isolated-writer";
        assert.equal(await page.getAttribute("#incidentGuide", "href"), href + (lang === "ko" ? ".ko.md" : ".md"));
        assert.match(await incident.innerText(), /10/);
        assert.match(await incident.innerText(), {postgres: /INSERT/, mariadb: /read_only/, seaweedfs: /23/}[engine]);
      }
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
        await checkComparisonLink(page, engine, lang);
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
      assert.equal(await page.getAttribute("#compare", "href"), "compare.html?tool=" + tool + "&lang=" + lang);
      await page.click("#risk");
      const risk = await page.textContent("#lesson");
      await page.click("#checked");
      const verified = await page.textContent("#lesson");
      const hasStandby = Object.hasOwn(record.facts, "reboots") === false;
      assert.equal(await page.locator("#alone").isVisible(), hasStandby);
      const manual = await page.getAttribute("#manual", "href");
      assert.equal(await page.locator("#copies").isVisible(), false);
      if (hasStandby) {
        assert.ok(manual.endsWith((lang === "ko" ? "/standby.ko.md#" : "/standby.md#") + tool));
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
        assert.equal(await page.locator("#copies").isVisible(), true);
        const fixture = example("approved-copies.json");
        assert.equal(await page.locator("#applications tr").count(), 6);
        for (const key of ["b_alone", "before", "after", "after_b_restart"]) {
          const step = page.locator("#phase-" + key);
          await step.press("Enter");
          const counts = fixture.receipts[key];
          assert.equal(await step.getAttribute("aria-pressed"), "true");
          assert.equal(await page.textContent("#seen-a"), String(counts.a?.records ?? "—"));
          assert.equal(await page.textContent("#seen-b"), String(counts.b.records));
          assert.equal(await page.locator("#applications .missing").count(), counts.exceptions);
          assert.equal(await page.locator("#applications .present").count(), counts.b.records);
          assert.ok((await page.textContent("#verdict")).length > 0);
          await checkWidth(page);
        }
        await audit(page);
      }
      if (!hasStandby) assert.equal(manual, "manual.html?engine=" + pairs[tool] + "&lang=" + lang);
      assert.notEqual(await page.textContent("#lesson"), risk);
      await checkWidth(page);
    }
  });
}

for (const [lang, width] of layouts) {
  test("comparison and priorities, " + lang, async (t) => {
    const page = await open(t, "compare.html", lang, width);
    const entries = JSON.parse(readFileSync(resolve(root, "duet_lab/alternatives.json"), "utf8"));
    const trials = example("fieldwork.json");
    for (const [tool, entry] of Object.entries(entries)) {
      if (width <= 800) await page.selectOption("#select", tool);
      else await page.locator('[data-tool="' + tool + '"]').press("Enter");
      assert.equal(await page.textContent("#question"), entry[lang].question);
      assert.equal(await page.textContent("#outcome"), entry[lang].outcome);
      assert.equal(await page.getAttribute("#manual", "href"), pairs[tool]
        ? "manual.html?engine=" + pairs[tool] + "&lang=" + lang
        : "tools.html?tool=" + tool + "&view=standby&lang=" + lang);

      const scope = page.locator("#commit-control");
      assert.equal(await scope.isVisible(), ["pgduet", "sqliteduet", "weedduet", "valkeyduet", "clickduet", "natsduet"].includes(tool));
      assert.equal(await page.locator("#order-link").isVisible(), tool === "pgduet");
      if (tool === "pgduet") {
        assert.equal(await page.getAttribute("#order-link", "href"), "orders.html?lang=" + lang);
        assert.deepEqual(
          await scope.locator("tbody tr td:last-child").allTextContents(),
          example("postgres.json").policies.map((row) => row.first_read_b),
        );
        assert.match(await page.getAttribute("#commit-source", "href"),
          lang === "ko" ? /postgres\.ko\.md$/ : /postgres\.md$/);
        const warning = await scope.locator("tbody tr:nth-last-child(2)").innerText();
        assert.match(warning, lang === "ko" ? /경고/ : /warning/i);
        assert.match(warning, /0/);
        const deadline = await scope.locator("tbody tr:last-child").innerText();
        assert.match(deadline, /5/);
        assert.match(deadline, lang === "ko" ? /재연결 후/ : /After reconnect/);
        assert.match(await scope.locator("#commit-description").innerText(), /INSERT 0 1/);
      }
      if (tool === "natsduet") {
        const record = example("mirrors.guests.json");
        assert.deepEqual(
          await scope.locator("tbody tr td:last-child").allTextContents(),
          ["source", "existing", "new", "reviewed"].map((k) => record[k].join(", ")),
        );
        assert.match(await page.getAttribute("#commit-source", "href"),
          lang === "ko" ? /mirrors\.ko\.md$/ : /mirrors\.md$/);
        assert.deepEqual(
          await scope.locator("tbody tr td:first-of-type").allTextContents(),
          ["—", "0", "0", "—"],
        );
      }
      if (tool === "sqliteduet") {
        const record = example("sqlite.json");
        assert.deepEqual(
          await scope.locator("tbody tr td:last-child").allTextContents(),
          ["first_snapshot", "second_snapshot", "intermediate", "latest"].map((k) => record[k].join(", ")),
        );
        assert.match(await page.getAttribute("#commit-source", "href"),
          lang === "ko" ? /sqlite\.ko\.md$/ : /sqlite\.md$/);
      }
      if (tool === "weedduet") {
        assert.deepEqual(
          await scope.locator("tbody tr td:last-child").allTextContents(),
          example("seaweed.json").runs.map(row => String(row.samples[1].only_a)),
        );
        assert.match(await page.getAttribute("#commit-source", "href"),
          lang === "ko" ? /seaweed\.ko\.md$/ : /seaweed\.md$/);
      }
      if (["valkeyduet","clickduet"].includes(tool)) {
        const receipts = ["attempts.json", "attempts.linux.json"].flatMap((name) => {
          const pair = example(name).pairs[tool === "valkeyduet" ? 0 : 1];
          return [pair.samples[1], pair.samples[3]].map((s) => s.b.map((v)=>v.slice(1)).join(", "));
        });
        assert.deepEqual(await scope.locator("tbody tr td:last-child").allTextContents(),receipts);
        assert.match(await page.getAttribute("#commit-source", "href"),
          lang === "ko" ? /attempts\.ko\.md$/ : /attempts\.md$/);
      }
      const confirmation = page.locator("#confirmation");
      const hasWait = ["mariaduet", "valkeyduet"].includes(tool);
      assert.equal(await confirmation.isVisible(), hasWait);
      if (hasWait) {
        assert.match(await page.getAttribute("#confirmation-source", "href"),
          lang === "ko" ? /confirmations\.ko\.md$/ : /confirmations\.md$/);
        const record = example("confirmations.guests.json");
        const cells = await confirmation.locator("tbody tr").evaluateAll((rows) =>
          rows.map((r) => Array.from(r.querySelectorAll("td"), (c) => c.textContent)));
        if (tool === "mariaduet") {
          const steps = record.mariadb.steps;
          assert.deepEqual(cells, [0, 1, 3, 4, 5].map((i) => [
            steps[i].status, String(steps[i].wait), steps[i].b.at(-1),
          ]));
        } else {
          const pair = record.valkey;
          assert.deepEqual(cells, [...pair.aof, pair.rdb].map((r) => [
            String(r.wait), r.fsync.join(" / "), r.b || (lang === "ko" ? "없음" : "Absent"),
          ]));
        }
      }
      const table = page.locator("#results");
      assert.deepEqual(await table.locator("tr").evaluateAll((rows) =>
        rows.map((r) => Array.from(r.cells, (c) => c.textContent))), entry[lang].results);
      assert.equal(await table.locator('th[scope="col"]').count(), entry[lang].results[0].length);
      assert.equal(await table.locator('th[scope="row"]').count(), entry[lang].results.length - 1);
      assert.equal(await page.getAttribute("#evidence", "data-kind"), entry.kind);
      assert.ok((await page.getAttribute("#trial", "href")).includes(trials[tool].commit));
      const records = Object.keys(entry.records);
      assert.equal(await page.locator("#raw").isVisible(), records.length > 0);
      if (records.length) {
        await page.locator("#raw summary").press("Enter");
        const links = page.locator("#raw a");
        assert.equal(await links.count(), records.length);
        for (const [i, key] of records.entries()) {
          assert.equal(await links.nth(i).getAttribute("href"),
            "https://github.com/fjvbn2003/" + tool + "/blob/" + trials[tool].commit + "/test/results/" + key);
          assert.ok(await links.nth(i).isVisible());
        }
        await checkWidth(page);
        await page.locator("#raw summary").press("Enter");
      }
      assert.deepEqual(await page.locator("#sources a").evaluateAll((links) =>
        links.map((l) => l.getAttribute("href"))), entry.sources.map((s) => s[1]));
      assert.equal(await page.getAttribute("#field", "href"), "tools.html?tool=" + tool + "&lang=" + lang);
      await page.locator("#need").press("Enter");
      assert.equal(await page.getAttribute("#need", "aria-pressed"), "true");
      assert.equal(await page.getAttribute("#prefer", "aria-pressed"), "false");
      assert.equal(await page.textContent("#advice"), entry[lang].existing_step);
      await page.locator("#prefer").press("Space");
      assert.equal(await page.textContent("#advice"), entry[lang].duet_step);
      assert.equal(await page.getAttribute("#prefer", "aria-pressed"), "true");
      await checkWidth(page);
    }
    await page.locator("#language").press("Enter");
    const dest = lang === "en" ? "ko" : "en";
    assert.equal(await page.getAttribute("html", "lang"), dest);
    assert.equal(await page.textContent("#question"), entries.gitduet[dest].question);
    assert.equal(await page.getAttribute("#prefer", "aria-pressed"), "true");
    await audit(page);
    await page.reload();
    assert.equal(await page.textContent("#question"), entries.gitduet[dest].question);
    assert.equal(await page.getAttribute("#prefer", "aria-pressed"), "true");
    const bad = new URL(page.url());
    bad.hash = "";
    bad.searchParams.set("lang", "x");
    bad.searchParams.set("tool", "__proto__");
    bad.searchParams.set("priority", "nonexistent");
    await page.goto(bad.href);
    assert.equal(await page.textContent("#question"), entries.pgduet.en.question);
    assert.equal(await page.getAttribute("#need", "aria-pressed"), "false");
    assert.equal(await page.getAttribute("#prefer", "aria-pressed"), "false");
  });
}

for (const [lang, width] of layouts) {
  test("reservation outcomes, " + lang, async t => {
    const page = await open(t, "orders.html", lang, width);
    const report = example("reservations.json");
    const selection = () => new URLSearchParams(new URL(page.url()).hash.slice(1));
    const cases = Object.keys(report.transactions);
    assert.equal(await page.locator('input[name="case"]').count(), cases.length);
    const other = lang === "en" ? "ko" : "en";
    for (const key of cases) {
      await page.locator('label[for="case-' + key + '"]').click();
      assert.equal(await page.getAttribute("#stage", "data-outcome"), report.requests[key]);
      assert.equal(await page.textContent("#available"), String(report.transactions[key].remaining));
      assert.equal(await page.locator("#shelf .available").count(), report.transactions[key].remaining);
      assert.equal(await page.locator("#shelf .extra").count(), key === "new_id_new_order" ? 3 : 0);
      assert.equal(await page.textContent("#end-stock"), "4");
      assert.equal(await page.textContent("#queued"), String(report.transactions[key].pending));
      assert.equal(selection().get("case"), key);
      assert.ok(await page.locator("#case-" + key).isChecked());
      await checkWidth(page);
    }
    await page.reload();
    await page.evaluate(axeScript);
    assert.ok(await page.locator("#case-new_id_new_order").isChecked());
    await page.locator("#language").click();
    assert.equal(await page.getAttribute("html", "lang"), other);
    assert.equal(await page.textContent("#available"), "1");
    assert.equal(selection().get("lang"), other);
    await page.locator("#case-new_id_new_order").press("ArrowUp");
    assert.ok(await page.locator("#case-changed_id").isChecked());
    assert.equal(await page.textContent("#available"), "4");
    await page.locator("#evidence summary").click();
    await audit(page);
    const malformed = new URL(page.url());
    malformed.hash = "case=__proto__&lang=" + lang;
    await page.goto(malformed.href);
    await page.waitForFunction(() => document.querySelector("#case-same_id")?.checked);
    await page.evaluate(axeScript);
    assert.ok(await page.locator("#case-same_id").isChecked());
    assert.equal(await page.textContent("#available"), "4");
    await audit(page);
  });
}
