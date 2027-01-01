// Exercise the generated files exactly as a reader would open them offline.
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { createHash } = require("node:crypto");
const { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { createServer } = require("node:http");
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
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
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

test("the longest supported timeline fits on a narrow screen", async (t) => {
  const directory = mkdtempSync(resolve(tmpdir(), "duet-timeline-"));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const file = resolve(directory, "timeline.html");
  const render = `
from duet_lab.report import ROOT, read_recording, render
data = read_recording(ROOT / "examples/results.json")
for run in data["runs"]:
    run["duration_ms"] = 2**53 - 1
    for i, step in enumerate(run["steps"]):
        step["elapsed_ms"] = run["duration_ms"] - 3 + i
print(render(data))
`;
  writeFileSync(file, execFileSync("python3", ["-B", "-c", render], { cwd: root }));
  const page = await open(t, file, "ko", 320);
  await page.locator("#steps button").last().click();
  for (const lang of ["ko", "en"]) {
    assert.equal(await page.getAttribute("html", "lang"), lang);
    assert.deepEqual((await page.locator("#metrics dd").allTextContents()).slice(-2),
      ["9,007,199,254,740,990 ms", "9,007,199,254,740,991 ms"]);
    await checkWidth(page);
    await page.locator("#language").click();
  }
});

test("a printed kit index includes the filenames without the private extraction path", async (t) => {
  const directory = mkdtempSync(resolve(tmpdir(), "Duet local kit "));
  t.after(() => rmSync(directory, { recursive: true, force: true }));
  const page = await browser.newPage({ javaScriptEnabled: false, offline: true });
  t.after(() => page.close());
  const render = `
import sys
from duet_lab.kit import render, ROOT
files = ("duet_lab/kit.html", "duet_lab/kit.json", "duet_lab/comparison.html",
         "duet_lab/alternatives.json", "examples/approved-copies.json")
payload = {"duet-lab/" + f: (0o644, (ROOT / f).read_bytes()) for f in files}
sys.stdout.buffer.write(render(payload, sys.argv[1], "a" * 40).encode("utf-8"))
`;
  for (const lang of ["ko", "en"]) {
    const path = resolve(directory, lang === "ko" ? "START.html" : "START.en.html");
    writeFileSync(path, execFileSync("python3", ["-B", "-c", render, lang], { cwd: root }));
    await page.goto(pathToFileURL(path).href);
    const links = page.locator("a[href]:visible");
    const original = await links.evaluateAll((list) => list.map((a) => a.href));
    const cases = "duet-lab/docs/cases/" + (lang === "ko" ? "ko/" : "");
    const paths = [
      "index.html", "etcdduet.html#etcd-space", "valkeyduet.html#replica-window", "gitduet.html#saved-refs",
      "s3duet.html#saved-invoice",
    ].map((file) => cases + file);
    assert.equal(original.length, 40);
    for (const file of paths) {
      assert.ok(original.includes(new URL(file, page.url()).href), file);
    }
    assert.ok(original.every((url) => url.startsWith("file:")));
    const pdf = await page.pdf({ format: "A4", printBackground: true, displayHeaderFooter: false });
    assert.equal(pdf.includes(Buffer.from("/URI (file:")), false);
    await page.emulateMedia({ media: "print" });
    assert.equal(await links.count(), 0);
    assert.equal(await page.locator("tbody tr:visible").count(), 12);
    const sheet = await page.locator("main").innerText();
    for (const file of ["guide.html", "SHA256SUMS", "SOURCES.txt", "backup.html", ...paths]) {
      assert.ok(sheet.includes(file), file);
    }
    // The quick start, file index and footer share one Letter page with 12 mm margins.
    // Measure the print layout at 96 CSS pixels per inch, independent of PDF encoding.
    await page.setViewportSize({ width: 725, height: 965 });
    const indexHeight = await page.evaluate(() => {
      const top = document.querySelector(".quick").getBoundingClientRect().top;
      const bottom = document.querySelector("footer").getBoundingClientRect().bottom;
      return Math.ceil(bottom - top);
    });
    assert.ok(indexHeight <= 965, lang + " printed file index needs " + indexHeight + " px");
    // Release print emulation so the next PDF can switch to its own print media.
    await page.emulateMedia({ media: null });
    assert.deepEqual(await links.evaluateAll((list) => list.map((a) => a.href)), original);
  }
});

for (const [lang, width] of layouts) {
  test("order 43 depends on which B the comparison read in " + lang, async (t) => {
    const page = await open(t, "order-43.html", lang, width);
    const article = page.locator("article:visible");
    const exit = () => article.locator(".reading").getAttribute("data-exit");
    const read = () => article.locator('.slip[data-read="true"]').evaluateAll(
      slips => slips.map(s => s.dataset.file)
    );
    const runs = example("order-43.json").runs;
    assert.deepEqual(await read(), ["b.at-close"]);
    assert.equal(await exit(), String(runs.earlier[2].code));
    await article.locator("[data-act=swap]").press("Enter");
    assert.deepEqual(await read(), ["b.after"]);
    assert.equal(await exit(), String(runs.earlier[3].code));
    await article.locator("input:checked").press("ArrowRight");
    assert.deepEqual(await read(), []);
    assert.equal(await exit(), String(runs.checked[3].code));
    await article.locator(".language").press("Enter");
    assert.equal(await article.getAttribute("lang"), lang === "ko" ? "en" : "ko");
    assert.equal(await article.getAttribute("data-order"), "restore");
    assert.deepEqual(await read(), []);
    await article.locator("[data-act=split]").press("Space");
    assert.equal(await exit(), "split");
    assert.deepEqual(await read(), ["b.after", "b.at-close"]);
    assert.deepEqual(await article.locator(".reading .one b").evaluateAll(
      entries => entries.map(node => node.textContent.slice(-1))
    ), ["0", "1"]);
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await page.locator(".log tbody tr:visible").count(), 4);
    assert.equal(await page.locator(".paper-record tbody tr:visible").count(), 2);
  });
}

test("printed demos keep their links portable when opened from disk", async (t) => {
  const site = "https://fjvbn2003.github.io/duet-lab/";
  const files = ["index", "tools", "manual", "compare", "orders", "pilot", "download", "identify", "order-43", "xa"];
  const leaks = [];
  for (const javaScriptEnabled of [true, false]) {
    const page = await browser.newPage({ offline: true, serviceWorkers: "block", javaScriptEnabled });
    t.after(() => page.close());
    const targets = files.map((file) => file + ".html");
    if (!javaScriptEnabled) targets.push("cases/index.html", "cases/ko/mariaduet.html");
    for (const name of targets) {
      await page.goto(pathToFileURL(resolve(root, "docs", name)).href);
      const links = () => page.locator("a[href]").evaluateAll((items) => items.map((a) => a.getAttribute("href")));
      const original = await links();
      assert.equal(await page.locator("a[data-paper]:visible").count(), 0, name);
      if (javaScriptEnabled) {
        await page.evaluate(() => {
          dispatchEvent(new Event("beforeprint"));
          dispatchEvent(new Event("beforeprint"));
          dispatchEvent(new Event("afterprint"));
          dispatchEvent(new Event("afterprint"));
        });
        assert.deepEqual(await links(), original);
      }
      const pdf = await page.pdf({ format: "A4", printBackground: true, displayHeaderFooter: false });
      if (pdf.includes(Buffer.from("/URI (file:"))) leaks.push({ name, javaScriptEnabled });
      assert.deepEqual(await links(), original);
      const carries = (path) => assert.ok(pdf.includes(Buffer.from("/URI (" + site + path)), name + " to " + path);
      if (javaScriptEnabled && ["index.html", "tools.html"].includes(name)) {
        carries("cases/");
        carries("guide.html?lang=");
      }
      if (!javaScriptEnabled) {
        const required = {
          "compare.html": ["index.html"],
          "download.html": ["index.html", "guide.html", "guide.html#First-restore", "route.html", "recovery.html"],
          "identify.html": ["download.html"],
          "manual.html": ["index.html", "recovery.html", "manual.md", "manual.ko.md"],
          "orders.html": ["index.html", "compare.html?tool=pgduet"],
          "pilot.html": ["guide.html?lang=en#Pilot", "guide.html?lang=ko#Pilot-KO"],
          "tools.html": ["index.html", "flow.html"],
          "xa.html": ["index.html?lang=en", "index.html?lang=ko"],
        };
        for (const path of required[name] || []) carries(path + ")");
      }
      if (name.startsWith("cases/")) {
        carries(name.replace(/index\.html$/, "") + ")");
        if (name === "cases/index.html") {
          for (const tool of Object.keys(example("fieldwork.json"))) carries("cases/" + tool + ".html)");
        } else {
          carries("compare.html?tool=mariaduet&lang=ko)");
          carries("guide.html?lang=ko#mariaduet-KO)");
        }
      }
    }
  }
  assert.deepEqual(leaks, []);
});

test("read the three SQLite copies without scripts or a connection", async (t) => {
  const page = await browser.newPage({
    viewport: { width: 320, height: 800 }, javaScriptEnabled: false, offline: true,
  });
  t.after(() => page.close());
  await page.goto(pathToFileURL(resolve(root, "docs/backup.html")).href);
  assert.equal(await page.locator(".trial:visible").count(), 6);
  assert.equal(await page.locator("button:visible").count(), 0);
  for (const details of await page.locator(".finding, .script").all()) {
    await details.locator("summary").click();
    assert.ok(await details.evaluate(node => node.open));
  }
  assert.equal(await page.locator(".outcome:visible").count(), 6);
  assert.equal(await page.locator(".script li:visible").count(), 10);
  await checkWidth(page);
});

test("read all Wiki pages and commands when scripts are disabled", async (t) => {
  const page = await browser.newPage({
    viewport: { width: 320, height: 800 },
    javaScriptEnabled: false,
    offline: true,
    serviceWorkers: "block",
  });
  t.after(() => page.close());
  const url = pathToFileURL(resolve(root, "docs/guide.html"));
  url.hash = "First-restore";
  await page.goto(url.href);
  const chapters = await page.locator("#contents .chapters a").count();
  assert.equal(await page.locator("article:visible").count(), chapters);
  assert.equal(
    await page.locator("article[data-source]:visible").count(),
    2 * Object.keys(example("fieldwork.json")).length,
  );
  // The only controls without JavaScript are the native, CSS-operated radios.
  const controls = page.locator("button:visible, input:visible");
  assert.equal(await controls.count(), 2 * (3 + 3 + 4 + 3 + 6 + 4));
  for (const suffix of ["", "-KO"]) {
    const copies = page.locator("#First-restore" + suffix + " .request-drill");
    assert.equal(await copies.getByRole("radio").count(), 3);
    for (const [i, stage] of ["stale", "held", "restored"].entries()) {
      await copies.locator("label").nth(i).click();
      const result = copies.locator("[data-request]:visible");
      const control = copies.getByRole("radio").nth(i);
      assert.ok(await control.isChecked());
      assert.equal(await result.getAttribute("data-request"), stage);
      assert.equal(await result.getAttribute("id"), await control.getAttribute("aria-describedby"));
    }
    const stop = page.locator("#SQLite-transfer" + suffix + " .interruption");
    const radios = stop.getByRole("radio");
    const active = stop.locator("[data-stop]:visible");
    assert.equal(await stop.locator('input[type="radio"]:visible').count(), 3);
    assert.equal(await active.getAttribute("data-stop"), "2");
    for (const choice of [3, 1, 2]) {
      await stop.locator("label").nth(choice - 1).click();
      assert.equal(await radios.nth(choice - 1).isChecked(), true);
      assert.equal(await active.getAttribute("id"), await radios.nth(choice - 1).getAttribute("aria-describedby"));
    }
    const drill = page.locator("#Client-rollout" + suffix + " .signed-drill");
    const signed = drill.getByRole("radio");
    assert.equal(await signed.count(), 4);
    for (const [i, code] of ["1", "0", "2", "2"].entries()) {
      await drill.locator("label").nth(i).click();
      const visible = drill.locator("[data-scene]:visible");
      assert.equal(await signed.nth(i).isChecked(), true);
      assert.equal(await visible.getAttribute("id"), await signed.nth(i).getAttribute("aria-describedby"));
      assert.equal(await visible.getAttribute("data-verdict"), code);
    }
    const output = page.locator("#Client-rollout" + suffix + " .switch-drill");
    for (const [i, stage] of ["switch", "status", "path"].entries()) {
      await output.locator("label").nth(i).click();
      const shown = output.locator("[data-step]:visible");
      assert.equal(await shown.getAttribute("data-step"), stage);
      assert.equal(await shown.getAttribute("id"), await output.locator("input:checked").getAttribute("aria-describedby"));
    }
    const roles = page.locator("#Operations" + suffix + " .role-drill");
    assert.equal(await roles.getByRole("radio").count(), 6);
    assert.equal(await roles.locator("[data-pair]:visible").getAttribute("data-pair"), "a_twice");
    for (const i of [0, 1, 2, 3, 4, 5]) {
      await roles.locator("label").nth(i).click();
      const selected = roles.locator("input:checked");
      const answer = roles.locator("[data-pair]:visible");
      assert.equal(await answer.getAttribute("id"), await selected.getAttribute("aria-describedby"));
      assert.equal(await answer.getAttribute("data-pair"), await selected.inputValue());
    }
    const notices = page.locator("#Operations" + suffix + " .notice-drill");
    assert.equal(await notices.getByRole("radio").count(), 4);
    for (const [i, event] of ["gap", "unknown", "reversed", "aligned"].entries()) {
      await notices.locator("label").nth(i).click();
      const selected = notices.locator("input:checked");
      const answer = notices.locator("[data-receipt]:visible");
      assert.equal(await answer.getAttribute("id"), await selected.getAttribute("aria-describedby"));
      assert.equal(await answer.getAttribute("data-receipt"), event);
      assert.equal(await notices.locator("[data-at]:visible").getAttribute("data-at"), event);
    }
    const chart = page.locator("#Client-rollout" + suffix + " .rollout");
    assert.equal(await chart.locator("[data-note]:visible").count(), 5);
    assert.equal(await chart.locator("[data-approved]:visible").count(), 10);
    assert.equal(await chart.locator("[data-build]:visible").count(), 10);
    const first = page.locator("#First-restore" + suffix);
    assert.equal(await first.isVisible(), true);
    assert.match(await first.textContent(), /python3 -B duet-lab\/duet-lab demo/);
    assert.equal(await page.locator('#contents a[href="#Pilot' + suffix + '"]').isVisible(), true);
  }
  assert.equal(await page.locator("html").evaluate((el) => el.scrollWidth), 320);
});

test("save the exact guide for later use", async (t) => {
  // Downloads can bypass Playwright interception. Serve only this file over loopback.
  const html = readFileSync(resolve(root, "docs/guide.html"));
  const guide = "/duet-lab/guide.html";
  const server = createServer((request, response) => {
    if (request.method !== "GET" || request.url.split("?")[0] !== guide) {
      response.writeHead(404).end();
      return;
    }
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(html);
  });
  t.after(() => server.close());
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const origin = "http://127.0.0.1:" + server.address().port + guide;
  const page = await browser.newPage({
    locale: "en-US",
    viewport: { width: 320, height: 700 },
    serviceWorkers: "block",
  });
  const issues = [];
  page.setDefaultTimeout(5000);
  page.on("pageerror", (error) => issues.push(error.message));
  t.after(async () => {
    await page.close();
    assert.deepEqual(issues, []);
  });
  await page.context().route("**/*", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.origin + url.pathname !== origin || request.method() !== "GET") {
      issues.push(request.url());
      return route.abort();
    }
    return route.continue();
  });
  await page.goto(origin);
  assert.equal(await page.getAttribute("html", "lang"), "en");
  await page.goto(origin + "?lang=en#Pilot-KO");
  assert.equal(await page.getAttribute("html", "lang"), "ko");
  await page.locator("#language").press("Enter");
  await page.waitForURL("**#Pilot");
  await page.locator("#Pilot").waitFor();
  const save = page.locator("#save");
  assert.equal(await save.isVisible(), true);
  assert.ok((await save.boundingBox()).y < 250);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 320);
  const [file] = await Promise.all([page.waitForEvent("download"), save.press("Enter")]);
  assert.equal(file.suggestedFilename(), "Duet-Wiki.html");
  assert.deepEqual(readFileSync(await file.path()), html);
});

test("Moving the complete docs folder keeps links offline. A standalone copy points back to the site", async (t) => {
  const site = mkdtempSync(resolve(tmpdir(), "Orders 주문 "));
  t.after(() => rmSync(site, { recursive: true, force: true }));
  const guide = "https://fjvbn2003.github.io/duet-lab/";
  for (const [dir, local] of [["Duet/docs", true], ["작업 폴더/docs", true], ["Duet", false]]) {
    const folder = resolve(site, dir);
    mkdirSync(folder, { recursive: true });
    for (const name of ["index", "recovery", "guide", "route"]) {
      const file = resolve(folder, name + ".html");
      copyFileSync(resolve(root, "docs", name + ".html"), file);
      const page = await open(t, file, "en", 980);
      const want = local ? pathToFileURL(file).href : guide;
      if (name === "guide") {
        const links = await page.locator('#Operations a[href*="route.html?"]').evaluateAll(
          anchors => anchors.map(a => a.href),
        );
        assert.deepEqual(links, ["route.html?lang=en&step=4", "route.html?lang=en#drain-en", "route.html?lang=en#prepared-en"]
          .map(path => new URL(path, want).href));
      } else if (name === "recovery") {
        const kit = await page.locator("#kit").getAttribute("href");
        const path = local ? "guide.html?lang=en#First-restore" : "download.html?lang=en";
        assert.equal(new URL(kit, page.url()).href, new URL(path, want).href);
      } else {
        const link = await page.locator(name === "route" ? "article:visible .guide" : "#handbook").getAttribute("href");
        assert.equal(new URL(link, page.url()).href, new URL("guide.html?lang=en", want).href);
      }
    }
  }
});

test("offline kit connects the demos and preserves standalone report links", async (t) => {
  const site = mkdtempSync(resolve(tmpdir(), "Duet 검토 "));
  t.after(() => rmSync(site, { recursive: true, force: true }));
  const folder = resolve(site, "Duet", "duet-lab", "docs");
  mkdirSync(folder, { recursive: true });
  for (const file of ["index", "recovery", "manual", "orders", "compare", "tools", "guide", "flow", "pilot", "route"]) {
    copyFileSync(resolve(root, "docs", file + ".html"), resolve(folder, file + ".html"));
  }
  mkdirSync(resolve(folder, "cases/ko"), { recursive: true });
  for (const route of ["cases/ko/valkeyduet.html", "cases/valkeyduet.html"]) {
    copyFileSync(resolve(root, "docs", route), resolve(folder, route));
  }
  const standalone = resolve(site, "report.html");
  copyFileSync(resolve(folder, "index.html"), standalone);
  const page = await open(t, standalone, "ko", 390);
  assert.equal(
    await page.getAttribute("#handbook", "href"),
    "https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko",
  );
  assert.equal(await page.getAttribute("#kit", "href"), "https://fjvbn2003.github.io/duet-lab/download.html?lang=ko");
  const saved = resolve(site, "Duet-Wiki.html");
  copyFileSync(resolve(folder, "guide.html"), saved);
  await page.goto(pathToFileURL(saved).href + "#valkeyduet-KO");
  await page.locator("#valkeyduet-KO").waitFor();
  assert.equal(
    await page.getAttribute("#valkeyduet-KO .online a", "href"),
    "https://fjvbn2003.github.io/duet-lab/cases/ko/valkeyduet.html",
  );
  const handoff = page.locator('#Operations-KO a[href$="route.html?lang=ko&step=4"]');
  const afterRevoke = page.locator('#Operations-KO a[href$="route.html?lang=ko#drain-ko"]');
  const prepared = page.locator('#Operations-KO a[href$="route.html?lang=ko#prepared-ko"]');
  assert.equal(await prepared.getAttribute("href"),
    "https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#prepared-ko");
  assert.equal(await afterRevoke.getAttribute("href"),
    "https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#drain-ko");
  assert.equal(await handoff.getAttribute("href"),
    "https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=4");
  await page.goto(pathToFileURL(resolve(folder, "guide.html")).href + "#Operations-KO");
  await page.locator("#Operations-KO").waitFor();
  assert.equal(await afterRevoke.getAttribute("href"), "route.html?lang=ko#drain-ko");
  assert.equal(await afterRevoke.getAttribute("target"), null);
  await afterRevoke.press("Enter");
  await page.waitForURL("**/route.html?*#drain-ko");
  await page.locator("#drain-ko summary").press("Enter");
  assert.equal(await page.locator("#drain-ko tbody tr").count(), 5);
  assert.equal(await page.locator("#drain-ko tbody").isVisible(), true);
  await page.goBack();
  await page.locator("#Operations-KO").waitFor();
  assert.equal(await prepared.getAttribute("href"), "route.html?lang=ko#prepared-ko");
  assert.equal(await prepared.getAttribute("target"), null);
  await prepared.press("Enter");
  await page.waitForURL("**/route.html?*#prepared-ko");
  await page.locator("#prepared-ko .view-pending").press("ArrowRight");
  assert.equal(await page.locator("#prepared-ko .entry:visible").getAttribute("data-outcome"), "commit");
  await page.goBack();
  await page.locator("#Operations-KO").waitFor();
  assert.equal(await handoff.getAttribute("href"), "route.html?lang=ko&step=4");
  assert.equal(await handoff.getAttribute("target"), null);
  await handoff.press("Enter");
  await page.waitForURL("**/route.html?*");
  assert.equal(await page.locator(".stage:visible").getAttribute("id"), "step-ko-4");
  await page.locator("article:visible .next").click();
  assert.equal(await page.locator(".stage:visible").getAttribute("id"), "step-ko-5");
  await page.goBack();
  await page.locator("#Operations-KO").waitFor();
  const home = pathToFileURL(resolve(folder, "index.html")).href;
  await page.goto(home + "?engine=valkey&lang=ko");
  const target = async (selector) => new URL(await page.getAttribute(selector, "href"), page.url());
  for (const [selector, file] of [
    ["#catalog", "tools"],
    ["#restore-link", "recovery"],
    ["#manual", "manual"],
    ["#compare", "compare"],
    ["#handbook", "guide"],
    ["#kit", "guide"],
    ["#case-link", "cases/ko/valkeyduet"],
  ]) {
    assert.equal((await target(selector)).pathname, new URL(file + ".html", home).pathname);
    assert.equal((await target(selector)).protocol, "file:");
  }
  assert.equal((await target("#kit")).hash, "#First-restore-KO");
  await page.locator("#restore-link").press("Enter");
  await page.waitForURL("**/recovery.html?*");
  assert.equal((await target("#kit")).hash, "#First-restore-KO");
  assert.equal((await target("#kit")).protocol, "file:");
  for (const selector of ["#partition", "#network", "#catalog", "#manual", "#compare"]) {
    assert.equal((await target(selector)).protocol, "file:");
  }
  await page.locator("#network").press("Enter");
  await page.waitForURL("**/index.html?*");
  assert.equal(new URL(page.url()).searchParams.get("engine"), "valkey");
  await page.locator("#handbook").press("Enter");
  await page.waitForURL("**/guide.html?*");
  await page.locator('#Home-KO a[href="#Choose-a-tool-KO"]').press("Enter");
  await page.locator("#Choose-a-tool-KO").waitFor();
  await page.locator('#Choose-a-tool-KO a[href="#valkeyduet-KO"]').press("Enter");
  await page.locator("#valkeyduet-KO").waitFor();
  const steps = page.locator('#valkeyduet-KO a[href*="flow.html?"]');
  assert.equal(new URL(await steps.getAttribute("href"), page.url()).protocol, "file:");
  await steps.press("Enter");
  await page.waitForURL("**/flow.html?*");
  assert.equal(await page.locator("article:visible").getAttribute("id"),"ko-valkeyduet");
  await page.locator('article:visible [data-scene="3"]').click();
  assert.deepEqual(await page.locator("article:visible .pair b").allTextContents(), ["128", "64"]);
  await page.locator('article:visible .links a[href*="guide.html?"]').press("Enter");
  await page.locator("#valkeyduet-KO").waitFor();
  const drill = page.locator('#valkeyduet-KO a[href*="tools.html?"]');
  assert.equal(new URL(await drill.getAttribute("href"), page.url()).protocol, "file:");
  await drill.press("Enter");
  await page.waitForURL("**/tools.html?*");
  assert.equal(new URL(page.url()).searchParams.get("tool"), "valkeyduet");
  assert.equal(await page.getAttribute("html", "lang"), "ko");
  await page.locator("#handbook").press("Enter");
  await page.locator("#valkeyduet-KO").waitFor();
  await page.locator('#valkeyduet-KO a[href*="cases/ko/valkeyduet.html"]').press("Enter");
  await page.waitForURL("**/cases/ko/valkeyduet.html");
  assert.deepEqual(await page.locator(".pair dd").allTextContents(), ["128개", "64개"]);
  await page.locator(".language").press("Enter");
  await page.waitForURL("**/cases/valkeyduet.html");
  assert.equal(await page.getAttribute("html", "lang"), "en");
  await page.locator(".primary").press("Enter");
  await page.waitForURL("**/tools.html?*");
  assert.equal(new URL(page.url()).searchParams.get("tool"), "valkeyduet");
  assert.equal(await page.getAttribute("html", "lang"), "en");
});

for (const [lang, width] of layouts) {
  test("keep links to other chapters usable in a one-chapter PDF, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const suffix = lang === "ko" ? "-KO" : "";
    const chapter = "#First-restore" + suffix;
    const next = "#SQLite-transfer" + suffix;
    await page.goto(page.url() + chapter);
    const link = page.locator(chapter + ' a[href="' + next + '"]');
    await link.waitFor();
    const web = "https://fjvbn2003.github.io/duet-lab/guide.html?lang=" + lang + next;
    const pdf = await page.pdf({ format: "A4", printBackground: true, displayHeaderFooter: false });
    assert.ok(pdf.includes(Buffer.from("/URI (" + web + ")")), "The other chapter is outside this PDF.");
    assert.equal(pdf.includes(Buffer.from("/URI (file:")), false);
    assert.equal(await link.getAttribute("href"), next);
    await link.press("Enter");
    await page.locator(next).waitFor();
  });

  test("print the offline guide without exposing local paths, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const chapter = "#Operations" + (lang === "ko" ? "-KO" : "");
    await page.goto(page.url() + chapter);
    await page.locator(chapter).waitFor();
    const path = `route.html?lang=${lang}#drain-${lang}`;
    const link = page.locator(`${chapter} a[href$="${path}"]`).first();
    const online = "https://fjvbn2003.github.io/duet-lab/" + path;
    assert.equal(await link.getAttribute("href"), path);
    const pdf = await page.pdf({ format: "A4", printBackground: true, displayHeaderFooter: false });
    assert.equal(pdf.includes(Buffer.from("/URI (file:")), false);
    assert.ok(pdf.includes(Buffer.from("/URI (" + online + ")")));
    assert.equal(await link.getAttribute("href"), path);
    // Opening and dismissing preview can dispatch the print events more than once.
    await page.evaluate(() => {
      dispatchEvent(new Event("beforeprint"));
      dispatchEvent(new Event("beforeprint"));
    });
    assert.equal(await link.getAttribute("href"), online);
    await page.evaluate(() => dispatchEvent(new Event("afterprint")));
    assert.equal(await link.getAttribute("href"), path);
  });

  test("compare two pgduet inserts from the offline guide, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const chapter = "#Operations" + (lang === "ko" ? "-KO" : "");
    await page.goto(page.url() + chapter);
    const link = page.locator(chapter + ' a[href$="pgduet.html#two-clocks"]');
    const path = "cases/" + (lang === "ko" ? "ko/" : "") + "pgduet.html#two-clocks";
    assert.equal(await link.getAttribute("href"), path);
    const destination = new URL(path, page.url()).href;
    await link.press("Enter");
    await page.waitForURL(destination);
    assert.equal(new URL(page.url()).protocol, "file:");
    const chart = page.locator("#two-clocks");
    const first = chart.locator("#pick-52");
    const second = chart.locator("#pick-53");
    assert.equal(await first.isChecked(), true);
    assert.equal(await chart.locator("article:visible").count(), 1);
    assert.match(await chart.locator("article:visible").innerText(), /−4\.173 ms/);
    await first.press("ArrowRight");
    assert.equal(await second.isChecked(), true);
    assert.match(await chart.locator("article:visible").innerText(), /\+1\.145 ms/);
    assert.equal(await chart.locator("article:visible .reads code").first().textContent(), "b");
    await page.evaluate(axeScript);
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await chart.locator("article:visible").count(), 2);
    assert.equal(await chart.locator("label:visible").count(), 0);
    await page.emulateMedia({ media: "screen" });
    assert.equal(await second.isChecked(), true);
    await second.press("ArrowLeft");
    assert.equal(await first.isChecked(), true);
    assert.equal(await chart.locator("article:visible .reads code").first().textContent(), "a");
    await audit(page);
  });

  test("check order and receipt coverage without changing data, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const chapter = "#Operations" + (lang === "ko" ? "-KO" : "");
    await page.goto(page.url() + chapter);
    const path = "cases/" + (lang === "ko" ? "ko/" : "") + "pgduet.html#missing-receipt";
    const link = page.locator(chapter + ' a[href$="pgduet.html#missing-receipt"]');
    assert.equal(await link.getAttribute("href"), path);
    const target = new URL(path, page.url()).href;
    await link.press("Enter");
    await page.waitForURL(target);
    const story = page.locator("#missing-receipt");
    await story.locator("#choose-plain").focus();
    for (const [choice, exit] of [["plain", "0"], ["all", "2"], ["required", "1"]]) {
      if (choice !== "plain") await page.keyboard.press("ArrowRight");
      assert.equal(await story.locator("#choose-" + choice).isChecked(), true);
      assert.equal(await story.locator("article:visible").count(), 1);
      assert.equal(await story.locator("article:visible .rc").textContent(), exit);
      assert.match(await story.locator("article:visible").innerText(), /public\.receipts/);
      assert.equal(await story.locator(".receipt-grid [data-missing]").count(), 1);
    }
    const selected = await story.locator("article:visible h3 code").evaluate((command) => {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(command);
      selection.removeAllRanges();
      selection.addRange(range);
      const text = selection.toString();
      selection.removeAllRanges();
      return text;
    });
    assert.equal(selected, "pgduet verify --all-managed --require-table public.orders --require-table public.receipts");
    await page.evaluate(axeScript);
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await story.locator("article:visible").count(), 3);
    assert.equal(await story.locator("label:visible").count(), 0);
    await page.emulateMedia({ media: "screen" });
    assert.equal(await story.locator("#choose-required").isChecked(), true);
    await story.locator('label[for="choose-plain"]').click();
    assert.equal(await story.locator("article:visible .rc").textContent(), "0");
  });

  test("a passing marker and three rejected orders, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const chapter = "#Operations" + (lang === "ko" ? "-KO" : "");
    const path = "cases/" + (lang === "ko" ? "ko/" : "") + "etcdduet.html#etcd-space";
    await page.goto(page.url() + chapter);
    const link = page.locator(chapter + ' a[href$="etcdduet.html#etcd-space"]');
    assert.equal(await link.getAttribute("href"), path);
    const target = new URL(path, page.url()).href;
    await link.press("Enter");
    await page.waitForURL(target);
    const replay = page.locator("#etcd-space");
    assert.equal(await page.locator("script").count(), 0);
    await replay.locator("#space-check").focus();
    for (const [name, revision, exit] of [["check", 129, 0], ["status", 130, 0], ["orders", 130, 1]]) {
      if (name !== "check") await page.keyboard.press("ArrowRight");
      const scene = replay.locator("article:visible");
      assert.equal(await scene.count(), 1);
      assert.equal(await scene.getAttribute("id"), "space-scene-" + name);
      assert.ok(await replay.locator("#space-" + name).isChecked());
      assert.ok((await scene.locator(".space-rev").textContent()).includes(String(revision)));
      assert.ok((await scene.locator(".space-exit strong").textContent()).endsWith(" " + exit));
      assert.match(await scene.locator("figure").innerText(), /912 KiB/);
      assert.equal(await scene.locator(".space-node strong").last().textContent(), "17,296 KiB");
      assert.equal((await scene.innerText()).includes("NOSPACE"), name !== "check");
      assert.equal(await scene.locator(".space-used").first().evaluate((el) => getComputedStyle(el).animationName), "none");
    }
    assert.match(await replay.locator("article:visible").innerText(), /endpoint_error/);
    await page.evaluate(axeScript);
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await replay.locator("article:visible").count(), 3);
    assert.equal(await replay.locator("label:visible").count(), 0);
    await page.emulateMedia({ media: "screen" });
    assert.ok(await replay.locator("#space-orders").isChecked());
    await replay.locator('label[for="space-check"]').click();
    assert.ok(await replay.locator("#space-scene-check").isVisible());
  });

  for (const [tool, section, expected] of [
    ["valkeyduet", "replica-window", [
      ["40 / 40", "40 / 40", "40 / 40"], ["40 / 40", "0 / 40", "40 / 40"],
      ["208 / 300", "0 / 300", "208 / 300"], ["8 / 8", "0 / 8", "8 / 8"],
    ]],
    ["gitduet", "saved-refs", [["700", "900"], ["—", "900"], ["700", "900"]]],
    ["s3duet", "saved-invoice", [
      ["store-7", "store-7"], ["store-7", "store-9"], ["store-9", "store-9"],
      ["store-7", "store-7"], ["store-7", "store-7"],
    ]],
  ]) {
    test("read both copies in " + tool + ", " + lang, async (t) => {
      const page = await open(t, "guide.html", lang, width);
      const chapter = "#Operations" + (lang === "ko" ? "-KO" : "");
      await page.goto(page.url() + chapter);
      const path = "cases/" + (lang === "ko" ? "ko/" : "") + tool + ".html#" + section;
      const link = page.locator(chapter + ' a[href$="' + tool + '.html#' + section + '"]');
      assert.equal(await link.getAttribute("href"), path);
      const target = new URL(path, page.url()).href;
      await link.press("Enter");
      await page.waitForURL(target);
      const record = page.locator("#" + section);
      assert.equal(await page.locator("script").count(), 0);
      await record.locator("input").first().focus();
      for (const [i, row] of expected.entries()) {
        if (i > 0) await page.keyboard.press("ArrowRight");
        const scene = record.locator("article:visible");
        assert.equal(await scene.count(), 1);
        const choice = record.locator("input").nth(i);
        assert.ok(await choice.isChecked());
        assert.equal(await choice.getAttribute("aria-controls"), await scene.getAttribute("id"));
        assert.deepEqual(await scene.locator(".record-value").allTextContents(), row);
        assert.equal(await scene.locator(".record-drawing").evaluate((el) => getComputedStyle(el).animationName), "none");
        if (tool === "valkeyduet") {
          const lengths = await scene.locator(".record-fill").evaluateAll((els) => els.map((el) => el.width.baseVal.value));
          assert.deepEqual(lengths, row.map((value) => {
            const [n, total] = value.split(" / ").map(Number);
            return 600 * n / total;
          }));
          if (i === 2) assert.match(await scene.innerText(), /NOREPLICAS/);
          if (i === 3) assert.match(await scene.innerText(), /178\.876/);
        } else if (tool === "s3duet") {
          const pass = lang === "ko" ? "일치" : "Match";
          const fail = lang === "ko" ? "다름" : "Mismatch";
          assert.deepEqual(await scene.locator(".archive-verdict b").allTextContents(), [
            i === 1 ? fail : pass, [0, 3].includes(i) ? pass : fail,
          ]);
          assert.equal(await scene.locator(".marker-missing").count(), i === 4 ? 2 : 0);
          assert.match(await scene.innerText(), /28/);
        } else {
          assert.equal((await scene.innerText()).includes("reviewed 700"), i !== 1);
        }
      }
      await page.evaluate(axeScript);
      await audit(page);
      await page.emulateMedia({ media: "print" });
      assert.equal(await record.locator("article:visible").count(), expected.length);
      assert.equal(await record.locator("label:visible").count(), 0);
      await page.emulateMedia({ media: "screen" });
      assert.ok(await record.locator("input").last().isChecked());
      await record.locator("label").first().click();
      assert.ok(await record.locator("article").first().isVisible());
    });
  }

  test("standalone cases, " + lang, async (t) => {
    const folder = lang === "ko" ? "cases/ko/" : "cases/";
    const page = await open(t, folder + "index.html", lang, width);
    const base = new URL("index.html", page.url()).href;
    assert.equal(await page.locator(".group li").count(), 12);
    for (const tool of Object.keys(example("fieldwork.json"))) {
      await page.locator('.groups a[href="' + tool + '.html"]').press("Enter");
      await page.waitForURL(new URL(tool + ".html", base).href);
      await page.locator(".stop").waitFor();
      assert.equal(await page.locator("main h1").count(), 1);
      assert.equal(await page.locator(".pair dd").count(), 2);
      const figure = page.locator('#ubuntu svg[role="img"]');
      assert.equal(await figure.count(), 1, tool);
      assert.ok(await figure.isVisible(), tool);
      assert.ok(await figure.getAttribute("aria-label"), tool);
      const outside = await figure.evaluate((svg) => {
        const { width, height } = svg.viewBox.baseVal;
        return Array.from(svg.querySelectorAll("text")).filter((node) => {
          const box = node.getBBox();
          return box.x < 0 || box.y < 0 || box.x + box.width > width || box.y + box.height > height;
        }).map((node) => node.textContent);
      });
      assert.deepEqual(outside, [], tool);
      if (tool === "weedduet") {
        await page.locator('a[href="#rejoin"]').press("Enter");
        const trial = page.locator("#rejoin");
        const summary = trial.locator("summary");
        const finding = trial.locator("details p").first();
        assert.equal(await trial.locator("svg g").count(), 50);
        assert.equal(await trial.locator("svg g path").count(), 19);
        assert.equal(await finding.isVisible(), false);
        await summary.press("Enter");
        assert.equal(await finding.isVisible(), true);
        assert.match(await finding.textContent(), /19/);
        await checkWidth(page);
        await summary.press("Space");
        assert.equal(await finding.isVisible(), false);

        await page.locator('a[href="#one-byte"]').press("Enter");
        const comparison = page.locator("#one-byte");
        const metrics = comparison.locator("details p").nth(1);
        assert.equal(await metrics.isVisible(), false);
        await comparison.locator("summary").press("Enter");
        assert.match(await metrics.innerText(), /duet_collector_success=1.*tree_mismatch/s);
        assert.equal(await metrics.isVisible(), true);
        assert.equal(await comparison.locator("svg rect").count(), 4);
        await checkWidth(page);
        await comparison.locator("summary").press("Space");
        assert.equal(await metrics.isVisible(), false);
      }
      for (const selector of [".primary", ".choice > a"]) {
        const url = new URL(await page.getAttribute(selector, "href"), page.url());
        assert.equal(url.protocol, "file:");
        assert.equal(url.searchParams.get("tool"), tool);
        assert.equal(url.searchParams.get("lang"), lang);
      }
      await checkWidth(page);
      await page.locator(".library").press("Enter");
      await page.waitForURL(base);
    }
  });

  test("identify only a reviewed sqliteduet, offline, " + lang, async (t) => {
    const page = await open(t, "backup.html", lang, width);
    const active = page.locator("article:visible");
    const file = active.locator('input[type="file"]');
    const status = active.locator(".identified");
    const [client] = example("sqlite-stop.json").clients;
    const name = "private-identifier";
    const input = size => file.setInputFiles({
      name, mimeType: "application/octet-stream", buffer: Buffer.alloc(size, 33),
    });
    await active.locator("a.version-link").press("Enter");
    await active.locator(".versions h2:focus").waitFor();
    await input(0);
    await page.locator('.identified:visible[data-state="size"]').waitFor();
    await input(2 ** 21);
    await page.locator('.identified:visible[data-state="size"]').waitFor();
    await input(client.bytes);
    await page.locator('.identified:visible[data-state="unknown"]').waitFor();
    assert.equal(await file.inputValue(), "");
    assert.ok(!(await page.content()).includes(name));
    assert.ok(!(await status.innerText()).includes(client.commit.slice(0, 8)));
    await active.locator(".switch").press("Enter");
    await active.locator(".versions h2:focus").waitFor();
    assert.equal(await status.getAttribute("data-state"), "unknown");
    await active.locator(".checksums summary").press("Enter");
    assert.deepEqual(await active.locator(".checksums .hash:visible").allTextContents(),
      example("sqlite-stop.json").clients.map(c => c.sha256));
    await audit(page);
    await active.locator(".reset").press("Enter");
    assert.equal(await status.textContent(), "");
    assert.equal(await page.locator('input[type="file"]').evaluateAll(nodes =>
      nodes.every(n => n.value === "" && !n.files.length)), true);
  });

  test("restore orders from three SQLite copies offline, " + lang, async (t) => {
    const page = await open(t, "backup.html", lang, width);
    const other = lang === "ko" ? "en" : "ko";
    const article = page.locator("article:visible");
    const trial = article.locator(".trial:visible");
    const player = article.locator("video");
    assert.equal(await article.locator(".save").isVisible(), false);
    assert.ok(await player.evaluate(video => video.paused && !video.autoplay && !video.currentTime));
    for (const [i, answer] of ["one", "refused", "both"].entries()) {
      await article.locator(`[data-open="${i}"]`).press("Enter");
      await trial.locator("h2:focus").waitFor();
      assert.equal(await trial.getAttribute("id"), `copy-${i + 1}-${lang}`);
      assert.equal(await trial.locator(".reveal").isVisible(), false);
      await trial.locator('[data-pick="both"]').press("Enter");
      assert.equal(await trial.locator(".notice").getAttribute("data-match"), answer === "both" ? "yes" : "no");
      assert.equal(await trial.locator(".outcome b").textContent(),
        await trial.locator(`[data-pick="${answer}"]`).textContent());
      await trial.locator(`[data-pick="${answer}"]`).press("Enter");
      await article.locator(".switch").press("Enter");
      assert.equal(await trial.getAttribute("id"), `copy-${i + 1}-${other}`);
      assert.equal(await trial.locator('[aria-pressed="true"]').getAttribute("data-pick"), answer);
      assert.equal(await trial.locator(".reveal").isVisible(), true);
      await article.locator(".switch").press("Enter");
      await audit(page);
    }
    if (await player.evaluate(video => video.canPlayType('video/mp4; codecs="avc1.42E01E"'))) {
      for (const time of [15, 22]) {
        const button = article.locator(`[data-time="${time}"]`);
        await button.press("Enter");
        for (const language of [lang, other]) {
          if (language === other) await article.locator(".switch").press("Enter");
          await page.waitForFunction(time => {
            const video = document.querySelector("article:not([hidden]) video");
            return video.paused && video.currentTime === time && video.readyState >= 2 && !video.seeking;
          }, time);
          assert.equal(new URL(page.url()).hash, "#film-" + language);
          const note = await button.getAttribute("data-note");
          await page.waitForFunction(note =>
            document.querySelector("article:not([hidden]) .feedback").textContent === note, note);
        }
        await article.locator(".switch").press("Enter");
      }
    }
    await article.locator(".script summary").press("Enter");
    assert.equal(await article.locator(".script li:visible").count(), 5);
    await article.locator(".reset").press("Enter");
    assert.equal(await trial.getAttribute("id"), "copy-1-" + lang);
    assert.equal(await page.locator('[aria-pressed="true"],details[open]').count(), 0);
    assert.equal(await player.evaluate(video => video.currentTime), 0);
  });

  test("the Wiki link opens the interrupted transfer at the selected step, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const suffix = lang === "ko" ? "-KO" : "";
    const other = suffix ? "" : "-KO";
    const chapter = "#SQLite-transfer" + suffix;
    const link = "#SQLite-stop" + suffix;
    await page.goto(new URL(link, page.url()).href);
    const heading = page.locator(link);
    await heading.waitFor();
    const y = (await heading.boundingBox()).y;
    assert.ok(y >= (await page.locator("header").boundingBox()).height && y < 150);
    assert.equal(await page.locator("#contents [aria-current]").getAttribute("href"), chapter);
    assert.equal(await page.locator("#source").getAttribute("href"),
      "https://github.com/fjvbn2003/duet-lab/wiki/" + chapter.slice(1));
    await page.locator(chapter + " .interruption label").last().click();
    await page.locator("#language").press("Enter");
    await page.locator("#SQLite-stop" + other).waitFor();
    assert.equal(await page.locator(".interruption [data-stop]:visible").getAttribute("data-stop"), "3");
    await page.locator("#language").press("Enter");
    await heading.waitFor();
    if (width <= 880) await page.locator("#menu").press("Enter");
    await page.locator("#contents [aria-current]").press("Enter");
    await page.waitForURL("**" + chapter);
    await page.locator(chapter + " h1:focus").waitFor();
    await page.locator(chapter + ' a[href="' + link + '"]').click();
    await page.locator(link + ":focus").waitFor();
    assert.equal(await page.locator(".interruption [data-stop]:visible").getAttribute("data-stop"), "3");
  });

  test("stop a SQLite backup before and after its receipt, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const slug = "SQLite-transfer" + (lang === "ko" ? "-KO" : "");
    await page.goto(new URL("#" + slug, page.url()).href);
    const trial = page.locator("#" + slug + " .interruption");
    const panel = trial.locator("[data-stop]:visible");
    const radios = trial.getByRole("radio");
    const stops = example("sqlite-stop.json").stops;
    for (const ext of ["mp4", "vtt"]) {
      const clip = "clips/backup." + lang + "." + ext;
      const href = await page.locator("#" + slug + ' a[href$="' + clip + '"]').getAttribute("href");
      assert.equal(href, clip);
    }
    assert.equal(await page.locator("video, audio").count(), 0);
    await radios.nth(1).focus();
    for (const i of [1, 2, 0, 1]) {
      assert.equal(await radios.nth(i).isChecked(), true);
      assert.equal(await panel.count(), 1);
      assert.equal(await panel.getAttribute("data-stop"), String(i + 1));
      assert.equal(await panel.locator("samp").textContent(), "verify " + stops[i].verify + " · restore " + stops[i].restore);
      await checkWidth(page);
      await page.keyboard.press("ArrowRight");
    }
    await trial.locator("label").first().click();
    assert.equal(await panel.getAttribute("data-stop"), "1");
    const flip = "#SQLite-stop" + (lang === "ko" ? "" : "-KO");
    assert.equal(await page.locator("#language").getAttribute("href"), flip);
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await panel.count(), 3);
  });

  test("pasting a role alert opens a matching observation, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    for (const suffix of ["Reversed", "Unverified", "Mismatch"]) {
      const signal = "DuetPairRole" + suffix;
      if (width <= 880) await page.locator("#menu").press("Enter");
      await page.locator("#query").fill(signal);
      await page.locator("#contents a.hit").first().press("Enter");
      const drill = page.locator("article:visible .role-drill");
      await drill.waitFor();
      assert.equal(await drill.locator("[data-pair]:visible samp").textContent(), signal);
      assert.equal(await page.inputValue("#query"), "");
    }
  });

  test("match both targets to the measured Valkey role flags, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const link = "#Pair-roles" + (lang === "ko" ? "-KO" : "");
    await page.goto(new URL(link, page.url()).href);
    const drill = page.locator("article:visible .role-drill");
    const radio = drill.getByRole("radio");
    await drill.locator("label").first().click();
    await radio.first().focus();
    const rows = example("role-flags.json").samples.filter((s) => !["restored", "restart"].includes(s.scenario));
    assert.equal(await radio.count(), rows.length);
    const height = await drill.evaluate((el) => el.offsetHeight);
    for (const [i, row] of rows.entries()) {
      if (i) await page.keyboard.press("ArrowRight");
      const answer = drill.locator("[data-pair]:visible");
      assert.equal(await radio.nth(i).isChecked(), true);
      assert.equal(await answer.getAttribute("data-pair"), row.scenario);
      assert.equal(await answer.getAttribute("id"), await radio.nth(i).getAttribute("aria-describedby"));
      const pair = row.flags.map((n, j) => "ab"[j] + " = " + (n ?? "–"));
      assert.equal(await answer.locator("strong").textContent(), pair.join(" · "));
      const alert = row.after.find((name) => name.startsWith("DuetPair"));
      const verdict = await answer.locator("samp").textContent();
      if (alert) assert.equal(verdict, alert);
      else assert.doesNotMatch(verdict, /DuetPair/);
      assert.equal(await answer.locator(".response").first().evaluate((p) => p.getAnimations().length), 0);
      assert.equal(await drill.evaluate((el) => el.offsetHeight), height);
      await checkWidth(page);
    }
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await drill.locator("[data-pair]:visible").count(), 6);
    await page.emulateMedia({ media: "screen", reducedMotion: "reduce" });
    await page.locator("#language").press("Enter");
    await page.waitForURL((url) => url.hash === (lang === "ko" ? "#Pair-roles" : "#Pair-roles-KO"));
    assert.equal(await page.locator("article:visible .role-drill input:checked").inputValue(), "outage");
  });

  test("follow the receipt gap after Mismatch resolves, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const events = example("role-notices.json").with_review.stages.flatMap((row) => row.deliveries);
    if (width <= 880) await page.locator("#menu").press("Enter");
    await page.locator("#query").fill("DuetPairRoleReview");
    const first = page.locator("#contents a.hit").first();
    const link = "#Role-notices" + (lang === "ko" ? "-KO" : "");
    await first.waitFor();
    assert.equal(await first.getAttribute("href"), link);
    await first.press("Enter");
    await page.waitForURL((url) => url.hash === link);
    const drill = page.locator("article:visible .notice-drill");
    await drill.waitFor();
    for (const query of ["DuetPairRoleReview · resolved", "resolved"]) {
      if (width <= 880) await page.locator("#menu").press("Enter");
      await page.locator("#query").fill(query);
      assert.equal(await first.getAttribute("href"), link);
      await first.press("Enter");
      assert.equal(await drill.locator("input:checked").inputValue(), query === "resolved" ? "gap" : "aligned");
    }
    const radio = drill.getByRole("radio");
    assert.equal(await radio.count(), 4);
    const initial = await drill.evaluate((el) => el.offsetHeight);
    await radio.first().focus();
    const steps = [
      ["Mismatch", "resolved"], ["Unverified", "firing"],
      ["Reversed", "firing"], ["Review", "resolved"],
    ];
    for (const [i, [suffix, state]] of steps.entries()) {
      if (i) await page.keyboard.press("ArrowRight");
      const event = events.find((row) => row.alert === "DuetPairRole" + suffix && row.state === state);
      const current = drill.locator("[data-receipt]:visible");
      const chart = drill.locator("svg:visible");
      assert.equal(await chart.count(), 1);
      assert.equal(await chart.getAttribute("data-layout"), width < 680 ? "narrow" : "wide");
      const dot = chart.locator("[data-at]:visible");
      assert.equal(await dot.count(), 1);
      assert.equal(await dot.getAttribute("data-at"), await radio.nth(i).inputValue());
      assert.equal(await dot.evaluate((el) => el.getAnimations().length), 0);
      assert.equal(await current.locator("samp").textContent(), event.alert + " · " + state);
      const time = new Date(Math.round(Date.parse(event.notified_at) / 100) * 100);
      assert.equal(await current.locator("time").textContent(), time.toISOString().slice(11, 21));
      assert.equal(await drill.evaluate((el) => el.offsetHeight), initial);
      await checkWidth(page);
    }
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await drill.locator("[data-receipt]:visible").count(), 4);
    assert.equal(await drill.locator("[data-at]:visible").count(), 0);
    assert.equal(await drill.locator("svg:visible").getAttribute("data-layout"), "wide");
    await page.emulateMedia({ media: "screen" });
    await page.locator("#language").press("Enter");
    await page.waitForURL((url) => url.hash === (lang === "ko" ? "#Role-notices" : "#Role-notices-KO"));
    assert.equal(await page.locator("article:visible .notice-drill input:checked").inputValue(), "aligned");
  });

  test("the signed client handover keeps the request and key visible, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const slug = "Signed-clients" + (lang === "ko" ? "-KO" : "");
    await page.goto(new URL("#" + slug, page.url()).href);
    const drill = page.locator("article:visible .signed-drill");
    assert.equal(
      await page.locator("article:visible h1").textContent(),
      await page.locator('#contents [aria-current="page"]').textContent(),
    );
    const radio = drill.getByRole("radio");
    assert.equal(await radio.count(), 4);
    const expected = [
      ["1", "1", "1", "A", "B", "none", "pin"],
      ["0", "2", "2", "A", "B", "pin", "pin"],
      ["2", "3", "2", "A", "B", "pin", "pin"],
      ["2", "3", "3", "A", "A", "pin", "pin"],
    ];
    await radio.first().focus();
    for (const [i, row] of expected.entries()) {
      if (i) await page.keyboard.press("ArrowRight");
      assert.equal(await radio.nth(i).isChecked(), true);
      const pair = drill.locator("[data-verdict]:visible");
      assert.equal(await pair.count(), 1);
      assert.deepEqual(await pair.evaluate((el) => [
        el.dataset.verdict, el.dataset.request, el.dataset.report,
        ...Array.from(el.querySelectorAll("[data-key]"), (item) => item.dataset.key),
        ...Array.from(el.querySelectorAll("[data-toolset]"), (item) => item.dataset.toolset),
      ]), row);
      await checkWidth(page);
    }
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await drill.locator("[data-verdict]:visible").count(), 4);
    await page.emulateMedia({ media: "screen", reducedMotion: "reduce" });
    await page.locator("#language").press("Enter");
    await page.waitForURL((url) => url.hash === (lang === "ko" ? "#Signed-clients" : "#Signed-clients-KO"));
    assert.equal(await page.locator("article:visible .signed-drill input:checked").inputValue(), "4");
  });

  test("same bytes, two requests and an independently reviewed digest, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const slug = "Same-data" + (lang === "ko" ? "-KO" : "");
    await page.goto(new URL("#" + slug, page.url()).href);
    const field = page.locator("article:visible .request-drill");
    const radio = field.getByRole("radio");
    assert.equal(await radio.count(), 3);
    await radio.first().focus();
    for (const [i, stage] of ["stale", "held", "restored"].entries()) {
      if (i) await page.keyboard.press("ArrowRight");
      assert.ok(await radio.nth(i).isChecked());
      const panel = field.locator("[data-request]:visible");
      assert.equal(await panel.count(), 1);
      assert.equal(await panel.getAttribute("data-request"), stage);
      assert.equal(await panel.getAttribute("id"), await radio.nth(i).getAttribute("aria-describedby"));
      assert.equal(await panel.locator("[data-id]").getAttribute("data-id"), i === 0 ? "01" : "02");
      assert.deepEqual(await panel.locator("[data-order]").allTextContents(), ["42", "43", "44"]);
      await checkWidth(page);
    }
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await field.locator("[data-request]:visible").count(), 3);
    await page.emulateMedia({ media: "screen" });
    await page.locator("#language").press("Enter");
    await page.waitForURL((u) => u.hash === (lang === "ko" ? "#Same-data" : "#Same-data-KO"));
    const translated = lang === "ko" ? "#First-restore" : "#First-restore-KO";
    await page.locator(translated + " .request-drill").waitFor({ state: "visible" });
    assert.equal(await field.locator("input:checked").inputValue(), "restored");
    assert.equal(await field.locator("[data-request]:visible").getAttribute("data-request"), "restored");
  });

  test("same switch exit, different active clients, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const slug = "Switch-output" + (lang === "ko" ? "-KO" : "");
    await page.goto(new URL("#" + slug, page.url()).href);
    const trial = example("switch-output.json").rounds[0];
    const output = page.locator("article:visible .switch-drill");
    const radio = output.getByRole("radio");
    assert.equal(await radio.count(), 3);
    await radio.first().focus();
    for (const [i, key] of ["switch_exit", "active", "target_path_exit"].entries()) {
      if (i) await page.keyboard.press("ArrowRight");
      assert.ok(await radio.nth(i).isChecked());
      const shown = output.locator("[data-step]:visible");
      assert.equal(await shown.count(), 1);
      assert.equal(await shown.getAttribute("id"), await radio.nth(i).getAttribute("aria-describedby"));
      const expected = ["A", "B"].map((host) => String(trial[host][key]).slice(0, 8));
      assert.deepEqual(await shown.locator("samp").allTextContents(), expected);
      await checkWidth(page);
    }
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await output.locator("[data-step]:visible").count(), 3);
    await page.emulateMedia({ media: "screen" });
    await page.locator("#language").press("Enter");
    const other = lang === "ko" ? "" : "-KO";
    await page.waitForURL((url) => url.hash === "#Switch-output" + other);
    // The URL may change before the old chapter is hidden.
    const translated = page.locator("#Client-rollout" + other);
    await translated.waitFor({ state: "visible" });
    assert.equal(await translated.locator(".switch-drill input:checked").inputValue(), "path");
    await translated.locator(".signed-drill label").nth(1).click();
    const original = lang === "ko" ? "-KO" : "";
    assert.equal(await page.locator("#language").getAttribute("href"), "#Signed-clients" + original);
  });

  test("review the two hosts through an update and a rollback, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const slug = "Client-rollout" + (lang === "ko" ? "-KO" : "");
    await page.goto(new URL("#" + slug, page.url()).href);
    const figure = page.locator("#" + slug + " .rollout");
    const steps = figure.locator("[data-select]");
    assert.equal(await steps.count(), 5);
    const labels = [["RC2", "RC2"], ["RC2", "new"], ["new", "new"], ["RC2", "new"], ["RC2", "RC2"]];
    for (const i of [0, 1, 2, 3, 4, 1]) {
      const step = steps.nth(i);
      await step.press(i === 3 ? " " : "Enter");
      assert.equal(await figure.getAttribute("data-step"), String(i));
      assert.equal(await figure.locator('[aria-pressed="true"]').count(), 1);
      assert.equal(await step.getAttribute("aria-pressed"), "true");
      const name = (await step.innerText()).replace(/\s+/g, " ").trim();
      assert.equal(await figure.getByRole("button", { name, exact: true }).count(), 1);
      const describedBy = await step.getAttribute("aria-describedby");
      assert.ok(describedBy);
      const desc = await figure.locator("#" + describedBy).textContent();
      const [a, b] = labels[i].map((key) => key === "RC2" ? key : lang === "ko" ? "새 버전" : "New");
      assert.ok(desc.includes("A " + a + ", B " + b));
      assert.equal(await figure.locator("[data-note]:visible").count(), 1);
      assert.equal(await figure.locator("[data-note]:visible").getAttribute("data-note"), String(i));
      assert.equal(await step.evaluate((el) => el === document.activeElement), true);
      const trial = example("upgrade-rc2.json");
      const activePaths = await figure.locator("[data-note]:visible .selected-paths code").allTextContents();
      const expected = trial.selections[i].selected.map((k) => "…/versions/" + trial.archive_sha256[k].slice(0, 12) + "…");
      assert.deepEqual(activePaths, expected);
      const checks = figure.locator("[data-note]:visible [data-approved]");
      assert.equal(await checks.count(), 2);
      for (const release of ["candidate", "RC2"]) {
        const row = figure.locator('[data-note]:visible [data-approved="' + release + '"]');
        const ok = trial.selections[i].selected.map((name) => name === release);
        const yes = lang === "ko" ? "일치" : "Match";
        const no = lang === "ko" ? "다름" : "Differs";
        const actual = await row.locator("td").allTextContents();
        assert.deepEqual(actual, [...ok.map((v) => v ? yes : no), ok.every(Boolean) ? "0" : "1"]);
      }
      assert.deepEqual(await step.locator("[data-build]").evaluateAll((els) => els.map((el) => el.dataset.build)), labels[i]);
      await checkWidth(page);
    }
    await audit(page);
    await page.emulateMedia({ media: "print" });
    assert.equal(await figure.locator("[data-note]:visible").count(), 5);
    assert.equal(await figure.locator("[data-approved]:visible").count(), 10);
    await page.emulateMedia({ media: "screen", reducedMotion: "reduce" });
    assert.equal(await figure.locator("[data-note]:visible").count(), 1);
    // The active column and keyboard focus can be on different steps.
    await steps.nth(1).press("Tab");
    const focusNumber = steps.nth(2).locator("span").first();
    assert.equal(await figure.getAttribute("data-step"), "1");
    assert.equal(await steps.nth(2).evaluate(el => el.matches(":focus-visible")), true);
    const ringFits = await focusNumber.evaluate((n) => {
      const style = getComputedStyle(n);
      const width = Number.parseFloat(style.outlineWidth);
      const gap = width + Number.parseFloat(style.outlineOffset);
      const { left, right } = n.getBoundingClientRect();
      const column = n.parentElement.getBoundingClientRect();
      return style.outlineStyle === "solid" && width >= 2 && left - gap >= column.left && right + gap <= column.right;
    });
    assert.ok(ringFits);
    for (const [key, next] of [
      ["ArrowLeft", 1], ["ArrowLeft", 0], ["ArrowLeft", 0],
      ["ArrowRight", 1], ["ArrowRight", 2], ["ArrowRight", 3],
      ["ArrowRight", 4], ["ArrowRight", 4], ["Shift+ArrowLeft", 4],
    ]) {
      await page.keyboard.press(key);
      assert.equal(await steps.nth(next).evaluate((b) => b === document.activeElement), true, key);
      assert.equal(await figure.getAttribute("data-step"), "1");
    }
    await page.keyboard.press("ArrowLeft");
    await page.keyboard.press("Enter");
    assert.equal(await figure.getAttribute("data-step"), "3");
    await steps.last().click();
    assert.equal(await figure.getAttribute("data-step"), "4");
  });

  test("project Wiki navigation and search, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const suffix = lang === "ko" ? "-KO" : "";
    const slug = (project) => project + suffix;
    // A delayed hashchange here would send focus back to the title during the next keypress.
    const firstURL = page.url();
    await page.locator("#brand").press("Enter");
    assert.equal(page.url(), firstURL);
    await page.locator("#" + slug("Home") + " h1:focus").waitFor();
    for (const tool of Object.keys(example("fieldwork.json"))) {
      const current = slug(tool);
      await page.locator("#brand").press("Enter");
      await page.locator("#" + slug("Home")).waitFor();
      await page.locator("#" + slug("Home") + ' a[href="#' + slug("Choose-a-tool") + '"]').press("Enter");
      await page.locator("#" + slug("Choose-a-tool")).waitFor();
      await page.locator("#" + slug("Choose-a-tool") + ' a[href="#' + current + '"]').press("Enter");
      await page.locator("#" + current).waitFor();
      assert.equal(
        await page.getAttribute("#source", "href"),
        "https://github.com/fjvbn2003/" + tool + "/wiki",
      );
      await page.locator("#language").press("Enter");
      await page.locator("#" + tool + (suffix ? "" : "-KO")).waitFor();
      await page.locator("#language").press("Enter");
      await page.locator("#" + current).waitFor();
      await checkWidth(page);
      const entry = page.locator("#" + current + " .online a");
      const route = "cases/" + (suffix ? "ko/" : "") + tool + ".html";
      const builtIn = new URL(page.url()).pathname.endsWith("/docs/guide.html");
      const expected = new URL(route, builtIn ? page.url() : "https://fjvbn2003.github.io/duet-lab/");
      assert.equal(new URL(await entry.getAttribute("href"), page.url()).href, expected.href);
      assert.equal(await entry.getAttribute("target"), builtIn ? null : "_blank");
      const pilot = page.locator("#" + current + ' a[href="#' + slug("Pilot") + '"]');
      await pilot.press("Enter");
      await page.locator("#" + slug("Pilot")).waitFor();
    }
    if (width <= 880) await page.locator("#menu").click();
    await page.locator("#query").fill("S3DUET");
    assert.equal(await page.locator("#contents a.hit").first().getAttribute("href"), "#" + slug("s3duet"));
    await page.locator("#query").press("Enter");
    await page.locator("#" + slug("s3duet")).waitFor();
    await audit(page);
  });

  test("searchable guide, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const suffix = lang === "ko" ? "-KO" : "";
    const edition = page.locator("article:visible");
    assert.equal(await edition.getAttribute("id"), "Home" + suffix);
    assert.equal(await page.locator("#download").isVisible(), false);
    assert.equal(await page.locator("#save").isVisible(), false);
    await edition.locator('[data-backup="new"]').press("Enter");
    assert.equal(await edition.locator(".present").isVisible(), true);
    await page.locator("#language").press("Enter");
    await page.waitForURL("**#Home" + (suffix ? "" : "-KO"));
    await page.locator("#Home" + (suffix ? "" : "-KO")).waitFor();
    assert.equal(await edition.locator(".present").isVisible(), true);
    await page.locator("#language").press("Enter");
    await page.waitForURL("**#Home" + suffix);
    await page.locator("#Home" + suffix).waitFor();
    if (width <= 880) await page.locator("#menu").press("Enter");
    await page.fill("#query", "DuetReplicationDegraded");
    const target = page.locator('.hit[href="#Operations' + suffix + '"]');
    assert.equal(await target.isVisible(), true);
    await target.press("Enter");
    await page.waitForURL("**#Operations" + suffix);
    await page.locator("#Operations" + suffix).waitFor();
    assert.equal(await edition.getAttribute("id"), "Operations" + suffix);
    assert.equal(await page.inputValue("#query"), "");
    assert.equal(await page.locator("#read").evaluate((el) => el.inert), false);
    await audit(page);
  });

  test("guide finds symptoms and keeps exact identifiers, " + lang, async (t) => {
    const page = await open(t, "guide.html", lang, width);
    const suffix = lang === "ko" ? "-KO" : "";
    const query = page.locator("#query");
    const hits = page.locator("#contents a.hit");
    if (width <= 880) await page.locator("#menu").press("Enter");
    const cases = [
      ["First-restore", "복원했는데 주문이 없어요", "missing order after restore"],
      ["Same-data", "--same-data", "--same-data"],
      ["Same-data", "같은 DB를 두 번", "same database twice"],
      ["Recovery-decisions", "A가 안 보이는데 B를 열어도 되나요?", "A is unreachable. Can I promote B?"],
      ["Verify-data", "중복 요청", "duplicate requests"],
      ["Pilot", "팀과 10분 동안 테스트해 보기", "ten minute team exercise"],
      ["Troubleshooting", "오프라인 실습 오류 해결", "troubleshooting CLI failure"],
      ["Troubleshooting", "unrecognized arguments: --evidence .", "unrecognized arguments: --evidence ."],
      ["Client-rollout", "다른 버전으로 설치한 뒤 원래대로 돌아가기", "back to previous client version"],
      ["Contributing", "위키 번역 고치려면", "correct a Wiki translation"],
      ["Pilot", "팀원에게 복구 훈련을 맡기면", "first recovery drill with teammates"],
      ["s3duet", "S3에 올린 파일 확인", "verify S3 object contents"],
      ["Pilot", "RPO RTO", "RTO RPO"],
      ["Pilot", "RTO/RPO", "RPO / RTO"],
      ["Contributing", "브랜치 전략", "branch strategy"],
      ["Operations", "node_exporter가 멈추면 경보가 오나요", "missing node_exporter alert"],
      ["Operations", "정상인데 연결이 끊겨요", "healthy but disconnected"],
      ["Operations", "HAProxy 승인", "HAProxy approval"],
      ["Visual-drills", "주문 2번과 3번", "orders 2 and 3"],
      ["Operations", "DuetObservationGap", "DuetObservationGap"],
      ["Pair-roles", "두 서버가 모두 주 서버로 보입니다", "both targets say primary"],
      ["Pair-roles", "DuetPairRoleUnverified", "DuetPairRoleUnverified"],
      ["Pair-roles", "DuetPairRoleReversed", "DuetPairRoleReversed"],
      ["Pair-roles", "DuetPairRoleMismatch", "DuetPairRoleMismatch"],
      ["Role-notices", "DuetPairRoleReview", "DuetPairRoleReview"],
      ["Role-notices", "경보 해제", "Mismatch resolved"],
      ["Role-notices", "118.8", "118.8"],
      ["Operations", "node_textfile_scrape_error", "node_textfile_scrape_error"],
      ["Verify-data", "결제 내역과 영수증 비교", "payment receipts"],
      ["clickduet", "ClickHouse 쿼리 시간 초과", "ClickHouse query timeout"],
      ["Contributing", "한글 오타 수정", "fix a typo"],
      ["sqliteduet", "Litestream이 필요한 경우", "compare Litestream with a snapshot"],
      ["s3duet", "rclone의 복사 동작 비교", "rclone copy if an object already exists"],
      ["ociduet", "Skopeo로 이미지 복사", "Skopeo copy image digest"],
      ["SQLite-stop", "copy.db만 남고 receipt_invalid가 나옵니다", "I see copy.db and receipt_invalid"],
      ["SQLite-stop", "copy.db.duet.json", "copy.db.duet.json"],
      ["SQLite-transfer", "두 계정으로 SQLite 파일 복원", "transfer a SQLite snapshot over SSH"],
      ["valkeyduet", "Valkey 단절 중 저장한 키는 어떻게 되나요", "Valkey after a partition"],
      ["Client-rollout", "업데이트 후 롤백", "rollback an update"],
      ["Switch-output", "전환 결과가 안 보여요", "no output after deploy switch"],
      ["Switch-output", "Switch output failed", "Switch output failed"],
      ["Switch-output", "Broken pipe", "Broken pipe"],
      ["Identify-files", "버전이 같은데 파일이 달라요", "same version but different files"],
      ["Identify-files", "pgduet 0.1.0", "pgduet 0.1.0"],
      ["Identify-files", "--checkouts", "--checkouts"],
      ["Signed-clients", "서명한 파일 두 개", "verify signed client reports"],
      ["Signed-clients", "deploy compare-signed", "deploy compare-signed"],
      ["Client-rollout", "승인한 tar와 두 서버 비교", "compare both servers with the approved tar"],
      ["clickduet", "ClickHouse 319", "319  ClickHouse"],
      ["pgduet", "복제 지연 Postgres", "Postgres replication lag"],
      ["gitduet", "Git 브랜치 삭제", "deleted Git branch"],
      ["Troubleshooting", "tree_different", "tree_different"],
      ["pgduet", "PostgreSQL에 쓴 주문을 B에서 못 읽어요", "PostgreSQL read after write on a standby"],
      ["mariaduet", "MariaDB에서 릴레이 로그에만 남은 주문", "MariaDB relay log applied later"],
      [
        "Recovery-decisions",
        "네트워크가 끊겼을 때 쓰기를 재개해도 돼요?",
        "Is it safe to resume writes during a partition?",
      ],
      ["SQLite-transfer", "SQLite 백업을 다른 서버로 옮기는 법", "Move a SQLite backup to a second host"],
      ["Contributing", "문서 오타 PR은 어느 브랜치로 보내나요", "Where should I send a docs pull request?"],
      ["natsduet", "JetStream 미러가 따라잡아도 빠진 메시지", "JetStream mirror lag zero but messages gone"],
      ["s3duet", "S3의 양쪽 버킷에 같은 키가 있을 때", "Same object key in both S3 buckets"],
    ];
    for (const [article, koQuery, enQuery] of cases) {
      const userText = lang === "ko" ? koQuery.normalize("NFD") : enQuery;
      await query.fill(userText);
      const targets = await hits.evaluateAll((list) => list.map((a) => a.hash));
      assert.equal(targets[0], "#" + article + suffix, userText);
      assert.equal(new Set(targets).size, targets.length);
      assert.ok(targets.every((id) => id.endsWith("-KO") === (lang === "ko")));
      await checkWidth(page);
    }
    const checksumHits = [];
    for (const spelling of ["sha-256", "SHA256", "sha 256"]) {
      await query.fill(spelling);
      assert.match(await hits.first().innerText(), /sha[ -]?256/i);
      checksumHits.push(await hits.evaluateAll((list) => list.map((a) => a.hash).sort()));
    }
    assert.deepEqual(checksumHits[0], checksumHits[1]);
    assert.deepEqual(checksumHits[1], checksumHits[2]);
    for (const code of ["--invalid-option", "v0.1.0-rc.987", "duet_missing_metric", "other/unknown/file"]) {
      await query.fill(code);
      assert.equal(await hits.count(), 0);
    }
    await query.fill(lang === "ko" ? "주문 복원" : "restore order");
    assert.equal(await hits.first().getAttribute("href"), "#First-restore" + suffix);
    const preview = hits.first().locator("small");
    assert.notEqual(await preview.textContent(), await hits.first().locator("strong").textContent());
    await query.fill(lang === "ko" ? "복원은 됐는데 주문이 없다" : "missing order after restore");
    assert.equal(await hits.first().getAttribute("href"), "#First-restore" + suffix);
    const emphasis = await preview.locator("mark").allTextContents();
    for (const term of lang === "ko" ? ["주문", "복원"] : ["order", "restore"]) {
      assert.ok(emphasis.map((text) => text.toLowerCase()).includes(term), term);
    }
    assert.doesNotMatch((await hits.allTextContents()).join("\n"), /43(?:Missing|누락)/i);
    const before = page.url();
    for (const key of ["Enter", "Escape"]) {
      await query.dispatchEvent("keydown", { key, isComposing: true, bubbles: true });
      assert.equal(page.url(), before);
      assert.notEqual(await query.inputValue(), "");
    }
    await query.press("Escape");
    assert.equal(await query.inputValue(), "");
    await query.fill("DuetReplicationDegraded");
    assert.equal(await hits.first().getAttribute("href"), "#Operations" + suffix);
    for (const sample of [
      "PostgreSQL --unknown-mode",
      "7.40.21 MariaDB",
      "no_such_metric Valkey",
      "on my what the when",
      "the after an",
      "두 시 후",
      "which tool zzqxkzz",
      "ClickHouse 9876543210",
      "unknownsignal duplicatexyz",
      "DuetReplicationDegraded_Unk",
      "node_textfile_scrape",
      "node_exporter_bad",
      "DuetObservationGap_Unk",
      "tree_diff missing",
      "this/unknown Git",
    ]) {
      await query.fill(sample);
      assert.equal(await hits.count(), 0, sample);
    }
    for (const code of ["ClickHouse 19", "19 ClickHouse", "ClickHouse 31"]) {
      await query.fill(code);
      assert.ok(
        !(await hits.evaluateAll((nodes) => nodes.map((a) => a.hash))).includes("#clickduet" + suffix),
        code,
      );
    }
    await query.fill("ClickHouse 319 zzyyxx");
    const related = lang === "ko" ? /관련 문서/ : /related article/;
    assert.match(await page.innerText("#found"), related);
    const partial = lang === "ko" ? /^관련 문서 · / : /^Related · /;
    assert.match(await hits.first().locator("strong").innerText(), partial);
    assert.equal(await hits.first().getAttribute("href"), "#clickduet" + suffix);
    await query.fill("ClickHouse 319");
    assert.ok((await hits.first().innerText()).includes("319"));
    assert.doesNotMatch(await page.innerText("#found"), related);
    assert.doesNotMatch(await hits.first().locator("strong").innerText(), partial);
    await query.fill(
      lang === "ko" ? "SQLite integrity_check 결과 ok" : "SQLite backup passed integrity_check",
    );
    assert.equal(await hits.first().getAttribute("href"), "#sqliteduet" + suffix);
    await query.fill("tree_diff");
    assert.equal(await hits.count(), 0);
    await query.fill("DuetReplicationDegraded_UNKNOWN");
    assert.equal(await hits.count(), 0);
    const start = page.url();
    await query.fill("<img src=unrecognized onerror=alert(1)>");
    assert.equal(await hits.count(), 0);
    await query.press("Enter");
    assert.equal(page.url(), start);
    await query.fill(lang === "ko" ? "장애 시 쓰기 전환" : "automatic failover");
    await audit(page);
    await query.press("Enter");
    await page.waitForURL("**#Recovery-decisions" + suffix);
    await page.locator("#Recovery-decisions" + suffix).waitFor();
    assert.equal(await query.inputValue(), "");
    assert.equal(await page.locator("article:visible").getAttribute("id"), "Recovery-decisions" + suffix);
    assert.equal(await page.evaluate(() => document.activeElement.tagName), "H1");
  });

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
        const sql = ["postgres", "mariadb"].includes(engine);
        const check = engine === "postgres" ? "--check-drain" : "--check-xa";
        const pending = page.locator("#prepared");
        assert.equal(await pending.isVisible(), sql && step === 2);
        if (sql && step === 2) {
          assert.equal(await pending.getAttribute("target"), "_blank");
          assert.equal(await pending.getAttribute("rel"), "noopener");
          for (const locale of [lang, lang === "ko" ? "en" : "ko"]) {
            assert.ok((await page.innerText("#context")).includes(check));
            const drill = engine === "postgres" ? "route.html?lang=" + locale + "#prepared-" + locale
                                               : "xa.html?lang=" + locale;
            assert.equal(await pending.getAttribute("href"), drill);
            assert.match(await choices.nth(answer).innerText(), /transactions|미결 거래/);
            await page.click("#language");
          }
          await audit(page);
        } else {
          assert.equal(await pending.getAttribute("href"), null);
        }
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
        if (sql && step === 2) {
          assert.match(await page.innerText("#feedback"), /coordinator|거래 관리자/);
          assert.equal(await pending.isVisible(), true);
        }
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
    const guide = new URL(await replay.getAttribute("#handbook", "href"));
    assert.ok(guide.pathname.endsWith("/guide.html"));
    assert.equal(guide.searchParams.get("lang"), lang);
    const restore = await open(t, "recovery.html", lang, width);
    for (const page of [replay, restore]) {
      const kit = new URL(await page.getAttribute("#kit", "href"));
      const inside = new URL(page.url()).pathname.includes("/docs/");
      assert.equal(kit.protocol, inside ? "file:" : "https:");
      assert.ok(kit.pathname.endsWith(inside ? "/guide.html" : "/download.html"));
      assert.equal(kit.searchParams.get("lang"), lang);
      assert.equal(kit.hash, inside ? "#First-restore" + (lang === "ko" ? "-KO" : "") : "");
    }
    const reports = example("restores.json").drills;
    const runs = example("results.json").runs;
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
      const run = runs.find((item) => item.engine === engine);
      for (const [step, pair] of [["v1", "v1"], ["v2", "v1"], ["v2", "v2"]].entries()) {
        await replay.locator("#steps button").nth(step).click();
        assert.deepEqual(await replay.locator(".node text").allTextContents(), pair);
        const metrics = replay.locator("#metrics");
        const elapsed = run.steps[step].elapsed_ms.toLocaleString("en-US") + " ms";
        const read = metrics.locator("div").filter({hasText: /Observation|관측 시점/});
        assert.equal(await read.locator("dd").innerText(), elapsed);
        assert.doesNotMatch(await metrics.innerText(), /Final verification|복구 후 검증/);
        const final = metrics.locator("div").filter({hasText: /Verification complete|검증 완료 시점/});
        assert.equal(await final.count(), step === 2 ? 1 : 0);
        if (step === 2) {
          assert.equal(await final.locator("dd").innerText(), run.duration_ms.toLocaleString("en-US") + " ms");
        }
      }
      await checkWidth(replay);
      await checkWidth(restore);
    }
  });

  test("the recovery rule and all six field guide links fit at tablet widths, " + lang, async (t) => {
    const page = await open(t, "tools.html", lang, 1024);
    for (const tool of ["couchduet", "sqliteduet", "pgduet"]) {
      await page.locator('button[data-tool="' + tool + '"]').press("Enter");
      for (const width of [801, 1024]) {
        await page.setViewportSize({ width, height: 840 });
        await checkWidth(page);
        const footer = await page.locator("footer").evaluate((el) => {
          const box = el.getBoundingClientRect();
          const links = Array.from(el.querySelectorAll("a"), (a) => a.getBoundingClientRect());
          return {
            policy: el.querySelector("#policy").clientWidth,
            inside: links.filter((r) => r.width && r.left >= box.left - 1 && r.right <= box.right + 1).length,
          };
        });
        assert.equal(footer.inside, 6);
        assert.ok(footer.policy >= 240, tool + " policy collapsed at " + width);
      }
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
      assert.equal(
        await page.getAttribute("#case-link", "href"),
        "cases/" + (lang === "ko" ? "ko/" : "") + tool + ".html",
      );
      assert.equal(
        await page.getAttribute("#handbook", "href"),
        "guide.html?lang=" + lang + "#" + tool + (lang === "ko" ? "-KO" : ""),
      );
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

test("the sticky worksheet result leaves the tool selector reachable", async (t) => {
  const page = await open(t, "pilot.html", "en", 320);
  await page.locator("#clock-mode").click();
  await page.setViewportSize({ width: 320, height: 430 });
  const select = page.locator("#tool");
  await select.evaluate(el => window.scrollBy(0, el.getBoundingClientRect().top - 6));
  assert.ok(await select.evaluate(el => {
    const { x, y, width, height } = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(x + width / 2, y + height / 2));
  }));
  await page.locator("#latest").scrollIntoViewIfNeeded();
  await page.locator("#jump").click();
  assert.equal(await page.evaluate(() => document.activeElement.id), "verdict");
});

for (const [lang, width] of layouts) {
  test("a bounded interruption on the rehearsal sheet, " + lang, async (t) => {
    const page = await open(t, "pilot.html", lang, width);
    const set = (id, val) => page.locator("#" + id).fill(val);
    const state = () => page.getAttribute("#verdict", "data-state");
    const pair = async () => Promise.all(["rpo", "rto"].map(k => page.inputValue("#" + k + "-observed")));
    const mode = page.locator("#clock-mode");
    assert.equal(await mode.count(), 1);
    const start = page.url();
    await set("accepted", "2");
    await set("lost-limit", "0");
    await set("lost-observed", "0");
    await set("rpo-limit", "2");
    await set("rto-limit", "5");
    await set("rto-observed", "42");
    page.once("dialog", d => d.dismiss());
    await mode.click();
    assert.deepEqual(await pair(), ["", "42"]);
    page.once("dialog", d => d.accept());
    await mode.click();
    assert.equal(await mode.getAttribute("aria-expanded"), "true");
    assert.equal(await page.isEditable("#rto-observed"), false);
    for (const yes of await page.locator("#sheet input[value=yes]").all()) await yes.check();

    // The upper outage time is 5.001 seconds. Rounding either timestamp first hides it.
    const stamps = {
      point: "2028-02-29T23:59:58.400Z", earliest: "2028-02-29T23:59:59.500Z",
      latest: "2028-03-01T00:00:00Z", restored: "2028-03-01T00:00:04.501Z",
    };
    const article = readFileSync(resolve(root, "wiki", lang === "ko" ? "Pilot-KO.md" : "Pilot.md"), "utf8");
    const timestamps = [...article.matchAll(/`(20[0-9-]+T[0-9:.]+Z)`/g)].map(m => m[1]);
    assert.deepEqual(timestamps, Object.values(stamps));
    for (const [key, value] of Object.entries(stamps)) await set(key, value);
    assert.deepEqual(await pair(), ["2", "6"]);
    assert.equal(await state(), "hold");
    assert.match(await page.innerText("#summary-lines"), lang === "ko" ? /판단 보류/ : /Uncertain/);
    assert.match(await page.innerText("#summary-lines"), lang === "ko" ? /한도 이내/ : /Within limit/);
    await set("rpo-limit", "1");
    assert.match(await page.innerText("#summary-lines"), lang === "ko" ? /한도 초과/ : /Over limit/);
    await set("rpo-limit", "2");
    assert.match(await page.innerText("#clock-results"), /4\.501.+5\.001/);
    assert.equal(await page.getAttribute("#clock-band", "width") > 0, true);
    await audit(page);
    await page.locator("#resolve").click();
    assert.equal(await page.evaluate(() => document.activeElement.id), "earliest");

    const download = page.waitForEvent("download");
    await page.locator("#save").click();
    const md = readFileSync(await (await download).path(), "utf8");
    for (const output of [md, await page.textContent("#paper")]) {
      assert.match(output, /4\.501.+5\.001/);
      assert.doesNotMatch(output, /2028-|23:59|00:00/);
    }
    await set("restored", "2028-03-01T00:00:04.5Z");
    assert.deepEqual(await pair(), ["2", "5"]);
    assert.equal(await state(), "review");
    await page.locator("#language").click();
    assert.equal(await page.inputValue("#earliest"), stamps.earliest);
    assert.deepEqual(await pair(), ["2", "5"]);
    for (const value of ["2027-02-29T23:59:58Z", "2028-02-29T24:00:00Z", "2028-02-29T23:59:59",
      "2028-02-29T23:59:58.1234Z", "2028-02-29T23:59:58+01:00", "1900-01-01T00:00:00Z",
      "2028-03-01T00:00:01Z", "<b>", stamps.point + "x"]) {
      await set("point", value);
      assert.equal(await state(), "invalid", value);
      assert.deepEqual(await pair(), ["", ""]);
      assert.equal(await page.isVisible("#clock-results"), false);
      assert.doesNotMatch(await page.textContent("#paper"), /5\.001|4\.50|2028-|<b>/);
    }
    await page.locator("#resolve").click();
    assert.equal(await page.evaluate(() => document.activeElement.id), "point");
    await set("point", "");
    assert.equal(await state(), "incomplete");
    for (const key of Object.keys(stamps)) await set(key, stamps.point);
    assert.deepEqual(await pair(), ["0", "0"]);
    assert.equal(await state(), "review");
    assert.equal(await page.getAttribute("#clock-band", "width"), "0");
    await audit(page);

    page.once("dialog", d => d.dismiss());
    await mode.click();
    assert.deepEqual(await pair(), ["0", "0"]);
    page.once("dialog", d => d.accept());
    await mode.click();
    assert.equal(await page.isEditable("#rpo-observed"), true);
    assert.deepEqual(await pair(), ["", ""]);
    assert.equal(await state(), "incomplete");
    assert.equal(await page.inputValue("#accepted"), "2");
    assert.equal(await page.inputValue("#rpo-limit"), "2");
    await mode.click();
    await set("point", stamps.point);
    page.once("dialog", d => d.accept());
    await page.selectOption("#tool", "etcdduet");
    assert.equal(await mode.getAttribute("aria-expanded"), "false");
    assert.equal(await page.inputValue("#accepted"), "");
    assert.equal(page.url(), start);
    await audit(page);
  });
}

for (const [lang, width] of layouts) {
  test("private rehearsal worksheet, " + lang, async (t) => {
    const page = await open(t, "pilot.html", lang, width);
    const form = page.locator("#sheet");
    const verdict = page.locator("#verdict");
    const state = () => verdict.getAttribute("data-state");
    const set = (key, val) => page.locator("#" + key).fill(val);
    assert.equal(await state(), "incomplete");
    assert.equal(await form.locator("input[type=text]").count(), 7);
    assert.equal(await form.locator("fieldset").count(), 8);
    assert.equal(await page.locator("#tool option").count(), 12);
    const initialURL = page.url();
    await page.locator("#resolve").click();
    assert.equal(await page.evaluate(() => document.activeElement.id), "accepted");
    await set("accepted", "999999999");
    await set("lost-limit", "999999999");
    assert.deepEqual(await page.evaluate(() =>
      [...document.querySelectorAll("input[type=text]")]
        .filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.id)
    ), []);
    page.once("dialog", (dialog) => dialog.accept());
    await page.locator("#clear").click();
    for (const tool of ["sqliteduet", "etcdduet", "natsduet"]) {
      await page.selectOption("#tool", tool);
      assert.match(await page.getAttribute("#case", "href"), new RegExp(tool + "\\.html$"));
    }
    await set("accepted", "10");
    for (const item of ["rpo", "rto", "lost"]) {
      for (const role of ["limit", "observed"]) await set(item + "-" + role, "0");
    }
    assert.equal(await state(), "incomplete");
    for (const yes of await form.locator("input[value=yes]").all()) await yes.check();
    assert.equal(await state(), "review");
    assert.equal(await page.isVisible("#resolve"), false);
    await form.locator("input[value=no]").first().check();
    assert.equal(await state(), "hold");
    await form.locator("input[value=yes]").first().check();
    assert.equal(await state(), "review");
    for (const invalid of ["-1", "0.1", "1e2", " 4", "01", "1000000000", "<b>"]) {
      await set("rpo-limit", invalid);
      assert.equal(await state(), "invalid");
    }
    await set("rpo-limit", "600");
    await set("rpo-observed", "601");
    assert.equal(await state(), "hold");
    await set("rpo-observed", "600");
    await set("lost-observed", "11");
    assert.equal(await state(), "invalid");
    await set("lost-observed", "1");
    assert.equal(await state(), "hold");
    assert.equal(page.url(), initialURL);
    await page.locator("#resolve").click();
    assert.equal((await page.evaluate(() => document.activeElement.id)), "lost-observed");
    await page.emulateMedia({ media: "print" });
    assert.equal(await page.locator("#paper table tbody tr").count(), 3);
    assert.equal(await page.locator("#paper li").count(), 8);
    assert.ok((await page.innerText("#paper")).includes(lang === "ko" ? "보류" : "Hold"));
    await page.emulateMedia({ media: "screen" });
    await page.locator("#language").click();
    assert.equal(await page.getAttribute("html", "lang"), lang === "ko" ? "en" : "ko");
    assert.equal(await page.locator("#lost-observed").inputValue(), "1");
    assert.equal(await state(), "hold");
    await audit(page);
    await page.locator("#language").click();
    const downloaded = page.waitForEvent("download");
    await page.locator("#save").click();
    const file = await downloaded;
    assert.equal(file.suggestedFilename(), "duet-natsduet-" + lang + ".md");
    const content = readFileSync(await file.path(), "utf8");
    assert.ok(content.includes("natsduet"));
    assert.ok(content.includes(lang === "ko" ? "보류" : "Hold"));
    assert.ok(content.includes(lang === "ko" ? "승격" : "promot"));
    assert.ok(content.includes("600"));
    assert.doesNotMatch(content, /<b>|1000000000|file:|home\/|Users\//);
    page.once("dialog", (dialog) => dialog.dismiss());
    await page.selectOption("#tool", "pgduet");
    assert.equal(await page.locator("#tool").inputValue(), "natsduet");
    assert.equal(await state(), "hold");
    page.once("dialog", (dialog) => dialog.accept());
    await page.selectOption("#tool", "pgduet");
    assert.equal(await state(), "incomplete");
    assert.equal(await page.locator("#lost-observed").inputValue(), "");
    assert.equal(await form.locator("input[value=yes]:checked").count(), 0);
    await set("accepted", "0");
    assert.equal(await state(), "invalid");
    page.once("dialog", (dialog) => dialog.accept());
    await page.locator("#clear").click();
    assert.equal(await state(), "incomplete");
  });
}

for (const [file, width, height, next, previous] of [
  ["guide.html", 1100, 360, ".caution a", ".start a:last-child"],
  ["pilot.html", 320, 256, "#case", "#tool"],
]) {
  test("Shift+Tab reveals the control below the sticky navigation in " + file, async (t) => {
    for (const lang of ["ko", "en"]) {
      const page = await open(t, file, lang, width);
      await page.setViewportSize({ width, height });
      const control = page.locator(previous + ":visible");
      await page.locator(next + ":visible").focus();
      // Scroll the preceding control just under the sticky bar, as on a short screen.
      await control.evaluate((el) => window.scrollBy(0, el.getBoundingClientRect().top - 6));
      await page.keyboard.press("Shift+Tab");
      const visible = await control.evaluate((el) => {
        const { x, y, width, height } = el.getBoundingClientRect();
        return document.activeElement === el && el.contains(document.elementFromPoint(x + width / 2, y + height / 2));
      });
      assert.ok(visible, lang + " " + previous);
    }
  });
}

test("a delayed layout change does not dismiss a newly opened guide", async (t) => {
  const page = await open(t, "guide.html", "ko", 881);
  const checkLayout = async (width, narrow) => {
    await page.setViewportSize({ width, height: 840 });
    await page.evaluate(async (openMenu) => {
      // The new layout can be visible before the matchMedia change event fires.
      if (openMenu) document.getElementById("menu").click();
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    }, narrow);
    assert.equal(await page.getAttribute("#menu", "aria-expanded"), String(narrow));
    assert.equal(await page.locator("#read").evaluate((el) => el.inert), narrow);
    assert.equal(await page.locator("#query").isVisible(), true);
  };
  for (let i = 0; i < 4; ++i) {
    await checkLayout(880, true);
    await checkLayout(881, false);
  }
});

for (const [lang, width] of layouts) {
  test("Verify the offline ZIP locally with no network or filename disclosure · " + lang, async (t) => {
    const page = await open(t, "download.html", lang, width);
    const notice = page.locator("#s3-notice");
    assert.ok(await notice.isVisible());
    const link = notice.locator("a:visible");
    const saved = "https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints";
    assert.equal(await link.getAttribute("href"), saved + (lang === "ko" ? "-KO" : ""));
    assert.ok((await notice.boundingBox()).y < (await page.locator("#get").boundingBox()).y);
    const approval = page.locator(".routes a");
    assert.equal(await approval.getAttribute("href"), "route.html?lang=" + lang);
    assert.equal((await approval.innerText()).trim(), lang === "ko" ? "주문 2번 따라가기 →" : "Follow order 2 →");
    const control = page.locator("#file");
    const result = page.getByRole("status");
    assert.equal(await page.locator("#get").getAttribute("href"),
      "https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/Duet-offline.zip");
    assert.equal(await result.getAttribute("data-state"), "idle");
    const name = "private-project-name.zip";
    await control.setInputFiles({ name, mimeType: "application/zip", buffer: Buffer.from("test") });
    await page.waitForSelector('[data-state="size"]');
    assert.equal(await control.inputValue(), "");
    assert.ok(!(await page.locator("body").innerText()).includes(name));
    await audit(page);

    // Same length is insufficient. Run the browser's real digest on a synthetic ZIP-sized file.
    await page.evaluate(() => {
      const file = new File([new Uint8Array(10850020)], "Duet-offline.zip");
      const transfer = new DataTransfer();
      transfer.items.add(file);
      const input = document.querySelector("#file");
      input.files = transfer.files;
      input.dispatchEvent(new Event("change"));
    });
    await page.waitForSelector('[data-state="mismatch"]');
    await audit(page);
    await page.locator("#reset").click();
    assert.equal(await result.getAttribute("data-state"), "idle");

    // Simulate a slow reader. A stale completion must never clear a newer error.
    await page.evaluate(() => {
      const file = new File([new Uint8Array(10850020)], "renamed.zip");
      const transfer = new DataTransfer();
      transfer.items.add(file);
      const input = document.querySelector("#file");
      Object.defineProperty(File.prototype, "arrayBuffer", {
        configurable: true, value: () => new Promise((resolve) => {
          window.releaseRead = () => resolve(new ArrayBuffer(10850020));
        }),
      });
      input.files = transfer.files;
      input.dispatchEvent(new Event("change"));
    });
    await page.waitForSelector('[data-state="checking"]');
    await control.setInputFiles({ name, mimeType: "application/zip", buffer: Buffer.from("other") });
    await page.waitForSelector('[data-state="size"]');
    await page.evaluate(async () => {
      window.releaseRead();
      delete File.prototype.arrayBuffer;
      await crypto.subtle.digest("SHA-256", new ArrayBuffer(10850020));
    });
    assert.equal(await result.getAttribute("data-state"), "size");
    await page.locator("#language").click();
    assert.equal(await page.getAttribute("html", "lang"), lang === "ko" ? "en" : "ko");
    assert.equal(await result.getAttribute("data-state"), "size");
    await audit(page);
  });
}

test("Copy only the visible recipe, and select the text if clipboard access is denied", async (t) => {
  const page = await open(t, "download.html", "ko", 375);
  await page.evaluate(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: async (text) => { window.copiedRecipe = text; } },
    });
  });
  const action = page.locator(".commands .copy");
  assert.equal(await action.count(), 1);
  await action.press("Enter");
  const text = await page.evaluate(() => window.copiedRecipe);
  assert.equal(text, "python3 -B duet-lab/duet-lab doctor --evidence . --lang ko &&\npython3 -B duet-lab/duet-lab demo --lang ko");
  await page.locator("#language").click();
  await action.click();
  assert.equal(await page.evaluate(() => window.copiedRecipe), text.replaceAll(" --lang ko", ""));
  await page.locator("summary").click();
  await page.evaluate(() => { navigator.clipboard.writeText = async () => { throw new Error("denied"); }; });
  await page.locator("details .copy").click();
  assert.equal(await page.evaluate(() => window.getSelection().toString()), await page.locator("details code").textContent());
  assert.match(await page.locator("details .feedback").textContent(), /selected/i);
  await audit(page);
});

test("Keep download commands and the expected digest intact on paper", async (t) => {
  const page = await open(t, "download.html", "en", 700);
  await page.locator("summary").click();
  for (const lang of ["en", "ko"]) {
    if (lang === "ko") {
      await page.emulateMedia({ media: "screen" });
      await page.locator("#language").click();
    }
    await page.emulateMedia({ media: "print" });
    for (const width of [720, 680]) {
      await page.setViewportSize({ width, height: 960 });
      const lines = await page.locator(".commands pre:visible, details pre, #sha").evaluateAll(nodes =>
        nodes.map(element => {
          const range = document.createRange();
          range.selectNodeContents(element);
          const rows = new Set(Array.from(range.getClientRects())
            .filter(box => box.width > 0 && box.height > 0)
            .map(box => Math.round(box.top + box.height / 2)));
          return [element.textContent.split("\n").length, rows.size];
        }));
      assert.equal(lines.length, 3);
      for (const [expected, shown] of lines) assert.equal(shown, expected, lang + " at " + width);
      assert.equal(await page.isVisible("#result"), false);
      assert.equal(await page.isVisible("#s3-notice"), true);
      assert.equal(await page.isVisible(".picker-help"), false);
      assert.equal(await page.isVisible(".print-check"), true);
      await checkWidth(page);
    }
  }
});

test("Keep the download and verification instructions usable without JavaScript", async (t) => {
  const page = await browser.newPage({ javaScriptEnabled: false, offline: true, viewport: { width: 320, height: 740 } });
  t.after(() => page.close());
  await page.goto(pathToFileURL(resolve(root, "docs/download.html")).href);
  assert.equal(await page.locator("#get").isVisible(), true);
  assert.equal(await page.locator("#language").isVisible(), false);
  assert.equal(await page.locator("#file").isVisible(), false);
  assert.equal(await page.locator("#result").isVisible(), false);
  assert.equal(await page.locator("#s3-notice").isVisible(), true);
  assert.match(await page.locator("#s3-notice").innerText(), /RC1 and RC2/);
  assert.equal(await page.locator("noscript a[lang=ko]").isVisible(), true);
  assert.match(await page.locator("noscript a[lang=ko]").getAttribute("href"), /release\.ko\.md$/);
  await page.locator("summary").click();
  assert.match(await page.locator("details pre").innerText(), /^gh attestation verify/);
  assert.match(await page.locator("details pre").innerText(), /--bundle duet-build\.sigstore\.json/);
  const proof = page.locator("#proof");
  assert.equal(await proof.isVisible(), true);
  assert.equal(await proof.getAttribute("href"), (await page.locator("#get").getAttribute("href")).replace("Duet-offline.zip", "duet-build.sigstore.json"));
  await checkWidth(page);
});

test("Distinguish equal-length releases by content, even when renamed", async (t) => {
  // Use tiny reviewed inputs to exercise the actual Web Crypto path without a release download.
  const dir = mkdtempSync(resolve(tmpdir(), "duet-release-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const file = resolve(dir, "download.html");
  let html = readFileSync(resolve(root, "docs/download.html"), "utf8");
  const records = JSON.parse(readFileSync(resolve(root, "handbook/download.json"), "utf8"));
  const data = { current: Buffer.from("one"), previous: Buffer.from("two") };
  for (const [key, sample] of Object.entries(data)) {
    const prefix = key === "current" ? "" : "prev-";
    const attr = 'data-' + prefix + 'size="';
    html = html.replace(attr + records[key].bytes + '"', attr + sample.length + '"')
      .replace(records[key].sha256, createHash("sha256").update(sample).digest("hex"));
  }
  writeFileSync(file, html);
  const page = await open(t, file, "en", 360);
  for (const [state, buffer] of [["matched", data.current], ["previous", data.previous], ["mismatch", Buffer.from("ten")]]) {
    await page.locator("#file").setInputFiles({ name: "renamed.zip", mimeType: "application/zip", buffer });
    await page.waitForSelector('#result[data-state="' + state + '"]');
    assert.equal(await page.isVisible("#old-release"), state === "previous");
    for (const locale of ["en", "ko"]) {
      const message = await page.locator("#result").innerText();
      assert.equal(message.includes("s3duet"), state !== "mismatch");
      assert.equal(message.includes("doctor --evidence"), state === "previous");
      if (state !== "mismatch") assert.ok(message.includes(locale === "ko" ? "메타데이터" : "metadata"));
      await checkWidth(page);
      await page.locator("#language").click();
    }
    await audit(page);
  }
  await page.evaluate(() => {
    File.prototype.arrayBuffer = async () => { throw new Error("unreadable"); };
  });
  await page.locator("#file").setInputFiles({ name: "error.zip", mimeType: "application/zip", buffer: data.current });
  await page.waitForSelector('#result[data-state="failed"]');
  assert.equal(await page.isVisible("#old-release"), false);
});

test("Compare both restores against the same four receipts and keep the engine when translating", async (t) => {
  const page = await open(t, "recovery.html", "ko", 320);
  const paired = page.locator("#both");
  assert.equal(await paired.count(), 1);
  await paired.focus();
  await page.keyboard.press("Enter");
  for (const item of example("restores.json").drills) {
    await page.locator("#engines button").nth(engines.indexOf(item.engine)).click();
    const copies = item.restores;
    assert.equal(await paired.getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator(".switch [aria-pressed=true]").count(), 1);
    assert.equal(await page.locator("[data-state=receipt]").count(), 4);
    const marks = await page.locator(".tile:not([data-state=receipt])").evaluateAll(nodes =>
      nodes.map(tile => [tile.textContent.slice(0, 2), tile.dataset.state]),
    );
    assert.deepEqual(marks, copies.flatMap(c => [1, 2, 3, 4].map(i =>
      [String(i).padStart(2, "0"), i <= c.records ? "ok" : "missing"])));
    assert.deepEqual(await page.locator("#sizes tbody tr").evaluateAll(rows =>
      rows.map(r => [...r.cells].map(c => c.textContent))),
      copies.map(c => [String(c.after).padStart(2, "0") + " 직후", c.bytes.toLocaleString("ko"), String(c.records), String(c.missing)]));
    assert.equal((await page.textContent("#reason")).includes("같은 크기"), copies[0].bytes === copies[1].bytes);
    const fixtures = {
      etcd: "event/3", valkey: "event:3", seaweedfs: "/events/3.txt",
      postgres: "events.id = 3", mariadb: "app.events.id = 3", clickhouse: "app.events.id = 3",
    };
    assert.deepEqual(await page.locator("#lookup code").allTextContents(), [fixtures[item.engine], "v3"]);
    assert.equal(await page.isVisible("#details"), false);
    await checkWidth(page);
  }
  await page.locator("#engines button").nth(engines.indexOf("etcd")).click();
  await audit(page);
  await page.click("#language");
  assert.equal(await paired.getAttribute("aria-pressed"), "true");
  assert.equal(await page.textContent("#engines button[aria-pressed=true]"), "etcd");
  assert.match(await page.textContent("#reason"), /same size/);
  assert.deepEqual(await page.locator("#sizes tbody tr td:first-of-type").allTextContents(), ["20,512", "20,512"]);
  await audit(page);
  await page.emulateMedia({ media: "print" });
  assert.equal(await page.isVisible("#sizes"), true);
  assert.equal(await page.isVisible(".switch"), false);
  assert.equal(await page.isVisible("#print-record"), true);
  const record = await page.textContent("#print-record");
  for (const c of example("restores.json").drills.find(d => d.engine === "etcd").restores)
    assert.ok(record.includes(c.sha256));
  await page.emulateMedia({ media: "screen" });
  assert.equal(await page.isVisible("#print-record"), false);
  await page.click("#old");
  assert.equal(await page.locator(".tile").count(), 8);
  assert.equal(await page.isVisible("#sizes"), false);
  assert.equal(await page.isVisible("#details"), true);
  assert.equal(await paired.getAttribute("aria-pressed"), "false");
  await page.click("#fresh");
  assert.equal(await page.textContent("#found"), "4");
  assert.equal(await page.locator("[data-state=missing]").count(), 0);
  await audit(page);
});

for (const [file, name, group, values, field] of [
  ["index.html", "results.json", "runs", "steps", "elapsed_ms"],
  ["recovery.html", "restores.json", "drills", "restores", "restore_ms"],
]) {
  test("all readings without a script, " + file, async t => {
    const data = example(name)[group];
    const expected = data.map(r => r[values].map(sample => sample[field].toLocaleString("en-US")));
    const page = await browser.newPage({
      javaScriptEnabled: false, offline: true, viewport: { width: 320, height: 800 },
    });
    t.after(() => page.close());
    await page.goto(pathToFileURL(resolve(root, "docs", file)).href);
    assert.equal(await page.locator("#readings").isVisible(), true);
    assert.equal(await page.locator("button:visible").count(), 0);
    assert.equal(await page.locator("#read-table tbody tr:visible").count(), data.length);
    for (const lang of ["en", "ko"]) {
      assert.equal(await page.locator('#reading-title [lang="' + lang + '"]').isVisible(), true);
    }
    for (const [i, row] of data.entries()) {
      const cells = page.locator('#read-table tr[data-engine="' + row.engine + '"] td');
      assert.deepEqual(await cells.allTextContents(), expected[i]);
    }
    await checkWidth(page);
    const pdf = await page.pdf({ format: "A4", printBackground: true });
    assert.equal(pdf.includes(Buffer.from("/URI (file:")), false);
  });

  test("a blocked player leaves the readings visible, " + file, async t => {
    // Browsers that enforce script-src still consider scripting enabled.
    const dir = mkdtempSync(resolve(tmpdir(), "duet-policy-"));
    t.after(() => rmSync(dir, { recursive: true, force: true }));
    const source = readFileSync(resolve(root, "docs", file), "utf8");
    const blocked = source.replace(/script-src '[^']+';/, "script-src 'none';");
    assert.notEqual(blocked, source);
    const target = resolve(dir, file);
    writeFileSync(target, blocked);
    const page = await browser.newPage({ offline: true });
    t.after(() => page.close());
    await page.goto(pathToFileURL(target).href);
    assert.equal(await page.locator("#read-table tbody tr:visible").count(), example(name)[group].length);
    assert.equal(await page.locator("button:visible").count(), 0);
    await page.evaluate(axeScript);
    await audit(page);
    await page.emulateMedia({ media: "print" });
    await audit(page);
  });

  test("the readings keep the selected step and restore keyboard focus, " + file, async t => {
    const page = await open(t, file, "ko", 360);
    await page.locator("#engines button").nth(1).click();
    await page.locator(group === "runs" ? "#steps button:last-child" : "#fresh").click();
    const state = () => page.locator('#playback [aria-pressed="true"]').allTextContents();
    const before = await state();
    assert.ok(before.length);
    const openReadings = page.locator("#show-readings");
    assert.equal(await page.locator("#readings").isVisible(), false);
    await openReadings.press("Enter");
    assert.equal(await page.locator("#playback").isVisible(), false);
    assert.equal(await page.locator("#back-to-replay").evaluate(el => el === document.activeElement), true);
    for (const lang of ["ko", "en"]) {
      assert.equal(await page.locator("#reading-title [lang]:visible").getAttribute("lang"), lang);
      await audit(page);
      await page.locator("#language").click();
    }
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("#readings").isVisible(), false);
    assert.equal(await openReadings.evaluate(el => el === document.activeElement), true);
    assert.deepEqual(await state(), before);
    await openReadings.click();
    await page.locator("#back-to-replay").click();
    assert.deepEqual(await state(), before);
  });
}

test("opening all readings pauses the clock before leaving the replay", async t => {
  const page = await open(t, "index.html", "en", 1024);
  await page.clock.install();
  await page.click("#play");
  await page.clock.fastForward(3500);
  assert.equal(await page.textContent("#play-label"), "Pause");
  await page.click("#show-readings");
  await page.clock.fastForward(8000);
  await page.keyboard.press("Escape");
  assert.equal(await page.textContent("#play-label"), "Replay");
  assert.equal(await page.locator("#steps button").nth(1).getAttribute("aria-pressed"), "true");
});
