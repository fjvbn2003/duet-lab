// A file: URL hides automatic requests for /favicon.ico. Serve only the built HTML on loopback.
const assert = require("node:assert/strict");
const { readFileSync, readdirSync } = require("node:fs");
const { createServer } = require("node:http");
const { resolve } = require("node:path");
const { test } = require("node:test");
const engines = require("playwright-core");

test("Every published HTML page loads without a secondary network request or a blocked resource", async (t) => {
  const root = resolve(__dirname, "../../docs");
  const responses = new Map();
  for (const dir of ["", "cases/", "cases/ko/"]) {
    for (const entry of readdirSync(resolve(root, dir), { withFileTypes: true })) {
      if (!entry.isFile() || !entry.name.endsWith(".html")) continue;
      responses.set("/duet-lab/" + dir + entry.name, readFileSync(resolve(root, dir, entry.name)));
    }
  }
  assert.ok(responses.has("/duet-lab/receipts.html"));
  assert.ok(responses.has("/duet-lab/shift.html"));
  assert.ok(responses.has("/duet-lab/identify.html"));
  assert.ok(responses.has("/duet-lab/order-43.html"));
  assert.ok(responses.has("/duet-lab/scans.html"));
  assert.ok(responses.has("/duet-lab/xa.html"));
  assert.ok(responses.has("/duet-lab/reply.html"));
  assert.ok(responses.has("/duet-lab/route.html") && responses.has("/duet-lab/cases/ko/index.html"));
  const errors = [];
  const server = createServer((req, res) => {
    const path = req.url.split("?")[0];
    if (req.method !== "GET" || !responses.has(path)) {
      errors.push("Unexpected request for " + path);
      return res.writeHead(404).end();
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }).end(responses.get(path));
  });
  t.after(() => server.close());
  await new Promise((ok, fail) => {
    server.once("error", fail);
    server.listen(0, "127.0.0.1", ok);
  });
  const engine = process.env.DUET_BROWSER || "chromium";
  assert.ok(["chromium", "firefox", "webkit"].includes(engine));
  const options = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  const browser = await engines[engine].launch(
    engine === "chromium" ? { ...options, chromiumSandbox: true, headless: true } : { headless: true },
  );
  t.after(() => browser.close());
  const origin = "http://127.0.0.1:" + server.address().port;
  const page = await browser.newPage({ serviceWorkers: "block", reducedMotion: "reduce" });
  page.setDefaultTimeout(6000);
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", event => {
    if (event.type() === "error") errors.push(page.url() + " " + event.text());
  });
  await page.route("**/*", route => {
    const req = route.request();
    if (req.url().startsWith(origin + "/duet-lab/") && req.isNavigationRequest()) return route.continue();
    // WebKit draws its native video controls using same-origin, in-memory image blobs.
    if (engine === "webkit" && req.resourceType() === "image" &&
        req.url().startsWith("blob:" + origin + "/") && req.frame().url() === origin + "/duet-lab/backup.html") {
      return route.continue();
    }
    errors.push("Unexpected " + req.resourceType() + " request");
    return route.abort();
  });
  for (const path of responses.keys()) {
    const response = await page.goto(origin + path);
    assert.equal(response.status(), 200);
    const icon = await page.locator('link[rel="icon"]').getAttribute("href");
    assert.ok(icon.startsWith("data:image/svg+xml,"), path);
    assert.ok(await page.locator("main").isVisible(), path);
  }
  // The README links to this exact comparison. Reopening it must not reset the engine or view.
  const address = origin + "/duet-lab/recovery.html?engine=etcd&lang=ko&after=both";
  await page.goto(address);
  for (const language of ["ko", "en"]) {
    assert.equal(new URL(page.url()).searchParams.get("lang"), language);
    assert.equal(await page.locator("#both").getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator("#engines button[aria-pressed=true]").textContent(), "etcd");
    assert.equal(await page.locator("#sizes tbody tr").count(), 2);
    await page.locator("#language").click();
    await page.reload();
  }
  for (const [id, expected] of [["fresh", "4"], ["old", "2"], ["both", "both"]]) {
    await page.locator("#" + id).click();
    assert.equal(new URL(page.url()).searchParams.get("after"), expected);
    await page.reload();
    assert.equal(await page.locator("#" + id).getAttribute("aria-pressed"), "true");
  }
  assert.equal(page.url(), address);
  await page.close();
  assert.deepEqual(errors, []);
});
