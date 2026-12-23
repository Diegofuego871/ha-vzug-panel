// Baut mockup.html (eine Datei zum Ausprobieren, auch am Telefon) und zeichnet die Bilder: node src/build.mjs
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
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
const modules = ["icons", "strings", "styles", "ui", "drum", "tiles", "order"].map((n) => wrap(n, `${P}${n}.js`));
const html = `<!DOCTYPE html><html lang="de-CH"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><title>Mockup Inhalt der Meldung</title><style>
:root{--primary-background-color:#f4f6f9;--card-background-color:#fff;--primary-text-color:#1f2328;--secondary-text-color:#6b7280;--divider-color:rgba(15,23,42,.09);color-scheme:light}
:root.dark{--primary-background-color:#111;--card-background-color:#1c1c1c;--primary-text-color:#e6e6e6;--secondary-text-color:#9ba1a8;--divider-color:rgba(255,255,255,.08);color-scheme:dark}
html,body{margin:0;height:100%;background:var(--primary-background-color);font-family:system-ui,sans-serif}vz-mock{display:block;height:100%}</style></head><body><script type="module">
const __defs = {}, __done = {}; const __mod = (name) => (__done[name] ||= __defs[name]());
${modules.join("\n")}
${readFileSync(here("./mock.js"), "utf-8")}
</script></body></html>`;
writeFileSync(here("../mockup.html"), html);
if (process.env.ONLY === "html") process.exit(0);

const browser = await chromium.launch();
const shots = [["schritt", "demo"], ["textfeld-a", "demo&open&v=a"], ["liste-b", "demo&open&v=b"], ["schalter-c", "demo&open&v=c"]];
await Promise.all(shots.flatMap(([name, query]) => [true, false].map(async (phone) => {
  const page = await browser.newPage(phone ? { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : { viewport: { width: 1180, height: 900 }, deviceScaleFactor: 2 });
  page.on("pageerror", (e) => console.log(name, e.message));
  await page.goto(`file://${here("../mockup.html")}?shot&${query}&${phone ? "dark" : "light"}`);
  await page.locator("body[data-ready]").waitFor();
  if (name === "textfeld-a") await page.locator('.b-tok[data-k="others"]').click();
  await page.waitForTimeout(500);
  await page.screenshot({ path: here(`../${name}-${phone ? "telefon" : "desktop"}.png`) });
  await page.close();
})));
await browser.close();
