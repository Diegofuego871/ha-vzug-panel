// Baut mockup.html (eine Datei zum Ausprobieren, auch am Telefon) und zeichnet Bilder und GIFs: node src/build.mjs. Einzelbilder nach $FRAMES.
import { createRequire } from "node:module";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
const { chromium } = createRequire(import.meta.url)("playwright");
const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const wrap = (name, path) => {
  let code = readFileSync(here(path), "utf-8").replaceAll("import.meta.url", '"http://x/"').replace(/import\(`\.\/\$\{name\}\.js\$\{V\}`\)/g, "__mod(name)").replace(/import\(`\.\/([\w-]+)\.js\$\{V\}`\)/g, '__mod("$1")');
  const names = [...code.matchAll(/^export (?:async )?(?:function|const|class) (\w+)/gm)].map((m) => m[1]);
  code = code.replace(/^export /gm, "");
  return `__defs[${JSON.stringify(name)}] = async () => { ${code}\nreturn { ${names.join(", ")} }; };`;
};
const P = "../../../../custom_components/vzug_panel/panel/";
const modules = ["icons", "strings", "styles", "ui", "drum", "tiles", "log"].map((n) => wrap(n, `${P}${n}.js`)).concat(wrap("statistik", "./statistik.js"));
const html = `<!DOCTYPE html><html lang="de-CH"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><title>Mockup Statistik</title><style>
:root{--primary-background-color:#f4f6f9;--card-background-color:#fff;--primary-text-color:#1f2328;--secondary-text-color:#6b7280;--divider-color:rgba(15,23,42,.09);color-scheme:light}
:root.dark{--primary-background-color:#111;--card-background-color:#1c1c1c;--primary-text-color:#e6e6e6;--secondary-text-color:#9ba1a8;--divider-color:rgba(255,255,255,.08);color-scheme:dark}
html,body{margin:0;height:100%;background:var(--primary-background-color);font-family:system-ui,sans-serif}vz-mock{display:block;height:100%}</style></head><body><script type="module">
const __defs = {}, __done = {}; const __mod = (name) => (__done[name] ||= __defs[name]());
${modules.join("\n")}
${readFileSync(here("./mock.js"), "utf-8")}
</script></body></html>`;
writeFileSync(here("../mockup.html"), html);
if (process.env.ONLY === "html") process.exit(0);

const NAMES = { a: "balken-a", b: "verlauf-b", c: "programme-c" };
const browser = await chromium.launch();
const open = async (query, phone) => {
  const page = await browser.newPage(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: phone === "gif" ? 1 : 2 } : { viewport: { width: 1180, height: 900 }, deviceScaleFactor: 2 });
  page.on("pageerror", (e) => console.log(query, e.message));
  await page.goto(`file://${here("../mockup.html")}?${query}`);
  await page.locator("body[data-ready]").waitFor();
  return page;
};
const wait = (page, ms) => page.waitForTimeout(ms);
await Promise.all(Object.entries(NAMES).flatMap(([v, name]) => [
  (async () => {
    for (const phone of [true, false]) {
      const page = await open(`v=${v}&demo&${phone ? "dark" : "light"}`, phone);
      await page.locator('[data-metric="energy"]').click();
      await wait(page, 1300);
      await page.screenshot({ path: here(`../${name}-${phone ? "telefon" : "desktop"}.png`) });
      await page.close();
    }
  })(),
  (async () => {
    if (!process.env.FRAMES) return;
    const dir = `${process.env.FRAMES}/${v}`;
    mkdirSync(dir, { recursive: true });
    const page = await open(`v=${v}&demo&dark`, "gif");
    const cdp = await page.context().newCDPSession(page);
    const frames = [];
    cdp.on("Page.screencastFrame", ({ data, metadata, sessionId }) => { const file = `${dir}/${String(frames.length).padStart(4, "0")}.png`; writeFileSync(file, Buffer.from(data, "base64")); frames.push([file, metadata.timestamp]); cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {}); });
    // Ein Punkt zeigt, wo getippt wird
    const finger = (x, y, on) => page.evaluate(([x, y, on]) => { let f = window.__finger; if (!f) { f = window.__finger = document.createElement("div"); f.style.cssText = "position:fixed;z-index:9;width:44px;height:44px;margin:-22px;border-radius:50%;background:rgba(255,255,255,.35);box-shadow:0 0 0 2px rgba(255,255,255,.55);pointer-events:none;transition:opacity .15s"; } const top = [...window.__root.querySelectorAll("dialog")].at(-1); if (f.parentNode !== top) top.append(f); f.style.left = `${x}px`; f.style.top = `${y}px`; f.style.opacity = on ? 1 : 0; }, [x, y, on]);
    const tap = async (selector) => { const b = await page.locator(selector).last().boundingBox(); const at = [b.x + b.width / 2, b.y + b.height / 2]; await finger(...at, true); await wait(page, 220); await page.mouse.click(...at); await wait(page, 60); await finger(...at, false); };
    await cdp.send("Page.startScreencast", { format: "png", everyNthFrame: 2 });
    await wait(page, 900);
    await tap('[data-metric="energy"]'); await wait(page, 1700);
    const plot = await page.locator(".s-plot").boundingBox(), y = plot.y + 110;
    await page.evaluate(([x, y]) => { window.__p = window.__root.querySelector(".s-plot"); window.__p.setPointerCapture = () => {}; }, [0, 0]);
    const send = (type, x) => page.evaluate(([type, x, y]) => window.__p.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, pointerType: "touch", pointerId: 5 })), [type, x, y]);
    for (let i = 0; i <= 44; i += 1) { const x = plot.x + 30 + ((plot.width - 90) * i) / 44; await finger(x, y, true); await send(i ? "pointermove" : "pointerdown", x); await wait(page, 45); }
    await wait(page, 500); await send("pointerup", 0); await finger(0, 0, false); await wait(page, 500);
    for (const [selector, ms] of [['[data-tab="water"]', 1300], ['[data-tab="90"]', 1500], ['[data-tab="365"]', 1600], ['[data-tab="duration"]', 1500], ['[data-tab="7"]', 1300], ['[data-tab="runs"]', 1600]]) { await tap(selector); await wait(page, ms); }
    await cdp.send("Page.stopScreencast");
    const end = frames.at(-1)[1] + .6;
    writeFileSync(`${dir}/list.txt`, frames.map(([file, at], i) => `file '${file}'\nduration ${((frames[i + 1]?.[1] ?? end) - at).toFixed(4)}`).join("\n"));
    const made = spawnSync("ffmpeg", ["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", `${dir}/list.txt`, "-vf", "fps=20,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", here(`../${name}-telefon.gif`)], { encoding: "utf-8" });
    console.log(name, frames.length, "Bilder", made.stderr);
    await page.close();
  })(),
]));
await browser.close();
