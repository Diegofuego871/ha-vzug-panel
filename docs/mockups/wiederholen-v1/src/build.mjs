// Zeichnet die Bilder: node docs/mockups/wiederholen-v1/src/build.mjs. Braucht Playwright mit Chromium.
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
const { chromium } = createRequire(import.meta.url)("playwright");
const root = new URL("../../../../", import.meta.url);
const server = createServer((req, res) => {
  const path = new URL(req.url, "http://x").pathname;
  try {
    const body = readFileSync(new URL(path === "/" ? "docs/mockups/wiederholen-v1/src/mock.html" : `.${path}`, root));
    res.writeHead(200, { "Content-Type": path.endsWith(".js") ? "text/javascript" : "text/html" }).end(body);
  } catch { res.writeHead(404).end(); }
}).listen(0, "127.0.0.1", async () => {
  const browser = await chromium.launch();
  for (const v of ["gruppe-a", "gruppe-a-offen", "schritt-b", "routine-c", "bedingung-a"]) {
    for (const phone of [false, true]) {
      const page = await browser.newPage({ viewport: phone ? { width: 390, height: 844 } : { width: 1180, height: 1040 }, deviceScaleFactor: 2 });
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
