// Zeichnet die Entwürfe mit dem echten Panel: das Protokoll auf dem Telefon, nur die Zeile eines Laufs ist geändert. node docs/mockups/ausgeraeumt-v1/src/build.mjs
import { fileURLToPath } from "node:url";
import { launch, open, PORT } from "../../../../tests/panel/lib.mjs";
import { startServer } from "../../../../tests/panel/server.mjs";

const out = fileURLToPath(new URL("../", import.meta.url));
const CSS = {
  "zeile-a": `.vz-log tr { grid-template: "p e w" auto "f d d" auto "x x x" auto / minmax(0, 1fr) auto auto !important; } .vz-log td.vz-c-emptied { display: block !important; grid-area: x; text-align: left; white-space: normal; font-size: 13px; }`,
  "rechts-b": `.vz-log tr { grid-template: "p e w" auto "f x x" auto / minmax(0, 1fr) auto auto !important; } .vz-log td.vz-c-duration { display: none; } .vz-log td.vz-c-emptied { display: block !important; grid-area: x; font-size: 13px; }`,
  "marke-c": `.vz-log tr { grid-template: "p e w" auto "f d x" auto / minmax(0, 1fr) auto auto !important; } .vz-log td.vz-c-emptied { display: inline-flex !important; align-items: center; gap: 4px; grid-area: x; font-size: 13px; }`,
};
const server = await startServer(PORT);
const browser = await launch();
for (const [name, css] of Object.entries(CSS)) {
  const p = await open(browser, { mobile: true, theme: "dark" });
  await p.page.evaluate(() => {
    const at = (m) => new Date(Date.now() + m * 6e4).toISOString();
    const run = (end, minutes, energy, water, after, sign, program = "40°C Buntwäsche") => ({ id: String(end), start: minutes ? at(end - minutes) : null, finished: at(end), emptied: after === null ? null : at(end + after), emptied_by: sign, program, energy, water, result: "done" });
    window.__server.log.d1 = [run(-9000, null, "0.7", "88", null, null), run(-7300, 84, "0.6", "89", 125, "dryer"), run(-7000, 22, "0.1", "38", 12, "off", "Sprint 20"), run(-1600, 86, "0.6", "99", 6, "next"), run(-1500, 82, "0.7", "85", 14, "tap")];
  });
  await p.frame.locator('.vz-tile [title="Protokoll"]').first().click();
  await p.frame.locator("tbody tr").first().waitFor();
  await p.frame.locator(".vz-dlg").first().evaluate((el, [style, variant]) => {
    const sheet = document.createElement("style"); sheet.textContent = style; el.getRootNode().append(sheet);
    for (const row of el.querySelectorAll("tbody tr")) {
      const cell = row.querySelector(".vz-c-emptied"), took = row.querySelector(".vz-c-duration").textContent, after = cell.textContent;
      if (variant === "zeile-a") cell.textContent = after === "–" ? "" : `Ausgeräumt nach ${after}${/^\d/.test(after) ? "" : ` · ${cell.title.replace("Erkannt: ", "")}`}`;
      if (variant === "rechts-b") cell.textContent = after === "–" ? `Dauer ${took}` : `Dauer ${took} · ausgeräumt nach ${after}`;
      if (variant === "marke-c") { cell.innerHTML = after === "–" ? "" : `<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor"><path d="M21 7 9 19l-5.5-5.5 1.41-1.41L9 16.17 19.59 5.59z"/></svg>`; cell.append(after === "–" ? "" : after); }
    }
    el.querySelector(".vz-db").scrollTop = 0;
  }, [css, name]);
  await p.page.waitForTimeout(350);
  await p.page.screenshot({ path: `${out}${name}-telefon.png` });
  await p.ctx.close();
}
await browser.close();
server.close();
process.exit(0);
