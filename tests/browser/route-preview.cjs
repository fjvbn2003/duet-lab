// Capture the return of A from the actual page. No network or live database.
const assert = require("node:assert/strict");
const { lstatSync, realpathSync, writeFileSync } = require("node:fs");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

async function capture() {
  const dir = resolve(__dirname, "../../docs");
  assert.equal(realpathSync(dir), dir);
  const source = pathToFileURL(resolve(dir, "route.html"));
  const launcher = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  const browser = await chromium.launch({ ...launcher, headless: true, chromiumSandbox: true });
  try {
    const page = await browser.newPage({
      viewport: { width: 1280, height: 960 },
      deviceScaleFactor: 1, reducedMotion: "reduce", offline: true, serviceWorkers: "block",
    });
    for (const lang of ["ko", "en"]) {
      await page.goto(source.href + "?lang=" + lang + "&step=4");
      const article = page.locator("article:visible");
      assert.equal(await article.locator(".stage:visible").getAttribute("id"), "step-" + lang + "-4");
      await article.locator(".deck").evaluate(el => { el.hidden = true; });
      await article.locator(".context").evaluate(el => { el.hidden = true; });
      await page.evaluate(() => document.fonts.ready);
      const clip = { x: 40, y: 84, width: 1200, height: 630 };
      const box = await article.locator(".player").boundingBox();
      assert.ok(box.y + box.height < clip.y + clip.height - 12, "Partial diagram");
      const output = resolve(dir, "route-postgres." + lang + ".png");
      const previous = lstatSync(output, { throwIfNoEntry: false });
      if (previous) assert.ok(previous.isFile() && previous.nlink === 1);
      const image = await page.screenshot({ type: "png", animations: "disabled", clip });
      assert.ok(image.length < 350000);
      writeFileSync(output, image);
    }
  } finally {
    await browser.close();
  }
}

capture().catch(err => { console.error(err); process.exitCode = 1; });
