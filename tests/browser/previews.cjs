// Capture the real page at sharing size. Run only when the case pages change.
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { mkdirSync, readFileSync, realpathSync, writeFileSync, lstatSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

const root = resolve(__dirname, "../..");
const docs = resolve(root, "docs");
const toolNames = Object.keys(JSON.parse(readFileSync(resolve(root, "examples/fieldwork.json"), "utf8")));
const digest = (data) => createHash("sha256").update(data).digest("hex");

function regular(path) {
  const info = lstatSync(path, { throwIfNoEntry: false });
  if (info) assert.ok(info.isFile() && info.nlink === 1, "Expected a regular file at " + path);
}

async function run() {
  const out = resolve(docs, "cases/previews");
  const manifest = resolve(root, "handbook/previews.json");
  const previous = {};
  for (const dir of [docs, resolve(docs, "cases"), resolve(root, "handbook")]) {
    assert.equal(realpathSync(dir), dir);
  }
  regular(manifest);
  if (lstatSync(manifest, { throwIfNoEntry: false })) {
    Object.assign(previous, JSON.parse(readFileSync(manifest, "utf8")));
  }
  mkdirSync(out, { recursive: true });
  assert.equal(realpathSync(out), out);
  const launcher = process.env.CHROME_BIN
    ? { executablePath: process.env.CHROME_BIN }
    : { channel: "chrome" };
  const browser = await chromium.launch({ ...launcher, headless: true, chromiumSandbox: true });
  const records = {};
  try {
    const page = await browser.newPage({
      viewport: { width: 1280, height: 640 },
      deviceScaleFactor: 1,
      offline: true,
      serviceWorkers: "block",
      javaScriptEnabled: false,
      reducedMotion: "reduce",
    });
    const requested = [];
    page.on("request", (req) => requested.push(req.url()));
    for (const lang of ["en", "ko"]) {
      for (const name of ["index", ...toolNames]) {
        assert.ok(/^[a-z][a-z0-9]+$/.test(name));
        const path = resolve(docs, "cases", lang === "ko" ? "ko" : "", name + ".html");
        assert.equal(realpathSync(path), path);
        const meta = readFileSync(path, "utf8").match(
          /<meta name="preview-sha256" content="([0-9a-f]{64})">/,
        );
        assert.ok(meta, "Regenerate the case pages before taking previews");
        const source = meta[1];
        const key = "cases/previews/" + name + "-" + lang + ".png";
        const target = resolve(docs, key);
        regular(target);
        if (
          previous[key]?.cover === source &&
          lstatSync(target, { throwIfNoEntry: false }) &&
          digest(readFileSync(target)) === previous[key].png
        ) {
          records[key] = previous[key];
          continue;
        }
        const url = pathToFileURL(path).href;
        await page.goto(url);
        assert.deepEqual(requested.splice(0), [url]);
        const fits = await page.evaluate(() => {
          document.documentElement.setAttribute("data-preview", "");
          const headline = document.querySelector("h1").getBoundingClientRect();
          const panel = document.querySelector("figure").getBoundingClientRect();
          const lead = document.querySelector(".lead").getBoundingClientRect();
          return (
            headline.right < panel.left &&
            Math.max(panel.bottom, headline.bottom) < 620 &&
            Math.abs(lead.bottom - innerHeight) <= 1 &&
            document.documentElement.scrollWidth <= innerWidth
          );
        });
        assert.ok(fits, "Check preview layout for " + key);
        const png = await page.screenshot({ type: "png", animations: "disabled" });
        assert.ok(png.length < 512000);
        records[key] = { cover: source, png: digest(png) };
        writeFileSync(target, png);
        console.log("Updated", key);
      }
    }
    const json = JSON.stringify(records, null, 2) + "\n";
    writeFileSync(manifest, json);
    console.log(Object.keys(records).length, "previews match their pages.");
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
