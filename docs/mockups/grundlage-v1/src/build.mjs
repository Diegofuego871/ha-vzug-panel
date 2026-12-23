// Baut index.html (eine Datei, ohne Netz) und die Bilder: node build.mjs <Pfad zu @mdi/js/commonjs/mdi.js> [bilder]
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
const require = createRequire(import.meta.url), here = new URL(".", import.meta.url), out = new URL("../", here);
const mdi = require(process.argv[2]);
const names = { cog: "Cog", flow: "Sitemap", sync: "Sync", clock: "ClockOutline", leaf: "Leaf", bell: "Bell", hanger: "Hanger", power: "Power", phone: "Cellphone", group: "AccountGroup", repeat: "Repeat", moon: "WeatherNight", cell: "CellphoneText", palette: "Palette", check: "Check", close: "Close", pause: "Pause", drag: "DragVertical", play: "Play", pen: "Pencil", trash: "TrashCanOutline", speaker: "Speaker", bulb: "LightbulbOutline", timer: "TimerOutline", washer: "WashingMachine", home: "Home", plus: "Plus", arrow: "ArrowRight" };
const icons = Object.fromEntries(Object.entries(names).map(([k, v]) => { if (!mdi["mdi" + v]) throw new Error(v); return [k, mdi["mdi" + v]]; }));
const read = (f) => readFileSync(new URL(f, here), "utf8");
writeFileSync(new URL("index.html", out), `<!DOCTYPE html><html lang="de-CH"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mockups V-ZUG Panel</title><style>${read("style.css")}</style></head><body><div id="app"></div><script>const ICONS=${JSON.stringify(icons)};\n${read("app.js")}</script></body></html>`);
if (process.argv[3]) {
  const { chromium } = require("playwright");
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1680, height: 1040 }, deviceScaleFactor: 2 });
  p.on("pageerror", (e) => { console.error("FEHLER", e.message); process.exitCode = 1; });
  for (const [t, vs] of Object.entries({ kacheln: "abc", einstellungen: "ab", routinen: "ab", meldungen: "ab" })) for (const v of vs) {
    await p.goto(new URL("index.html", out).href + `?t=${t}&v=${v}`); await p.waitForTimeout(900);
    const over = await p.$$eval(".frame .scroll, .frame .db", (e) => e.filter((x) => x.scrollWidth > x.clientWidth + 1).length);
    if (over) console.log("breiter als der Rahmen:", t, v, over);
    await p.screenshot({ path: new URL(`${t}-${v}.png`, out).pathname, fullPage: true });
  }
  await b.close();
}
