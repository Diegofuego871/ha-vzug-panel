// Rendert icon.svg und logo.svg als PNG nach custom_components/vzug_panel/brand/: node docs/brand/make_brand.mjs <Montserrat 700 als .woff2>
// Braucht Playwright mit Chromium. Die Schrift (SIL OFL) liegt im npm-Paket @fontsource/montserrat und ist nicht Teil des Repositorys.
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const { chromium } = createRequire(import.meta.url)("playwright");
const font = readFileSync(process.argv[2]).toString("base64");
const browser = await chromium.launch();
for (const [name, width, height] of [["icon", 256, 256], ["logo", 256, 295]]) {
  for (const scale of [1, 2]) {
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
    const svg = readFileSync(new URL(`${name}.svg`, import.meta.url), "utf8");
    await page.setContent(`<style>@font-face{font-family:Montserrat;font-weight:700;src:url(data:font/woff2;base64,${font})}body{margin:0}body>svg{display:block;width:${width}px;height:${height}px}</style>${svg}`);
    await page.evaluate(() => document.fonts.load("700 100px Montserrat"));
    await page.screenshot({ path: new URL(`../../custom_components/vzug_panel/brand/${name}${scale === 2 ? "@2x" : ""}.png`, import.meta.url).pathname, omitBackground: true });
    await page.close();
  }
}
await browser.close();
