// A checked option and a visible keyboard focus indicator are separate signals.
// WebKit can move focus with an arrow key without matching :focus-visible.
const assert = require("node:assert/strict");
const { resolve } = require("node:path");
const { after, before, test } = require("node:test");
const { pathToFileURL } = require("node:url");
const playwright = require("playwright-core");

const engine = process.env.DUET_FOCUS_BROWSER || "chromium";
let browser;
before(async () => {
  assert.ok(["chromium", "webkit", "firefox"].includes(engine));
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  browser = await playwright[engine].launch(engine === "chromium" ? { ...chrome, chromiumSandbox: true } : {});
});
after(async () => browser?.close());

async function checkFocus(radio, name) {
  const state = await radio.evaluate((input) => {
    // The scans page wraps the input and a visible span in one label.
    const indicator = input.nextElementSibling;
    const style = getComputedStyle(indicator);
    return {
      checked: input.checked,
      focused: document.activeElement === input,
      visible: indicator.getBoundingClientRect().width > 1 && style.visibility === "visible",
      outlined: !["none", "hidden"].includes(style.outlineStyle) && parseFloat(style.outlineWidth) >= 2,
    };
  });
  assert.deepEqual(state, { checked: true, focused: true, visible: true, outlined: true }, name);
}

for (const lang of ["ko", "en"]) {
  const suffix = lang === "ko" ? "-KO" : "";
  const cases = lang === "ko" ? "cases/ko/" : "cases/";
  const pages = [
    ["guide", "Operations" + suffix, ["roles-" + lang, "notice-" + lang]],
    ["guide", "SQLite-transfer" + suffix, ["stop-" + lang]],
    ["guide", "Client-rollout" + suffix, ["signed-" + lang]],
    ["route", "prepared-" + lang, ["outcome-" + lang]],
    [cases + "pgduet", "", ["clock-key", "coverage"]],
    [cases + "etcdduet", "", ["space-step"]],
    [cases + "gitduet", "", ["record-step"]],
    [cases + "s3duet", "", ["record-step"]],
    [cases + "valkeyduet", "", ["record-step"]],
    ["scans", "", ["condition-" + lang]],
  ];
  for (const [file, hash, groups] of pages) {
    test("radio focus follows the arrow keys in " + [lang, file, hash].filter(Boolean).join(" "), async (t) => {
      const page = await browser.newPage({
        offline: true, serviceWorkers: "block", reducedMotion: "reduce",
        viewport: { width: lang === "ko" ? 320 : 1080, height: 840 },
      });
      t.after(() => page.close());
      page.setDefaultTimeout(6000);
      const url = pathToFileURL(resolve(__dirname, "../../docs", file + ".html"));
      url.searchParams.set("lang", lang);
      url.hash = hash;
      await page.goto(url.href);
      for (const name of groups) {
        const radios = page.locator('input[type=radio][name="' + name + '"]');
        const count = await radios.count();
        assert.ok(count > 1, name);
        // Some browsers focus the radio after a pointer click without matching :focus-visible.
        const choice = 'input[name="' + name + '"]:checked';
        await page.locator(choice + " + :is(label, span)").click();
        const current = page.locator(choice);
        if (await current.evaluate((input) => input === document.activeElement)) {
          await checkFocus(current, name + " after a click");
        }
        await radios.first().focus();
        for (let i = 1; i < count; i++) {
          await page.keyboard.press("ArrowRight");
          await checkFocus(radios.nth(i), name + " option " + (i + 1));
        }
        await page.keyboard.press("ArrowLeft");
        await checkFocus(radios.nth(count - 2), name + " moving back");
      }
    });
  }
}
