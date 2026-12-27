// Gemeinsame Hilfen der Panel-Suiten: Browser, Nachbau öffnen, Prüfungen mit PASS/FAIL (wie Alarmageddon und Device Panel).
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

export const PORT = Number(process.env.PANEL_PORT || 8970);
export const outDir = fileURLToPath(new URL("./output/", import.meta.url));
mkdirSync(outDir, { recursive: true });
// Eigener Chromium über CHROMIUM_PATH, sonst der von "npx playwright-core install chromium"
export const launch = (options = {}) => chromium.launch(process.env.CHROMIUM_PATH ? { ...options, executablePath: process.env.CHROMIUM_PATH } : options);

const DESKTOP = { viewport: { width: 1400, height: 950 }, deviceScaleFactor: Number(process.env.PANEL_SCALE || 1) };
const MOBILE = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 };

// Welche Geräte diese Suite prüft (false Desktop, true Telefon): run.mjs startet beide nebeneinander, von Hand läuft beides
export const devices = { desktop: [false], mobile: [true] }[process.env.PANEL_DEVICE] || [false, true];

let failures = 0;
export function check(name, ok, detail = "") {
  if (!ok) failures += 1;
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail ? `: ${detail}` : ""}`);
}
export const done = () => process.exit(failures ? 1 : 0);

export async function open(browser, { mobile = false, lang = "de", theme = "light", data = "devices", routines = 1, admin = 1 } = {}) {
  const ctx = await browser.newContext(mobile ? MOBILE : DESKTOP);
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(`http://127.0.0.1:${PORT}/?lang=${lang}&theme=${theme}&case=${data}&narrow=${mobile ? 1 : 0}&routines=${routines}&admin=${admin}`);
  const frame = page.frameLocator("#panel-frame");
  // Locator von Playwright sehen durch das offene Shadow DOM
  await frame.locator(".vz-content > *").first().waitFor();
  return { ctx, page, frame, errors };
}

// Ragt im sichtbaren Bereich oder im Dialog etwas seitlich hinaus?
export const overflow = (frame) => frame.locator("vzug-panel").evaluate((panel) =>
  [...panel.shadowRoot.querySelectorAll(".vz-content, .vz-db")].filter((el) => el.scrollWidth > el.clientWidth).map((el) => el.className).join());
// Bedienelemente unter 44 px Höhe oder Breite (Schalter haben eine grössere Trefferfläche)
export const tooSmall = (frame) => frame.locator("vzug-panel").evaluate(async (panel) => {
  // Ein Dialog öffnet sich mit 98 % Grösse: erst danach messen
  await Promise.all([...panel.shadowRoot.querySelectorAll(".vz-dlg")].flatMap((el) => el.getAnimations()).map((a) => a.finished));
  return [...panel.shadowRoot.querySelectorAll("button, input, select")].filter((el) => {
    const box = el.getBoundingClientRect();
    return box.width && !el.matches(".vz-tg, .vz-search input, .vz-grip, .vz-cond button") && (box.height < 43.5 || box.width < 43.5);
  }).map((el) => `${el.className || el.textContent}`).join();
});
export const calls = (page, type) => page.evaluate((name) => window.__server.calls.filter((c) => c.type === `vzug_panel/${name}`), type);
