// Read the same two receipts, without a live proxy or a network connection.
const assert = require("node:assert/strict");
const { before, after, test } = require("node:test");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");
const url = pathToFileURL(resolve(__dirname, "../../docs/route.html")).href;
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
let browser;
before(async () => {
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
});
after(async () => browser?.close());

async function open(t, width, query, options = {}) {
  const page = await browser.newPage({
    viewport: { width, height: 860 }, offline: true, serviceWorkers: "block", ...options,
  });
  page.setDefaultTimeout(4500);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("request", r => { if (!r.url().startsWith("file:")) errors.push(r.url()); });
  t.after(async () => {
    await page.close();
    assert.deepEqual(errors, []);
  });
  await page.goto(url + query);
  return page;
}

test("The order list and the grant are distinct from the selected route, in both languages", async (t) => {
  const page = await open(t, 320, "?lang=en&step=4", { reducedMotion: "reduce" });
  const article = page.locator("article:visible");
  assert.equal(await article.locator(".stage:visible").getAttribute("id"), "step-en-4");
  for (const width of [320, 393, 860, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const lang of ["ko", "en"]) {
      const before = await article.locator(".stage:visible").getAttribute("data-index");
      await article.locator(".language").click();
      assert.equal(await article.getAttribute("lang"), lang);
      assert.equal(await article.locator(".stage:visible").getAttribute("data-index"), before);
      const heights = [];
      for (let i = 1; i <= 8; i++) {
        await article.locator('[data-step="' + i + '"]').click();
        const stage = article.locator(".stage:visible");
        assert.equal(await stage.getAttribute("id"), "step-" + lang + "-" + i);
        const expected = ["HELD · A", "OPEN · A", "HELD · A", "HELD · A", "HELD · A", "HELD · B", "OPEN · B", "HELD · B"];
        assert.equal(await stage.locator(".mode").textContent(), expected[i - 1]);
        const ids = await stage.locator(".db").evaluateAll(db =>
          db.map(node => Array.from(node.querySelectorAll(".receipt text"), el => Number(el.textContent))),
        );
        const a = i === 3 || i === 7 ? [] : i === 8 ? [1, 2, 3] : i === 1 ? [1] : [1, 2];
        const b = i === 1 ? [1] : i < 7 ? [1, 2] : [1, 2, 3];
        assert.deepEqual(ids, [a, b]);
        const bypass = stage.locator("svg .direct");
        const direct = i === 4 ? "A" : i === 6 ? "B" : null;
        assert.equal(await bypass.count(), direct ? 1 : 0);
        if (direct) {
          assert.equal(await bypass.getAttribute("data-node"), direct);
          assert.match(await bypass.locator("text").textContent(), /롤백|rolled back/i);
          assert.match(await stage.locator("svg.scene title").textContent(), /롤백|rolled back/i);
        }
        const writer = await stage.locator(".db.writer .node").allTextContents();
        assert.deepEqual(writer, [["A"], ["A"], [], ["A"], ["B"], ["B"], ["B"], []][i - 1]);
        const drawnOutside = await stage.locator("svg.scene").evaluate(svg =>
          Array.from(svg.querySelectorAll("text")).filter(el => {
            const box = el.getBoundingClientRect();
            const outer = svg.getBoundingClientRect();
            return box.x < outer.x || box.right > outer.right || box.y < outer.y || box.bottom > outer.bottom;
          }).map(el => el.textContent),
        );
        assert.deepEqual(drawnOutside, []);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
        heights.push((await article.locator(".player").boundingBox()).height);
      }
      assert.ok(Math.max(...heights) - Math.min(...heights) <= 1, "player resizes at " + width + " " + heights);
    }
  }
});

test("Only an explicit play starts the sequence. It pauses on input, stops at eight and respects reduced motion", async (t) => {
  const page = await open(t, 1260, "?lang=ko&step=99", { reducedMotion: "reduce" });
  const article = page.locator("article:visible");
  const step = () => article.locator("[aria-current=step]").getAttribute("data-step");
  const play = article.locator(".play");
  await page.clock.install();
  await page.clock.runFor(6300);
  assert.equal(await step(), "1");
  await play.press("Enter");
  assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
  await page.clock.runFor(6000);
  assert.equal(await step(), "2");
  await page.keyboard.press("ArrowRight");
  await page.clock.runFor(6500);
  assert.equal(await step(), "3");
  await play.press("Enter");
  await page.clock.runFor(35500);
  assert.equal(await step(), "8");
  assert.equal(await play.innerText(), "다시 보기");
  assert.ok(await article.locator(".next").isDisabled());
  await play.press("Enter");
  assert.equal(await step(), "1");
  await play.press("Enter");
  await page.keyboard.press("End");
  assert.equal(await step(), "8");
  await page.keyboard.press("Home");
  assert.equal(await step(), "1");
  await page.emulateMedia({ media: "print" });
  assert.equal(await page.locator(".stage:visible").count(), 8);
  assert.equal(await page.locator(".controls:visible").count(), 0);
});

test("Each stage has a text equivalent, including while printing and with scripts disabled", async (t) => {
  const page = await open(t, 375, "?lang=ko", { javaScriptEnabled: false });
  assert.equal(await page.locator(".stage:visible").count(), 16);
  assert.equal(await page.locator(".controls:visible").count(), 0);
  assert.equal(await page.locator(".stage svg[role=img] title").count(), 16);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 375);
  const active = await open(t, 1280, "?lang=ko&step=4");
  await active.evaluate(axe);
  for (const lang of ["ko", "en"]) {
    assert.equal(await active.locator("html").getAttribute("lang"), lang);
    const steps = active.locator("article:visible .seeker button");
    assert.equal(await steps.count(), 8);
    for (const step of await steps.all()) {
      // Keep the full name when the small layout shows just the two digits.
      assert.equal(await step.getAttribute("aria-label"), (await step.textContent()).trim());
    }
    const violations = await active.evaluate(async () => {
      const result = await axe.run(document, {
        runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] },
      });
      return result.violations.map(({id, nodes}) => [id, nodes.map(n => n.target)]);
    });
    assert.deepEqual(violations, []);
    await active.locator("article:visible .language").click();
  }
});

test("One downloaded file keeps both languages and eight steps, with links back to the public site", async (t) => {
  const { mkdtempSync, rmSync } = require("node:fs");
  const { tmpdir } = require("node:os");
  const site = mkdtempSync(resolve(tmpdir(), "Duet 그림 "));
  t.after(() => rmSync(site, { recursive: true, force: true }));
  const html = readFileSync(resolve(__dirname, "../../docs/route.html"));
  const server = require("node:http").createServer((req, res) => {
    if (req.method !== "GET" || req.url.split("?")[0] !== "/duet-lab/route.html") {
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
    "http://127.0.0.1:" + server.address().port + "/duet-lab/route.html?lang=ko&step=4",
  );
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.locator("article:visible a[download]").press("Enter", { timeout: 2000 }),
  ]);
  const saved = resolve(site, "Duet-PostgreSQL.html");
  assert.equal(download.suggestedFilename(), "Duet-PostgreSQL.html");
  await download.saveAs(saved);
  assert.deepEqual(readFileSync(saved), readFileSync(resolve(__dirname, "../../docs/route.html")));
  await page.context().setOffline(true);
  await page.goto(pathToFileURL(saved).href + "?lang=en&step=4");
  const article = page.locator("article:visible");
  assert.equal(await article.getAttribute("id"), "story-en");
  assert.equal(await article.locator(".stage:visible").getAttribute("id"), "step-en-4");
  assert.equal(await article.locator("a[download]").isVisible(), false);
  await article.locator(".language").click();
  assert.equal(await article.locator(".stage:visible").getAttribute("id"), "step-ko-4");
  assert.equal(new URL(page.url()).pathname, new URL(pathToFileURL(saved)).pathname);
  const links = await article.locator(".brand, .guide, .links a").evaluateAll(as => as.map(a => a.href));
  for (const target of ["index.html?lang=ko", "guide.html?lang=ko", "xa.html?lang=ko", "flow.html?tool=pgduet&lang=ko&step=1"]) {
    assert.ok(links.includes("https://fjvbn2003.github.io/duet-lab/" + target));
  }
  assert.ok(links.every(href => href.startsWith("https://")));
  await article.locator(".jump").click();
  assert.equal(new URL(page.url()).hash, "#record-ko");
  await page.reload();
  assert.equal(await article.locator(".stage:visible").getAttribute("id"), "step-ko-4");
  assert.equal(new URL(page.url()).hash, "#record-ko");
  const bundled = await open(t, 360, "?lang=ko");
  const local = await bundled.locator("article:visible .guide").evaluate(a => a.href);
  assert.equal(local, new URL("guide.html?lang=ko", url).href);
});

test("Read a late commit in a separate trial, with and without page scripts", async t => {
  for (const lang of ["ko", "en"]) {
    for (const javaScriptEnabled of [true, false]) {
      const page = await open(t, 320, "?lang=en#drain-" + lang, { javaScriptEnabled });
      const section = page.locator("#drain-" + lang);
      const summary = section.locator("summary");
      await summary.waitFor({ timeout: 1500 });
      if (javaScriptEnabled) assert.equal(await page.locator("html").getAttribute("lang"), lang);
      await summary.focus();
      await summary.press("Enter");
      const body = section.locator("tbody");
      await body.waitFor();
      assert.deepEqual(await body.locator("tr td:nth-child(3)").allTextContents(), ["1", "1", "0", "1", "0"]);
      const hold = lang === "ko" ? "보류" : "Hold";
      const pass = lang === "ko" ? "통과" : "Pass";
      assert.deepEqual(await body.locator("tr td:last-child").allTextContents(), [hold, hold, pass, hold, pass]);
      assert.equal(await section.locator("table").evaluate(el => el.getBoundingClientRect().right <= 320), true);
      await summary.press("Space");
      assert.equal(await body.isVisible(), false);
      if (javaScriptEnabled) assert.equal(await page.locator(".stage:visible").count(), 1);
    }
  }
});

test("With zero app sessions, compare both coordinator decisions without contacting a server", async t => {
  for (const lang of ["ko", "en"]) {
    for (const javaScriptEnabled of [true, false]) {
      const page = await open(t, 320, "?lang=en#prepared-" + lang, { javaScriptEnabled, reducedMotion: "reduce" });
      const panel = page.locator("#prepared-" + lang);
      const states = panel.getByRole("radio");
      assert.equal(await states.count(), 3);
      if (javaScriptEnabled) assert.equal(await page.locator("html").getAttribute("lang"), lang);
      const scene = panel.locator(".entry:visible");
      for (const [n, branch, ids] of [[0, "pending", "1"], [1, "commit", "12"], [2, "rollback", "1"]]) {
        const pick = states.nth(n);
        if (n) await states.nth(n - 1).press("ArrowRight");
        else await pick.focus();
        assert.equal(await pick.isChecked(), true);
        assert.equal(await scene.getAttribute("data-outcome"), branch);
        assert.deepEqual(await scene.locator(".tickets").evaluateAll(lines => lines.map(el =>
          Array.from(el.children, node => node.textContent.trim()).join(""))), [ids, ids]);
        assert.match(await scene.innerText(), n ? /0\s*·\s*0/ : /1\s*·\s*0/);
        assert.equal(await panel.evaluate(el => el.scrollWidth <= el.clientWidth + 1), true);
        assert.deepEqual(await panel.evaluate(el => el.getAnimations({subtree:true}).map(a=>a.animationName)), []);
      }
      await states.last().press("ArrowLeft");
      assert.equal(await scene.getAttribute("data-outcome"), "commit");
      await page.setViewportSize({width: 1220, height: 920});
      assert.equal(await panel.evaluate(el => el.scrollWidth <= el.clientWidth + 1), true);
    }
  }
});

test("Keep each flag legible and leave space for both cards on a small screen", async t => {
  const page = await open(t, 320, "#prepared-ko");
  for (const lang of ["ko", "en"]) {
    const panel = page.locator("#prepared-" + lang);
    for (const width of [320, 360, 850, 851, 1024, 1280]) {
      await page.setViewportSize({ width, height: 860 });
      for (const code of await panel.locator("code").all()) {
        const lines = await code.evaluate(element => {
          const range = document.createRange();
          range.selectNodeContents(element);
          return new Set(Array.from(range.getClientRects(), box => box.top)).size;
        });
        assert.equal(lines, 1, lang + " at " + width + "px: " + await code.innerText());
      }
      const row = panel.locator(".entry:visible");
      assert.equal(await row.locator(".ledger").evaluateAll(cells => cells.every(cell => {
        const slip = cell.querySelector(".tickets").getBoundingClientRect();
        return slip.right <= cell.getBoundingClientRect().right - 1;
      })), true);
    }
    await page.locator("article:visible .language").click();
  }
});

test("An address sent to the next shift opens the same order after switching languages", async t => {
  const page = await open(t, 390, "?lang=ko&step=5#prepared-ko");
  const article = page.locator("article:visible");
  for (const [choice, lang] of [["commit", "ko"], ["rollback", "en"]]) {
    await article.locator(".view-" + choice + " + label").click();
    const location = new URL(page.url());
    assert.equal(location.searchParams.get("outcome"), choice);
    assert.equal(location.hash, "#prepared-" + lang);
    const copy = await open(t, 390, location.search + location.hash);
    assert.equal(await copy.locator(".pending:visible input:checked").getAttribute("value"), choice);
    await article.locator(".language").click();
    const other = lang === "ko" ? "en" : "ko";
    assert.equal(new URL(page.url()).hash, "#prepared-" + other);
    assert.equal(await article.locator(".entry:visible").getAttribute("data-outcome"), choice);
    assert.equal(await article.locator(".stage:visible").getAttribute("id"), "step-" + other + "-5");
  }
  await article.locator(".next").click();
  assert.equal(new URL(page.url()).searchParams.has("outcome"), false);
  assert.equal(new URL(page.url()).hash, "");
});

test("An unknown outcome never selects either decision", async t => {
  for (const address of ["?outcome=other#prepared-ko", "?outcome=commit&outcome=rollback#prepared-en",
                         "?outcome=rollback#drain-en"]) {
    const page = await open(t, 920, address);
    assert.equal(await page.locator(".entry:visible").getAttribute("data-outcome"), "pending");
    assert.equal(new URL(page.url()).searchParams.has("outcome"), false);
  }
});

test("Print all three readings on demand and keep the regular two-page story intact", async t => {
  for (const lang of ["ko", "en"]) {
    const page = await open(t, 1024, "?lang=" + lang + "&outcome=rollback#prepared-" + lang);
    const panel = page.locator("#prepared-" + lang);
    const button = panel.getByRole("button", { name: /한 장에 인쇄|Print all three/ });
    assert.equal(await button.count(), 1);
    await page.evaluate(() => {
      window.print = () => window.dispatchEvent(new Event("beforeprint"));
    });
    await button.press("Enter");
    await page.emulateMedia({ media: "print" });
    assert.equal(await page.locator(".stage:visible").count(), 0);
    assert.deepEqual(await panel.locator(".entry:visible").evaluateAll(rows =>
      rows.map(row => row.dataset.outcome)), ["pending", "commit", "rollback"]);
    assert.equal(await panel.locator(".paper-label:visible").count(), 3);
    assert.equal(await panel.locator("button:visible").count(), 0);
    await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
    assert.equal(await page.locator(".stage:visible").count(), 8);
    assert.equal(await panel.isVisible(), false);
    await page.emulateMedia({ media: "screen" });
    assert.equal(await panel.locator(".entry:visible").getAttribute("data-outcome"), "rollback");
  }
});
