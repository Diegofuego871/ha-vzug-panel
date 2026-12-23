// Gemeinsame Hilfen der Panel-Suiten: Browser, Nachbau öffnen, Prüfungen mit PASS/FAIL (wie Alarmageddon und Device Panel).
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

export const PORT = Number(process.env.PANEL_PORT || 8970);
export const outDir = fileURLToPath(new URL("./output/", import.meta.url));
mkdirSync(outDir, { recursive: true });
// Eigener Chromium über CHROMIUM_PATH, sonst der von "npx playwright-core install chromium"
export const launch = () => chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});

const DESKTOP = { viewport: { width: 1400, height: 950 } };
const MOBILE = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 };

let failures = 0;
export function check(name, ok, detail = "") {
  if (!ok) failures += 1;
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail ? `: ${detail}` : ""}`);
}
export const done = () => process.exit(failures ? 1 : 0);

export async function open(browser, { mobile = false, lang = "de", theme = "light", data = "devices" } = {}) {
  const ctx = await browser.newContext(mobile ? MOBILE : DESKTOP);
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(`http://127.0.0.1:${PORT}/?lang=${lang}&theme=${theme}&case=${data}&narrow=${mobile ? 1 : 0}`);
  const frame = page.frameLocator("#panel-frame");
  // Locator von Playwright sehen durch das offene Shadow DOM
  await frame.locator(".vz-content > *").first().waitFor();
  return { ctx, page, frame, errors };
}
