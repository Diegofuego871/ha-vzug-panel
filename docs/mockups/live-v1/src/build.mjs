// Zeichnet die Varianten der Live-Aktivität in den Massen der iPhone-App 2026.12 (HALockScreenView.swift): node build.mjs
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
const { chromium } = createRequire(import.meta.url)("playwright");
const drum = '<path d="M14.8 11.2a4 4 0 0 1 0 5.6 4 4 0 0 1-5.6 0zM7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2m0 2v2h2V4zm3 0v2h2V4zm2 4a6 6 0 1 0 0 12 6 6 0 0 0 0-12"/>';
const card = (name, left, right, color) => `<div class="card"><div class="row"><i style="--c:${color}"><svg viewBox="0 0 24 24">${drum}</svg></i><div class="tx"><b>${name}</b><span>${left}</span></div><strong>${right}</strong></div><div class="bar"><u style="background:${color}"></u></div></div>`;
const phone = (title, tumbler, washer) => `<section><h2>${title}</h2><div class="phone">${card(tumbler[0], "1:27:14", tumbler[1], "#4169e1")}${card(washer[0], "1:11:14", washer[1], "#43a08d")}</div></section>`;
const html = `<style>
body{margin:0;padding:24px;background:#d8dade;font-family:Inter,system-ui,sans-serif;display:grid;grid-template-columns:repeat(2,402px);gap:24px;width:828px}
h2{margin:0 0 10px;font-size:17px;color:#16181c} .phone{padding:22px 15px;border-radius:28px;background:linear-gradient(140deg,#3b4a57,#5b4a55 55%,#2f3a33);display:grid;gap:8px}
.card{width:372px;box-sizing:border-box;padding:16px;border-radius:26px;background:#0006;border:.5px solid #fff5;color:#fff;display:grid;gap:12px}
.row{display:flex;gap:12px;align-items:flex-start} i{flex:none;width:48px;height:48px;box-sizing:border-box;border-radius:12px;background:color-mix(in srgb,var(--c) 20%,transparent);border:1px solid color-mix(in srgb,var(--c) 45%,transparent);display:grid;place-items:center} svg{width:28px;fill:var(--c)}
.tx{flex:1;min-width:0;display:grid;gap:4px} b,.tx span{font-size:20px;line-height:24px;font-weight:600;letter-spacing:-.02em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis} .tx span{font-weight:500;color:#ffffff99;font-variant-numeric:tabular-nums;letter-spacing:0}
strong{flex:none;font-size:17px;line-height:22px;font-weight:600;letter-spacing:-.02em;white-space:nowrap} .bar{height:10px;border-radius:5px;background:#ffffff1f} u{display:block;width:15%;height:10px;border-radius:5px}
</style>${phone("Heute", ["Tumbler", "15%"], ["Waschmaschine", "15%"])}${phone("A: Endzeit statt Prozent", ["Tumbler", "ca. 16:12"], ["Waschmaschine", "ca. 15:56"])}${phone("B: Prozent und Endzeit", ["Tumbler", "15% · 16:12"], ["Waschmaschine", "15% · 15:56"])}${phone("C: Endzeit hinter dem Namen", ["Tumbler (Ende ca. 16:12)", "15%"], ["Waschmaschine (Ende ca. 15:56)", "15%"])}`;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 876, height: 400 }, deviceScaleFactor: 2 });
await page.setContent(html);
await page.screenshot({ path: fileURLToPath(new URL("../live-telefon.png", import.meta.url)), fullPage: true });
await browser.close();
