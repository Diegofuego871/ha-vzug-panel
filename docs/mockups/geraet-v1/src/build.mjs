// Zeichnet die Bilder: node docs/mockups/geraet-v1/src/build.mjs <Pfad zu @mdi/js/commonjs/mdi.js>. Braucht Playwright mit Chromium.
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const mdi = require(process.argv[2]);
const icons = JSON.stringify({ tune: mdi.mdiTune, order: mdi.mdiCursorMove, lock: mdi.mdiLockOutline, tone: mdi.mdiVolumeHigh, image: mdi.mdiImageOutline, bright: mdi.mdiBrightness6, eye: mdi.mdiEyeOutline });
const root = new URL("../../../../", import.meta.url);
const server = createServer((req, res) => {
  const path = new URL(req.url, "http://x").pathname;
  if (path === "/icons.json") return res.writeHead(200, { "Content-Type": "application/json" }).end(icons);
  try {
    res.writeHead(200, { "Content-Type": path.endsWith(".js") ? "text/javascript" : "text/html" }).end(readFileSync(new URL(path === "/" ? "docs/mockups/geraet-v1/src/mock.html" : `.${path}`, root)));
  } catch { res.writeHead(404).end(); }
}).listen(0, "127.0.0.1", async () => {
  const browser = await chromium.launch();
  for (const v of ["ordnen-a0", "ordnen-a", "ordnen-b", "geraet-a", "geraet-b"]) {
    for (const phone of [false, true]) {
      const page = await browser.newPage({ viewport: phone ? { width: 390, height: 844 } : { width: 1180, height: 760 }, deviceScaleFactor: 2 });
      page.on("pageerror", (e) => console.log(v, e.message));
      await page.goto(`http://127.0.0.1:${server.address().port}/?v=${v}${phone ? "&dark" : ""}`);
      await page.locator("body[data-ready]").waitFor();
      await page.waitForTimeout(400);
      await page.screenshot({ path: new URL(`../${v}-${phone ? "telefon" : "desktop"}.png`, import.meta.url).pathname });
      await page.close();
    }
  }
  await browser.close();
  server.close();
});
