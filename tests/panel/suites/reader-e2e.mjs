// Benutzer ohne Administratorrechte: dieselben Kacheln, dazu das Protokoll, sonst nichts zum Bedienen.
import { check, devices, done, launch, open, outDir, overflow } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const theme = mobile ? "dark" : "light";
  const [p, admin] = [await open(browser, { mobile, theme, admin: 0 }), await open(browser, { mobile, theme })];
  const text = ({ frame }) => frame.locator(".vz-tile").evaluateAll((all) => all.map((el) => [".vz-tl h3", ".vz-state", ".vz-big", ".vz-info", ".vz-notice"].map((part) => el.querySelector(part)?.innerText).join("|")).join("\n"));
  // Beide Seiten rechnen ihr Ende ab dem Öffnen: ohne gleiche Daten scheitert der Vergleich, wenn dazwischen die Minute wechselt
  const same = await admin.page.evaluate(() => window.__server.devices.map(({ id, start, end, finished, last_finished }) => ({ id, start, end, finished, last_finished })));
  for (const { page } of [p, admin]) await page.evaluate((all) => { for (const x of all) Object.assign(window.__server.devices.find((d) => d.id === x.id), x); window.__publish(); }, same);
  const [mine, theirs] = [await text(p), await text(admin)];
  check(`${where}: dieselben Kacheln wie ein Administrator`, mine === theirs && mine.length > 50, `${mine} ≠ ${theirs}`);
  const tiles = await p.frame.locator(".vz-tile").count();
  const buttons = (await p.frame.locator("vzug-panel").evaluate((el) => [...el.shadowRoot.querySelectorAll("button, a")].filter((b) => b.getClientRects().length).map((b) => b.getAttribute("aria-label") || b.textContent)));
  check(`${where}: zu bedienen gibt es nur das Protokoll`, buttons.length === tiles + (mobile ? 1 : 0) && buttons.filter((b) => /Protokoll/.test(b)).length === tiles, buttons.join("|"));
  check(`${where}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
  await p.page.screenshot({ path: `${outDir}reader-${mobile ? "mobile" : "desktop"}.png` });

  await p.frame.getByRole("button", { name: /Protokoll/ }).first().click();
  const dlg = p.frame.locator(".vz-dlg");
  await dlg.locator(".vz-log tbody tr").first().waitFor();
  check(`${where}: Protokoll offen, mit Summen und Läufen`, (await dlg.locator(".vz-sums > button").count()) > 1);
  await dlg.getByRole("button", { name: "Schliessen" }).last().click();
  check(`${where}: ausser dem Protokoll wurde nichts gerufen`, (await p.page.evaluate(() => [...new Set(window.__server.calls.map((c) => c.type))].join())) === "vzug_panel/log");

  // Rechte ändern sich, während das Panel offen ist
  const gears = () => p.frame.locator(".vz-tile").first().locator(".vz-ib").count();
  const before = await gears();
  await p.page.evaluate(() => { window.__server.admin = true; window.__publish(); });
  check(`${where}: neue Rechte wirken sofort`, before === 1 && (await gears()) > 1 && (await p.frame.locator(".vz-routines").isVisible()));
  await p.page.evaluate(() => { window.__server.admin = false; window.__publish(); });
  check(`${where}: entzogene auch`, (await gears()) === 1 && !(await p.frame.locator(".vz-routines").isVisible()));
  check(`${where}: keine Fehler in der Konsole`, !p.errors.length, p.errors.join(" | "));

  const none = await open(browser, { mobile, admin: 0, data: "none" });
  check(`${where}: ohne Gerät kein Knopf zum Hinzufügen`, (await none.frame.locator(".vz-empty").textContent()).includes("Administrator") && (await none.frame.locator(".vz-empty a").count()) === 0);
  for (const x of [p, admin, none]) await x.ctx.close();
}
await browser.close();
done();
