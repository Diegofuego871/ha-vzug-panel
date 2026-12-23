// Protokoll: Summen, Filter, Suche, Sortierung, unbekannte Werte, neuer Lauf bei offenem Fenster.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const dlg = p.frame.locator(".vz-dlg").first();
  const show = (n) => p.frame.locator(".vz-tile").nth(n).locator('[title="Protokoll"]').click();
  const rows = () => dlg.locator("tbody .vz-c-program").allTextContents().then((all) => all.map((x) => x.slice(0, 9)).join());
  const sums = () => dlg.locator(".vz-sums b").allTextContents().then((all) => all.join());
  const pick = (label, value) => dlg.locator(`select[aria-label="${label}"]`).selectOption(value);
  await show(0);
  await dlg.waitFor();
  check(`${where}: nur dieses Gerät`, (await calls(p.page, "log"))[0].device_id === "d1");
  check(`${where}: neueste zuerst, 30 Tage`, (await rows()) === "40 °C Bun,40 °C Bun,Sprint 20,60 °C <b>,40 °C Bun", await rows());
  check(`${where}: Name des Programms nie als HTML`, (await dlg.locator("tbody b").count()) === 0);
  // "<0.1" ist eine Obergrenze; Abgebrochenes und Unbekanntes zählt nicht zur Dauer
  check(`${where}: Summen`, (await sums()) === "5,≤ 2,1 kWh,335 l,1:25 Std.", await sums());
  check(`${where}: Unbekanntes bleibt leer`, (await dlg.locator("tbody tr").nth(3).locator(".vz-c-duration").textContent()) === "–");
  check(`${where}: Abbruch ist erkennbar`, (await dlg.locator(".vz-aborted").allTextContents()).join() === " · Abgebrochen");
  check(`${where}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
  check(`${where}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
  await p.page.waitForTimeout(350);
  await p.page.screenshot({ path: `${outDir}log-${mobile ? "mobile" : "desktop"}.png` });

  if (mobile) await pick("Sortieren", "energy:desc");
  else await dlg.locator('[data-sort="energy"]').click();
  check(`${where}: nach Strom, Unbekanntes zuletzt`, (await dlg.locator("tbody .vz-c-energy").allTextContents()).join() === "1,1 kWh,0,5 kWh,0,4 kWh,<0,1 kWh,–");
  if (!mobile) {
    await dlg.locator('[data-sort="energy"]').click();
    check(`${where}: zweiter Klick dreht um, Unbekanntes bleibt zuletzt`, (await dlg.locator("tbody .vz-c-energy").allTextContents()).join() === "<0,1 kWh,0,4 kWh,0,5 kWh,1,1 kWh,–" && (await dlg.locator('[aria-sort="ascending"]').textContent()) === "Strom");
  }
  await pick("Zeitraum", "365");
  check(`${where}: ganzes Jahr`, (await dlg.locator("tbody tr").count()) === 6);
  await pick("Programm", "40 °C Buntwäsche");
  await pick("Ergebnis", "done");
  check(`${where}: Filter wirken zusammen, Summen auch`, (await dlg.locator("tbody tr").count()) === 2 && (await sums()) === "2,0,9 kWh,201 l,1:56 Std.", await sums());
  await pick("Programm", "");
  await dlg.locator('input[type="search"]').fill("koch 95");
  check(`${where}: Suche nach Wörtern`, (await rows()) === "95 °C Koc", await rows());
  await dlg.locator('input[type="search"]').fill("gibt es nicht");
  check(`${where}: Fenster zeigt Gerät, Farbe und Ort`, (await dlg.evaluate((el) => [el.classList.contains("vz-hue"), el.querySelector(".vz-where").textContent].join())).startsWith("true,Protokoll · "));
  check(`${where}: keine Treffer`, (await dlg.locator(".vz-empty h2").textContent()) === "Keine Treffer");
  await dlg.locator('input[type="search"]').fill("");

  // Ein Lauf endet, während das Fenster offen ist
  await p.page.evaluate(`(() => { const s = window.__server; s.log.d1.push({ id: "neu", start: null, finished: new Date().toISOString(), emptied: null, program: "Ganz neu", energy: null, water: null, result: "done" }); s.devices.find((d) => d.id === "d1").phase = "done"; window.__publish(); })()`);
  await dlg.getByText("Ganz neu").first().waitFor({ state: "attached" });
  check(`${where}: neuer Lauf kommt dazu, der Filter bleibt`, (await dlg.locator("tbody tr").count()) === 6 && (await dlg.locator('select[aria-label="Zeitraum"]').inputValue()) === "365");
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });

  await show(1);
  await dlg.waitFor();
  check(`${where}: Tumbler ohne Wasser`, !(await dlg.locator(".vz-c-water").first().isVisible()) && (await sums()) === "1,0,9 kWh,1:35 Std.", await sums());
  await dlg.locator(".vz-df button").click();
  await dlg.waitFor({ state: "detached" });
  await show(2);
  check(`${where}: leeres Protokoll erklärt sich`, (await dlg.locator(".vz-empty h2").textContent()) === "Noch keine Einträge" && !(await dlg.locator(".vz-filter").isVisible()));
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  await p.page.evaluate('window.__server.fail.log = "unknown_device"');
  await show(0);
  await p.frame.getByText("Dieses Gerät gibt es nicht mehr").waitFor();
  check(`${where}: Fehler beim Laden öffnet kein Fenster`, !(await dlg.count()));
  const errors = p.errors.filter(Boolean);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join("; "));
  await p.ctx.close();
}
await browser.close();
done();
