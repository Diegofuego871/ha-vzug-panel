// Zeichnet die Entwürfe mit dem echten Panel: öffnet das Fenster eines Geräts und legt nur die geänderten Stile darüber.
import { fileURLToPath } from "node:url";
import { launch, open, PORT } from "../../../../tests/panel/lib.mjs";
import { startServer } from "../../../../tests/panel/server.mjs";

const out = fileURLToPath(new URL("../", import.meta.url));
const SIZE = `
  @media (min-width: 701px) { .vz-dlg:not(.vz-small) { width: min(1080px, calc(100vw - 40px)); height: min(840px, calc(100dvh - 40px)); } }
  .vz-dh .m-sym { flex: none; width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; background: var(--c); color: #fff; }
  .vz-dh .m-tx { flex: 1; min-width: 0; } .vz-dh .m-where { color: var(--vz-muted); font-size: 13px; }`;
const VARIANTS = {
  "kopf-a": `.vz-dlg { --t: color-mix(in srgb, var(--c) 20%, var(--vz-card)); }
    .vz-dh { background: linear-gradient(100deg, var(--t), color-mix(in srgb, var(--c) 7%, var(--vz-card)) 80%); border-bottom: 1px solid color-mix(in srgb, var(--c) 30%, var(--vz-line)); padding-bottom: 14px; }
    .vz-db { --vz-dt: 12px !important; }`,
  "ganz-b": `.vz-dlg { --vz-bg: color-mix(in srgb, var(--c) 9%, var(--vz-card)); background: var(--vz-bg); border: 1px solid color-mix(in srgb, var(--c) 40%, var(--vz-line)); }
    .vz-tabs { background: var(--vz-bg); } .vz-seg { background: color-mix(in srgb, var(--c) 14%, var(--vz-card)); }`,
  "band-c": `.vz-dh { background: var(--c); color: #fff; padding-bottom: 14px; } .vz-dh .m-sym { background: rgba(255,255,255,.22); } .vz-dh .m-where { color: #fff; }
    .vz-dh .vz-ib { color: #fff; background: rgba(255,255,255,.18); } .vz-db { --vz-dt: 12px !important; }`,
};

const server = await startServer(PORT);
const browser = await launch();
async function shot(name, css, mobile, device, color) {
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  await p.page.evaluate(([id, c]) => { window.__server.devices.find((d) => d.id === id).options.color = c; window.__publish(); }, [device, color]);
  const tile = p.frame.locator(".vz-tile").filter({ hasText: "Tumbler" });
  await tile.locator('[aria-label*="Einstellungen"]').first().click();
  const dlg = p.frame.locator("dialog[open]");
  await dlg.waitFor();
  if (css !== null) {
    await dlg.evaluate((el, [style, c]) => {
      const root = el.getRootNode();
      const sheet = document.createElement("style");
      sheet.textContent = style;
      root.append(sheet);
      el.style.setProperty("--c", c);
      const sym = document.createElement("span");
      sym.className = "m-sym";
      sym.append(root.querySelectorAll(".vz-symbig svg")[0].cloneNode(true));
      sym.firstChild.setAttribute("width", 24); sym.firstChild.setAttribute("height", 24);
      const title = el.querySelector(".vz-dh .vz-name");
      const box = document.createElement("div");
      box.className = "m-tx";
      const where = document.createElement("div");
      where.className = "m-where";
      where.textContent = "Einstellungen · Waschküche";
      title.before(sym, box);
      box.append(title, where);
    }, [SIZE + css, color]);
  }
  await p.page.waitForTimeout(400);
  await p.page.screenshot({ path: `${out}${name}-${mobile ? "telefon" : "desktop"}.png` });
  await p.ctx.close();
}
await shot("heute", null, false, "d2", "#2563eb");
for (const [name, css] of Object.entries(VARIANTS)) for (const mobile of [false, true]) await shot(name, css, mobile, "d2", "#2563eb");
await browser.close();
server.close();
process.exit(0);
