// Make the short GitHub illustration from the actual offline player.
// node tests/browser/story.cjs NEW_DIRECTORY   (Node 20+, Chrome, FFmpeg)
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { execFileSync } = require("node:child_process");
const { readFileSync, mkdtempSync, mkdirSync, rmSync, writeFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { resolve } = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright-core");

const file = pathToFileURL(resolve(__dirname, "../..", "docs/flow.html"));
const style = `
  body{padding:22px 40px; background:#f8fbff; color:#112c49}
  .mast,.counter,.brand,.caption{display:flex;align-items:center}
  .mast{height:48px;gap:21px;justify-content:space-between}
  .brand{font-size:26px}
  .counter{color:#174bbf;gap:10px;font:bold 21px/1.3 ui-monospace,monospace}
  .counter b{color:#112c49;font:700 21px/1.3 "Avenir Next",sans-serif; margin-right:14px}
  .track{display:flex;gap:7px;margin-block:9px 20px}
  .track span{flex:1;height:6px;background:#d5e3f5}
  .track .played{background:#174bbf}
  h1{font-size:35px;line-height:1.22;text-align:center;max-width:none; margin:0 0 17px}
  .rack{margin:auto;width:702px}
  .caption{align-items:baseline;gap:12px;margin:23px 0 5px;letter-spacing:-.01em}
  h2{font-size:28px;color:#00695b}
  p{font-size:24px;line-height:1.42;letter-spacing:-.01em;text-wrap:balance}
`;
async function draw(player, stage, out, tmp, lang, tool, manifest) {
  const name = lang === "ko" ? tool + ".ko" : tool;
  const lines = ["ffconcat version 1.0"];
  await player.goto(file.href + "?lang=" + lang + "&tool=" + tool);
  for (let step = 1; step <= 4; step++) {
    const scene = await player.evaluate((i) => {
      const article = document.querySelector("article:not([hidden])");
      article.querySelector('[data-scene="' + i + '"]').click();
      function content(selector) {
        return article.querySelector(selector).textContent;
      }
      return {
        fingerprint: article.dataset.story,
        logo: document.querySelector(".brand svg").outerHTML,
        css: document.querySelector("style").textContent,
        title: content("h1"),
        heading: content(".now"),
        text: content(".narration"),
        engine: content(".context strong"),
        svg: article.querySelector(".rack").outerHTML,
      };
    }, step);
    const progress = [1, 2, 3, 4]
      .map((i) => '<span class="' + (i <= step ? "played" : "") + '"></span>')
      .join("");
    await stage.setContent(`<!doctype html><html lang="${lang}"><meta charset="UTF-8"><style>${scene.css}${style}</style>
      <div class="mast"><div class="brand">${scene.logo} Duet Lab</div>
      <div class="counter"><b>${scene.engine}</b>0${step} / 04</div></div>
      <div class="track">${progress}</div><h1></h1>${scene.svg}
      <div class="caption"><h2></h2></div><p></p></html>`);
    const duration = await stage.evaluate(async ({ title, heading, text }) => {
      for (const [selector, value] of [
        ["h1", title],
        ["h2", heading],
        ["p", text],
      ])
        document.querySelector(selector).textContent = value;
      await document.fonts.ready;
      // Fit the longest translated question and explanation without clipping or truncation.
      const h1 = document.querySelector("h1");
      const body = document.querySelector("p");
      for (let size = 34; size >= 25 && h1.clientHeight > 44; size--) h1.style.fontSize = size + "px";
      for (let size = 23; size >= 21 && body.getBoundingClientRect().bottom > innerHeight - 16; size--)
        body.style.fontSize = size + "px";
      if (h1.clientHeight > 44 || h1.scrollWidth > h1.clientWidth || body.scrollWidth > body.clientWidth)
        throw Error("Title or explanation is too wide");
      if (document.querySelector("p").getBoundingClientRect().bottom > innerHeight - 12)
        throw Error("Shorten this frame");
      const motion = document.getAnimations();
      if (motion.length !== 1) throw Error("Expected one transition");
      motion[0].pause();
      return motion[0].effect.getTiming().duration;
    }, scene);
    if (step === 1) manifest[name + ".gif"] = { story: scene.fingerprint };
    const count = Math.ceil(duration / 80);
    for (let i = 0; i <= count; i++) {
      await stage.evaluate((t) => {
        document.getAnimations()[0].currentTime = t;
      }, i * 80);
      const filename = step + "-" + i + ".png";
      await stage.screenshot({ path: resolve(tmp, filename), animations: "allow" });
      lines.push("file " + filename, "duration " + (i === count ? [3.6, 4, 5.2, 6][step - 1] : 0.08));
    }
  }
  writeFileSync(resolve(tmp, "frames.txt"), lines.join("\n") + "\n");
  execFileSync(
    "ffmpeg",
    [
      "-hide_banner",
      "-loglevel",
      "error",
      "-nostdin",
      "-n",
      "-f",
      "concat",
      "-safe",
      "1",
      "-i",
      "frames.txt",
      "-filter_complex",
      "split[frames][colours];[colours]palettegen[pal];[frames][pal]paletteuse=dither=none:diff_mode=rectangle",
      "-fps_mode",
      "vfr",
      "-loop",
      "-1",
      "-final_delay",
      "600",
      resolve(out, name + ".gif"),
    ],
    { cwd: tmp, timeout: 90000 },
  );
  const bytes = readFileSync(resolve(out, name + ".gif"));
  manifest[name + ".gif"].sha256 = createHash("sha256").update(bytes).digest("hex");
}
async function main() {
  assert.equal(process.argv.length, 3, "Pass one new output directory.");
  const out = resolve(process.argv[2]);
  mkdirSync(out, { mode: 0o700 });
  const chrome = process.env.CHROME_BIN ? { executablePath: process.env.CHROME_BIN } : { channel: "chrome" };
  const browser = await chromium.launch({ ...chrome, chromiumSandbox: true, headless: true });
  const manifest = {};
  const tmp = mkdtempSync(resolve(tmpdir(), "duet-frames-"));
  try {
    const context = await browser.newContext({
      serviceWorkers: "block",
      offline: true,
      viewport: { width: 960, height: 600 },
      deviceScaleFactor: 1,
      reducedMotion: "no-preference",
    });
    const player = await context.newPage();
    const stage = await context.newPage();
    await player.goto(file.href);
    const names = await player
      .locator("article[lang=en]")
      .evaluateAll((articles) => articles.map((a) => a.dataset.tool).sort());
    assert.equal(new Set(names).size, 12);
    for (const name of names) {
      assert.match(name, /^[a-z][a-z0-9]*duet$/);
      for (const lang of ["en", "ko"]) {
        console.log(name, lang);
        await draw(player, stage, out, tmp, lang, name, manifest);
      }
    }
    await player.setViewportSize({ width: 1280, height: 640 });
    await player.goto(file.href + "?tool=sqliteduet&lang=en&step=3");
    await player.evaluate(() => document.fonts.ready);
    await player.screenshot({ path: resolve(out, "preview.png") });
    writeFileSync(resolve(out, "animations.json"), JSON.stringify(manifest, null, 2) + "\n");
  } finally {
    await browser.close();
    rmSync(tmp, { recursive: true, force: true });
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
