// Zeichnet die Bilder: node docs/mockups/meldung-v1/src/build.mjs <Pfad zu @mdi/js/commonjs/mdi.js>. Braucht Playwright mit Chromium.
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const mdi = require(process.argv[2]);
const names = ["microwave", "toaster-oven", "pot-steam", "fridge", "coffee-maker", "fan", "tshirt-crew", "hanger", "basket", "iron", "shoe-sneaker", "water", "spray-bottle", "silverware-fork-knife", "glass-wine", "snowflake", "history"];
const icons = JSON.stringify(Object.fromEntries(names.map((name) => [name, mdi[`mdi${name.split("-").map((x) => x[0].toUpperCase() + x.slice(1)).join("")}`]])));
const root = new URL("../../../../", import.meta.url);
const server = createServer((req, res) => {
  const path = new URL(req.url, "http://x").pathname;
  if (path === "/icons.json") return res.writeHead(200, { "Content-Type": "application/json" }).end(icons);
  try {
    res.writeHead(200, { "Content-Type": path.endsWith(".js") ? "text/javascript" : "text/html" }).end(readFileSync(new URL(path === "/" ? "docs/mockups/meldung-v1/src/mock.html" : `.${path}`, root)));
  } catch { res.writeHead(404).end(); }
}).listen(0, "127.0.0.1", async () => {
  const browser = await chromium.launch();
  for (const v of ["kachel-a", "kachel-b", "symbol-a", "symbol-b", "protokoll-a", "protokoll-b", "zeit-a", "einstellung-a", "einstellung-a0", "einstellung-b", "meldung-a", "meldung-b"]) {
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
