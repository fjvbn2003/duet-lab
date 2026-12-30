// No network, DB credentials or server processes. Exercise both the saved and printed records.
const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");
const url = pathToFileURL(resolve(__dirname, "../../docs/xa.html")).href;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const outcomes = { pending: ["1", "1"], rollback: ["1", "0"], commit: ["1,2", "0"] };
let browser;
before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
});
after(async () => browser.close());

async function open(t, query, options = {}) {
  const page = await browser.newPage({
    viewport: { width: 320, height: 780 }, offline: true, serviceWorkers: "block",
    reducedMotion: "reduce", ...options,
  });
  page.setDefaultTimeout(6000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("request", r => { if (![url, new URL("route.html", url).href].includes(r.url().split(/[?#]/)[0])) errors.push(r.url()); });
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(url + query);
  return page;
}

async function check(page, lang, decision) {
  const article = page.locator("article:visible");
  assert.equal(await article.getAttribute("lang"), lang);
  assert.equal(await page.locator("html").getAttribute("lang"), lang);
  const pressed = article.locator('[aria-pressed="true"]');
  assert.equal(await pressed.getAttribute("data-outcome"), decision);
  const frame = article.locator("[data-step]:visible");
  assert.equal(await frame.getAttribute("id"), await pressed.getAttribute("aria-controls"));
  const rows = await frame.locator("tbody tr").evaluateAll(rows => rows.map(tr => [
    tr.querySelector("th").textContent,
    Array.from(tr.querySelectorAll(".slips b"), ticket => ticket.textContent).join(","),
    tr.querySelector(".waiting").textContent.replace("건", ""),
  ]));
  assert.deepEqual(rows, ["A", "B"].map(side => [side, ...outcomes[decision]]));
  const next = new URL(await article.locator(".pg").getAttribute("href"), url);
  assert.equal(next.hash, "#prepared-" + lang);
  assert.equal(next.searchParams.get("outcome") || "pending", decision);
  assert.deepEqual(await article.locator(".pair tbody td").allTextContents(), ["1", "1", "1", "0"]);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
}

test("The two trials end with the same count but different orders, with or without motion", async (t) => {
  const page = await open(t, "?lang=ko&outcome=commit&outcome=rollback");
  await check(page, "ko", "pending");
  for (const width of [320, 390, 880, 881, 1280]) {
    await page.setViewportSize({ width, height: 850 });
    for (const lang of ["ko", "en"]) {
      const article = page.locator("article:visible");
      for (const state of ["pending", "commit", "rollback"]) {
        const button = article.locator('[data-outcome="' + state + '"]');
        await button.press("Enter");
        await check(page, lang, state);
        assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
        assert.equal(await button.evaluate(b => b === document.activeElement), true);
      }
      await article.locator(".language").click();
      await check(page, lang === "ko" ? "en" : "ko", "rollback");
    }
  }
  await page.reload();
  await check(page, "ko", "rollback");
  await page.goto(url + "?lang=en&outcome=invalid");
  await check(page, "en", "pending");
});

test("Motion follows a deliberate choice. Jumping between experiments never animates a reversal", async (t) => {
  const page = await open(t, "?lang=en", { reducedMotion: "no-preference" });
  assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
  const click = (step) => page.locator('article:visible [data-outcome="' + step + '"]').evaluate(b => {
    b.click();
    return document.getAnimations().map(a => a.effect.target.className);
  });
  assert.deepEqual(await click("commit"), ["ticket kept", "ticket kept"]);
  assert.deepEqual(await click("rollback"), []);
  assert.deepEqual(await click("pending"), []);
  assert.equal((await click("rollback")).length, 1);
  await check(page, "en", "rollback");
});

test("Keep the readings, source times and disclosures accessible across translations", async (t) => {
  const page = await open(t, "?lang=ko&outcome=commit");
  await page.evaluate(axe);
  await check(page, "ko", "commit");
  const article = page.locator("article:visible");
  for (const summary of await article.locator("summary").all()) await summary.click();
  for (const lang of ["ko", "en"]) {
    await check(page, lang, "commit");
    assert.equal(await article.locator("details[open]").count(), 2);
    assert.match(await article.locator("details code").textContent(), /local_xa_pending, peer_xa_pending/);
    const times = await article.locator("time").evaluateAll(nodes => nodes.map(n => n.dateTime));
    assert.equal(times.length, 6);
    assert.equal(times.every((t, i) => !i || Date.parse(t) > Date.parse(times[i - 1])), true);
    assert.deepEqual(await page.evaluate(async () => (await axe.run()).violations.map(v => v.id)), []);
    await article.locator(".language").press("Enter");
  }
  await page.emulateMedia({ media: "print" });
  assert.equal(await page.locator(".ledger:visible").count(), 3);
  assert.equal(await page.locator("button:visible").count(), 0);
  await page.emulateMedia({ media: "screen" });
  await check(page, "ko", "commit");
});

test("With scripting disabled, all six tables and their explanations are available", async (t) => {
  const page = await open(t, "?lang=ko", { javaScriptEnabled: false });
  assert.equal(await page.locator(".ledger:visible").count(), 6);
  assert.equal(await page.locator(".result:visible").count(), 6);
  assert.equal(await page.locator("button:visible").count(), 0);
  assert.equal(await page.locator("td[data-orders='1,2']:visible").count(), 4);
});

test("Compare the same decision on PostgreSQL from the ZIP, then return to MariaDB", async t => {
  const page = await open(t, "?lang=ko&outcome=commit");
  await page.locator("article:visible .pg").click();
  assert.equal(await page.locator("#choice-ko-commit").isChecked(), true);
  await page.locator('label[for="choice-ko-rollback"]').click();
  await page.locator("article:visible .xa").click();
  await check(page, "ko", "rollback");
});

test("Share a choice and download the whole bilingual file without a server dependency", async t => {
  const { mkdtempSync, rmSync } = require("node:fs");
  const site = mkdtempSync(resolve(require("node:os").tmpdir(), "Order 2 주문 "));
  t.after(() => rmSync(site, { recursive: true, force: true }));
  const html = readFileSync(resolve(__dirname, "../../docs/xa.html"));
  const server = require("node:http").createServer((req, res) => {
    if (req.method !== "GET" || req.url.split("?")[0] !== "/duet-lab/xa.html") {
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
  const page = await browser.newPage({ serviceWorkers: "block", locale: "ko-KR" });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  page.setDefaultTimeout(5000);
  const base = "http://127.0.0.1:" + server.address().port + "/duet-lab/xa.html";
  await page.goto(base + "?lang=ko");
  const article = page.locator("article:visible");
  await article.locator('[data-outcome="commit"]').click();
  assert.equal(page.url(), base + "?lang=ko&outcome=commit");
  await page.reload();
  await check(page, "ko", "commit");
  // Copy the comparison link, then move back one scene and share that one.
  await page.goto(base + "?lang=ko&outcome=commit&scene=6");
  const film = page.locator("dialog[open]");
  assert.equal(await film.locator("input").inputValue(), "28");
  assert.equal(await film.locator("[data-play]").innerText(), "재생");
  await film.locator("[data-prev]").press("Enter");
  assert.equal(page.url(), base + "?lang=ko&outcome=commit&scene=5");
  await page.reload();
  assert.equal(await film.locator("input").inputValue(), "22");
  assert.equal(await film.locator("[data-play]").innerText(), "재생");
  await page.keyboard.press("Escape");
  await film.waitFor({ state: "hidden" });
  assert.equal(page.url(), base + "?lang=ko&outcome=commit");
  await check(page, "ko", "commit");

  const [download] = await Promise.all([
    page.waitForEvent("download"), article.locator("[download]").press("Enter"),
  ]);
  const saved = resolve(site, "Duet-MariaDB.html");
  assert.equal(download.suggestedFilename(), "Duet-MariaDB.html");
  await download.saveAs(saved);
  assert.deepEqual(readFileSync(saved), html);
  await page.context().setOffline(true);
  await page.goto(pathToFileURL(saved).href);
  await check(page, "ko", "pending");
  assert.equal(await article.locator("[download]").isVisible(), false);
  await article.locator(".language").click();
  await article.locator('[data-outcome="rollback"]').click();
  await page.reload();
  await check(page, "en", "rollback");
  assert.equal(await article.locator(".pg").evaluate(a => a.href),
    "https://fjvbn2003.github.io/duet-lab/route.html?lang=en&outcome=rollback#prepared-en");
  const links = await article.locator("a:not(.language):not([download])").evaluateAll(list => list.map(a => a.href));
  assert.ok(links.every(link => link.startsWith("https://")));
});

test("Open a scene paused. Keep the reading underneath it and the elapsed time across languages", async t => {
  const page = await open(t, "?lang=ko&outcome=rollback&scene=4");
  const film = page.locator("dialog[open]");
  const current = film.locator("[data-scene]:visible");
  const slider = film.locator("input[type=range]");
  assert.equal(await film.count(), 1);
  assert.equal(await film.getAttribute("lang"), "ko");
  assert.equal(await current.getAttribute("data-scene"), "4");
  assert.equal(await slider.inputValue(), "17");
  assert.equal(await film.locator("[data-play]").textContent(), "재생");
  assert.match(await current.innerText(), /두 번째/);
  await slider.press("ArrowRight");
  assert.equal(await slider.inputValue(), "18");
  await film.locator("[data-translate]").press("Enter");
  assert.equal(await film.getAttribute("lang"), "en");
  assert.equal(await slider.inputValue(), "18");
  assert.equal(await current.getAttribute("data-scene"), "4");
  assert.equal(await film.locator("[data-play]").textContent(), "Play");
  assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
  await film.locator("[data-next]").press("Enter");
  assert.equal(await current.getAttribute("data-scene"), "5");
  assert.equal(await slider.inputValue(), "22");
  await page.reload();
  assert.equal(await current.getAttribute("data-scene"), "5");
  await page.keyboard.press("Escape");
  assert.equal(await film.count(), 0);
  await check(page, "en", "rollback");
  assert.equal(await page.evaluate(() => document.activeElement.matches(".watch")), true);
});

test("Both lists come from the two trials. A new order needs a separate run", async t => {
  const page = await open(t, "?lang=en");
  const film = page.locator("dialog[open]");
  const view = film.locator("[data-scene]:visible");
  const raw = JSON.parse(readFileSync(resolve(__dirname, "../../handbook/xa.json"), "utf8"));
  const [first, second] = raw.trials;
  await page.setViewportSize({ width: 320, height: 568 });
  const answers = [[first.pending], [first.pending], [first.settled],
    [second.pending], [second.settled], [first.settled, second.settled]];
  await page.evaluate(axe);
  assert.equal(await page.locator(".watch:visible").count(), 1);
  await page.locator(".watch:visible").press("Enter");
  const play = film.locator("[data-play]");
  const anchor = await play.boundingBox();
  for (const [i, readings] of answers.entries()) {
    if (i) await film.locator("[data-next]").press("Enter");
    assert.equal(await view.getAttribute("data-scene"), String(i + 1));
    assert.equal(await film.locator("[data-play]").textContent(), "Play");
    const rows = view.locator("table tbody tr");
    assert.equal(await rows.count(), 2);
    for (const [k, node] of ["A", "B"].entries()) {
      const row = rows.nth(k);
      assert.equal(await row.locator("th").innerText(), node);
      assert.equal(await row.locator("[data-orders]").count(), readings.length);
      for (const [j, sample] of readings.entries()) {
        const cell = row.locator("[data-orders]").nth(j);
        assert.equal(await cell.getAttribute("data-orders"), sample.orders[node].join(","));
        assert.deepEqual(await cell.locator(".ticket b").allInnerTexts(), sample.orders[node].map(String));
        if (readings.length === 1) {
          assert.equal(await row.locator("[data-count]").getAttribute("data-count"), String(sample.prepared[node]));
        } else {
          assert.equal(sample.prepared[node], 0);
          assert.equal(await view.locator("thead time").nth(j).getAttribute("datetime"), sample.observed_at);
        }
      }
    }
    if (i === 0 || i === 5) {
      const errors = await page.evaluate(async () => (await axe.run()).violations.map(v => v.id));
      assert.deepEqual(errors, []);
    }
    const button = await play.boundingBox();
    assert.ok(button.y + button.height <= 568 && Math.abs(button.y - anchor.y) < 1);
    assert.ok(await film.evaluate(d => d.scrollWidth <= d.clientWidth + 1 && d.scrollHeight <= d.clientHeight + 1));
  }
  await film.locator("[data-prev]").press("Enter");
  assert.equal(await view.getAttribute("data-scene"), "5");
  await film.locator("[data-close]").press("Enter");
  await check(page, "en", "pending");
});

test("The film stops at 36 seconds. Pausing the clock, closing or printing never changes an order", async t => {
  const page = await open(t, "?lang=en&scene=1&outcome=commit");
  const film = page.locator("dialog[open]");
  const play = film.locator("[data-play]");
  const elapsed = () => film.locator("input[type=range]").inputValue();
  const scene = () => film.locator("[data-scene]:visible").getAttribute("data-scene");
  assert.equal(await film.count(), 1);
  await page.clock.install({time: new Date("2030-01-01T12:00:00Z")});
  await page.clock.pauseAt(new Date("2030-01-01T12:00:05Z"));
  await play.press("Enter");
  await page.clock.runFor(6100);
  assert.equal(await scene(), "2");
  await play.press("Enter");
  await page.clock.runFor(30000);
  assert.equal(await elapsed(), "6");
  await play.press("Enter");
  for (const [seconds, n] of [[6, 3], [5, 4], [5, 5], [6, 6], [8, 6]]) {
    await page.clock.runFor(seconds * 1000);
    assert.equal(await scene(), String(n));
  }
  assert.equal(await elapsed(), "36");
  assert.equal(await play.innerText(), "Replay");
  await play.press("Enter");
  assert.equal(await scene(), "1");
  await page.evaluate(() => dispatchEvent(new Event("beforeprint")));
  assert.equal(await play.innerText(), "Play");
  await page.clock.runFor(40000);
  assert.equal(await elapsed(), "0");
  await page.keyboard.press("Escape");
  await check(page, "en", "commit");
  for (const suffix of ["&scene=0", "&scene=7", "&scene=1&scene=2", "&scene=3.5"]) {
    await page.goto(url + "?lang=en" + suffix);
    assert.equal(await film.count(), 0);
  }
});
