// Zeichnet die Mockups: node docs/mockups/live-v4/src/build.mjs
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const { chromium } = createRequire(import.meta.url)("playwright");
const here = new URL("./", import.meta.url);
const browser = await chromium.launch();
for (const [name, width] of [["desktop", 900], ["telefon", 390]]) {
  const page = await browser.newPage({ viewport: { width, height: 500 }, deviceScaleFactor: 2 });
  await page.goto(new URL("mock.html", here).href);
  await page.screenshot({ path: fileURLToPath(new URL(`../varianten-${name}.png`, here)), fullPage: true });
}
await browser.close();
