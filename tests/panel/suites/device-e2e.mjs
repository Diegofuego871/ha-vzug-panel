// Fenster "Gerät": zeigt und bedient die Entitäten von Home Assistant; Fehler, Rückfragen, Nachführen.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const dlg = p.frame.locator(".vz-dlg").first();
  const row = (id) => dlg.locator(`[data-entity="${id}"]`);
  const services = () => calls(p.page, "service");
  await p.frame.locator('[aria-label="Tumbler: Gerät"]').click();
  await dlg.waitFor();
  const groups = await dlg.locator(".vz-cols").evaluate((el) => [...el.querySelectorAll("h3")].map((title) => `${title.textContent}: ${title.nextElementSibling.children.length}`).join());
  check(`${where}: Gruppen`, groups === "Einstellungen am Gerät: 8,Programm: 3,Verbrauch: 4,Gerät: 5", groups);
  check(`${where}: Name nie als HTML`, (await row("switch.neu").locator("b").textContent()) === "Etwas <i>Neues</i>");
  check(`${where}: Werte wie in Home Assistant`, (await row("sensor.energie").locator(".vz-val").textContent()) === "312.4 kWh" && (await row("sensor.home").locator(".vz-val").textContent()) === "Bedienen und anzeigen");
  check(`${where}: kein Hinweis ohne Grund`, !(await dlg.locator(".vz-notice").isVisible()));
  check(`${where}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
  check(`${where}: Bedienelemente gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
  await p.page.screenshot({ path: `${outDir}device-${mobile ? "mobile" : "desktop"}.png` });

  await row("switch.kindersicherung").locator("button").click();
  await row("number.trockengrad").locator("input").fill("5");
  await row("select.blickwinkel").locator("select").selectOption("von oben auf Display");
  await row("select.programm").locator("select").selectOption("Feines");
  await row("number.aufschub").locator("input").fill("99");
  await row("number.aufschub").locator("input").blur();
  await p.page.waitForTimeout(80);
  const sent = (await services()).map((c) => `${c.service} ${c.id} ${JSON.stringify(c.data)} ${c.notify}`).join("|");
  check(`${where}: ruft die Dienste der Entitäten auf`, sent === ['switch.turn_on switch.kindersicherung {} false', 'number.set_value number.trockengrad {"value":5} false', 'select.select_option select.blickwinkel {"option":"von oben auf Display"} false',
    'select.select_option select.programm {"option":"Feines"} false', 'number.set_value number.aufschub {"value":24} false'].join("|"), sent);

  // Am Gerät oder durch eine Automatisierung geändert
  await p.page.evaluate(() => { window.__state("switch.tastenton", "off"); window.__state("number.helligkeit", "4"); });
  check(`${where}: führt Änderungen von aussen nach`, (await row("switch.tastenton").locator("button").getAttribute("aria-checked")) === "false" && (await row("number.helligkeit").locator(".vz-val").textContent()) === "4");

  await p.page.evaluate(() => { window.__server.fail.service = { code: "home_assistant_error", message: "Interner Text", translation_domain: "vzug_panel", translation_key: "refused" }; });
  await row("switch.kindersicherung").locator("button").click();
  await p.frame.locator(".vz-toast").getByText("Das Gerät lehnt das ab").waitFor();
  check(`${where}: abgelehnt springt zurück`, (await row("switch.kindersicherung").locator("button").getAttribute("aria-checked")) === "true");
  await p.page.evaluate(() => { window.__server.fail = {}; window.__server.calls = []; });

  const ask = p.frame.locator(".vz-dlg.vz-small");
  await row("button.gesamt").getByText("Löschen").click();
  await ask.getByText("Abbrechen").click();
  check(`${where}: Löschen fragt zuerst`, !(await services()).length);
  await row("button.gesamt").getByText("Löschen").click();
  await ask.getByText("Löschen", { exact: true }).click();
  await row("update.software").getByText("Suchen").click();
  await dlg.getByText("Neu lesen").click();
  await p.page.waitForTimeout(80);
  check(`${where}: Knöpfe`, (await services()).map((c) => c.id).join() === "button.gesamt,button.suchen,button.neu", JSON.stringify(await services()));

  await p.page.evaluate(() => window.__state("update.software", "on"));
  check(`${where}: neue Software`, (await row("update.software").locator(".vz-val").textContent()) === "1.2.3, neuere verfügbar" && !(await row("update.software").getByText("Suchen").isVisible()));
  await row("update.software").getByText("Installieren").click();
  await ask.getByText("Installieren", { exact: true }).click();
  await p.page.evaluate(() => window.__state("update.software", "on", { in_progress: true, update_percentage: 40 }));
  check(`${where}: Fortschritt`, (await row("update.software").locator(".vz-val").textContent()) === "Wird installiert: 40 %" && (await services()).at(-1).service === "update.install");

  await p.page.evaluate(() => window.__state("sensor.home", "display"));
  check(`${where}: Hinweis, wenn das Gerät nichts annimmt`, (await dlg.locator(".vz-notice").textContent()).startsWith("V-ZUG-Home steht am Gerät nicht auf"));
  await p.page.evaluate(() => {
    for (const id of Object.keys(window.__server.registry)) window.__state(id, "unavailable");
    Object.assign(window.__server.devices[1], { reachable: false, contact: new Date().toISOString() });
    window.__publish();
  });
  check(`${where}: nicht erreichbar sperrt alles`, (await dlg.locator(".vz-notice").textContent()).startsWith("Das Gerät ist nicht erreichbar") && !(await dlg.locator(".vz-set :is(button, input, select):enabled:visible").count()));
  check(`${where}: sagt, seit wann`, /Zuletzt gesehen (?:\d+\. \S+, )?\d\d:\d\d\.$/.test(await dlg.locator(".vz-notice").textContent()), await dlg.locator(".vz-notice").textContent());
  check(`${where}: Verweis auf Home Assistant`, (await dlg.locator(".vz-more").getAttribute("href")) === "/config/devices/device/d2");
  await dlg.getByText("Schliessen", { exact: true }).click();

  // Ein Gerät ohne Einstellungen, etwa eine AdoraWash V4000
  await p.frame.locator(".vz-tile").first().locator('[title="Gerät"]').click();
  check(`${where}: Gerät ohne Einstellungen`, (await dlg.locator(".vz-why").textContent()).startsWith("Dieses Gerät bietet keine Einstellungen an"));
  check(`${where}: keine Fehler in der Konsole`, !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}
// Der Rest hängt nicht am Gerät: er läuft nur beim Desktop
if (devices.includes(false)) {
  const start = async () => {
    const o = await open(browser, {});
    await o.frame.locator('[aria-label="Tumbler: Gerät"]').click();
    const dlg = o.frame.locator(".vz-dlg").first();
    await dlg.waitFor();
    await dlg.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
    return { ...o, dlg, row: (id) => dlg.locator(`[data-entity="${id}"]`), other: () => o.page.evaluate(() => window.__state("sun.sun", String(Math.random()))) };
  };
  // Home Assistant meldet jede Änderung im ganzen Haus. Die erste nach dem Öffnen führt noch alles nach
  let o = await start();
  await o.other();
  const counts = await o.dlg.evaluate(async (el) => {
    const win = el.ownerDocument.defaultView;
    const found = [0, 0, 0, 0, 0];
    let turn = 0;
    const watch = new win.MutationObserver((all) => { found[turn] += all.length; });
    watch.observe(el, { subtree: true, childList: true, attributes: true, characterData: true });
    for (; turn < found.length; turn += 1) {
      win.parent.__state("sun.sun", String(turn));
      await new Promise((ok) => win.setTimeout(ok, 20));
    }
    watch.disconnect();
    return found;
  });
  check("fremde Änderungen lassen die Zeilen in Ruhe", counts.every((count) => count <= 3), counts.join());
  // Neue Zeilen, dieselben Zustände
  await o.page.evaluate(() => { const s = window.__server; s.registry = { ...s.registry, "switch.tastenton": { ...s.registry["switch.tastenton"], name: "Tastentöne" } }; window.__panel.hass = window.__hass("de"); });
  const built = [await o.row("switch.tastenton").locator("b").textContent(), await o.row("switch.tastenton").locator("button").getAttribute("aria-checked"), await o.row("sensor.energie").locator(".vz-val").textContent()].join();
  check("neuer Name im Verzeichnis: alle Werte stehen da", built === "Tastentöne,true,312.4 kWh", built);
  await o.ctx.close();
  // Während des Aufrufs nicht mehr erreichbar: danach gibt der Aufruf den Knopf wieder frei, die nächste Änderung im Haus sperrt ihn
  o = await start();
  await o.page.evaluate(() => {
    const { calls } = window.__server;
    calls.push = (call) => { Array.prototype.push.call(calls, call); if (call.type === "vzug_panel/service") window.__state("button.gesamt", "unavailable"); };
  });
  await o.row("button.gesamt").getByText("Löschen").click();
  await o.frame.locator(".vz-dlg.vz-small").getByText("Löschen", { exact: true }).click();
  await o.row("button.gesamt").locator("button:enabled").waitFor({ timeout: 1000 }).catch(() => {});
  await o.other();
  check("Knopf eines verschwundenen Geräts bleibt nicht bedienbar", (await calls(o.page, "service")).length === 1 && (await o.row("button.gesamt").locator("button").isDisabled()));
  await o.ctx.close();
  // Abgelehnt, während der Fokus im Feld stand: ohne Fokus gilt wieder der Wert des Geräts
  o = await start();
  await o.page.evaluate(() => { window.__server.fail.service = { code: "home_assistant_error" }; });
  const field = o.row("number.aufschub").locator("input");
  await o.dlg.locator("h3").first().click();
  await o.other();
  await field.click();
  await field.press("Control+A");
  await o.page.keyboard.type("7");
  await o.page.keyboard.press("Enter");
  await o.frame.locator(".vz-toast").waitFor();
  const typed = await field.inputValue();
  await o.dlg.locator("h3").first().click();
  await o.other();
  check("abgelehnte Zahl weicht dem Wert des Geräts", typed === "7" && (await field.inputValue()) === "0", `${typed}, ${await field.inputValue()}`);
  check("fremde Änderungen: keine Fehler in der Konsole", !o.errors.length, o.errors.join("; "));
  await o.ctx.close();
}
await browser.close();
done();
