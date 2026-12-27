// Dashboard-Karte: gleiche Anzeige wie die Kachel im Panel, für Benutzer ohne Administratorrechte, ein Eintrag je Maschine in der Auswahl.
import { check, devices, done, launch, open, outDir, PORT } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const ctx = await browser.newContext(mobile ? { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 } : { viewport: { width: 1200, height: 700 } });
  const start = async (query = "") => {
    const page = await ctx.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const files = [];
    page.on("request", (r) => r.url().includes("/vzug_panel_files/") && files.push(new URL(r.url()).pathname.split("/").pop()));
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await page.goto(`http://127.0.0.1:${PORT}/card-sim.html?theme=${mobile ? "dark" : "light"}${query}`);
    await page.locator("body[data-ready]").waitFor();
    return { page, errors, files };
  };
  const { page, errors, files } = await start();
  await page.waitForTimeout(100);
  check(`${where}: ohne Karte auf der Seite lädt nur der Einstieg`, files.sort().join() === "card.js,strings.js", files.join());
  const listed = () => page.evaluate(() => window.customCards.map((c) => `${c.type.replace(/([abc])\1{31}/, "$1")}:${c.name}`).join("|"));
  check(`${where}: jede Maschine steht einzeln in der Auswahl`, (await listed()) === "andere-karte:Andere|vzug-panel-card-a:Waschmaschine <b>EG</b>|vzug-panel-card-b:Tumbler|vzug-panel-card-c:Geschirrspüler", await listed());
  check(`${where}: dieselbe Liste wie beim Laden`, await page.evaluate(() => window.customCards === window.__cards));
  const picked = await page.evaluate(() => JSON.stringify(window.__pick(`vzug-panel-card-${D[1]}`)));
  check(`${where}: gespeichert wird immer derselbe Typ mit der Maschine`, picked === JSON.stringify({ type: "custom:vzug-panel-card", device_id: "b".repeat(32) }), picked);
  check(`${where}: Vorschlag nur bei Entitäten der Maschine`, (await page.evaluate(() => { const hass = document.querySelector("home-assistant").hass; return ["sensor.p1", "light.x", "fehlt"].map((id) => window.customCards.flatMap((c) => c.getEntitySuggestion?.(hass, id) || []).map((s) => s.config.device_id[0]).join("")).join(); })) === "b,,");
  await page.evaluate(() => { for (const id of D) window.__add({ type: "custom:vzug-panel-card", device_id: id }); });
  const card = (n) => page.locator("vzug-panel-card").nth(n);
  await card(2).locator(".vz-tile").waitFor();

  // Gleich wie im Panel, Zeile für Zeile
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  // Beide Seiten rechnen ihre Zeiten ab dem Öffnen: dieselben geben und beide gleich danach neu zeichnen, sonst scheitert der Vergleich am Minutenwechsel
  const same = await p.page.evaluate(() => window.__server.devices.map(({ start, end, finished, last_finished }) => ({ start, end, finished, last_finished })));
  await page.evaluate((all) => all.forEach((times, i) => window.__set(i, times)), same);
  await p.page.evaluate(() => window.__publish());
  const shown = (el) => ({
    text: [".vz-tl h3", ".vz-state", ".vz-big", ".vz-info", ".vz-notice"].map((part) => el.querySelector(part).innerText).join("|"),
    look: [getComputedStyle(el).backgroundImage, el.className, getComputedStyle(el.querySelector(".vz-sym")).backgroundColor, el.querySelector(".vz-arc").style.strokeDasharray.split(".")[0], el.querySelector(".vz-drum svg").childElementCount].join("|"),
  });
  for (const n of [0, 1]) {
    const [here, there] = [await card(n).locator(".vz-tile").evaluate(shown), await p.frame.locator(".vz-tile").nth(n).evaluate(shown)];
    check(`${where}: Karte ${n + 1} zeigt dasselbe wie das Panel`, here.text === there.text, `${here.text} ≠ ${there.text}`);
    check(`${where}: Karte ${n + 1} sieht aus wie im Panel`, here.look === there.look, `${here.look} ≠ ${there.look}`);
  }
  check(`${where}: ohne Knöpfe des Panels, und ohne Tipp kein Befehl`, (await page.locator(".vz-ib").count()) === 0 && (await page.evaluate(() => window.__server.ws.length)) === 0);
  check(`${where}: Hinweis der Maschine`, (await card(2).locator(".vz-notice").textContent()) === "Bitte Glanzmittel nachfüllen");
  const wide = await page.evaluate(() => [...document.querySelectorAll("vzug-panel-card")].map((el) => el.shadowRoot.querySelector(".vz-tile")).filter((el) => el.scrollWidth > el.clientWidth || el.getBoundingClientRect().right > innerWidth).length);
  check(`${where}: nichts ragt hinaus`, wide === 0);
  await page.screenshot({ path: `${outDir}card-${mobile ? "mobile" : "desktop"}.png` });

  // Ausgeräumt: ein Knopf von Home Assistant, kein Befehl des Panels
  const ack = page.getByRole("button", { name: "Ausgeräumt" });
  check(`${where}: "Ausgeräumt" nur wenn fertig`, (await ack.count()) === 1 && (await card(1).getByRole("button", { name: "Ausgeräumt" }).isVisible()));
  await ack.click();
  check(`${where}: drückt den Knopf der Maschine`, (await page.evaluate(() => JSON.stringify(window.__server.calls))) === '[["button","press",{"entity_id":"button.m1"}]]');
  await page.evaluate(() => { window.__server.refuse = true; });
  await ack.click();
  await page.waitForTimeout(100);
  check(`${where}: nach einer Ablehnung wieder bedienbar`, await ack.isEnabled());

  check(`${where}: "Ausgeräumt" öffnet kein Fenster`, (await page.locator(".vz-dlg").count()) === 0);

  // Ein Tipp irgendwo auf die Karte öffnet das Protokoll über dem Dashboard
  const dlg = page.locator(".vz-dlg");
  const spots = { Trommel: ".vz-ring", Name: "h3", Zeit: ".vz-big", Rand: null };
  for (const [name, spot] of Object.entries(spots)) {
    const box = await (spot ? card(0).locator(spot) : card(0).locator(".vz-tile")).boundingBox();
    const [x, y] = spot ? [box.x + box.width / 2, box.y + box.height / 2] : [box.x + 6, box.y + box.height - 24];
    await (mobile ? page.touchscreen.tap(x, y) : page.mouse.click(x, y));
    await dlg.waitFor();
    check(`${where}: Tipp auf ${name} öffnet das Protokoll`, (await dlg.locator(".vz-log tbody tr").count()) === 3 && (await dlg.locator(".vz-where").textContent()) === "Protokoll · Waschküche");
    if (name === "Trommel") {
      check(`${where}: ohne Administratorrechte kein Zahnrad`, (await dlg.locator(".vz-dh button:visible").count()) === 1);
      const size = await dlg.evaluate(async (el) => { await Promise.all(el.getAnimations().map((a) => a.finished)); const r = el.getBoundingClientRect(); return [r.width, r.height, innerWidth, innerHeight].join(); });
      check(`${where}: Fenster so gross wie im Panel`, size === (mobile ? "390,844,390,844" : "1080,660,1200,700"), size);
      await dlg.locator(".vz-sums button").first().click();
      check(`${where}: auch die Statistik`, (await dlg.count()) === 2);
      await page.keyboard.press("Escape");
    }
    await dlg.locator(".vz-dh button:visible").last().click();
    await dlg.waitFor({ state: "detached" });
  }
  check(`${where}: danach bleibt nichts zurück`, (await page.evaluate(() => [window.__server.subscribers.size, document.body.children.length, [...new Set(window.__server.ws)].join()].join("|"))) === "0|3|vzug_panel/subscribe,vzug_panel/log", await page.evaluate(() => [window.__server.subscribers.size, document.body.children.length, [...new Set(window.__server.ws)].join()].join("|")));
  const opener = card(0).locator(".vz-open");
  check(`${where}: Fläche ist ein benannter Knopf`, (await opener.evaluate((el) => `${el.tagName}|${el.getAttribute("aria-label")}`)).startsWith("BUTTON|") && (await opener.getAttribute("aria-label")).includes("Waschmaschine <b>EG</b>"));
  await opener.focus();
  await page.keyboard.press("Enter");
  await dlg.waitFor();
  await page.evaluate(() => window.dispatchEvent(new Event("popstate")));
  check(`${where}: Tastatur öffnet, "Zurück" schliesst`, (await dlg.count()) === 0 && (await page.evaluate(() => window.__server.subscribers.size)) === 0);
  await page.evaluate(() => { window.__server.fail.subscribe = "not_loaded"; });
  await opener.press("Enter");
  await page.locator(".vz-toast").getByText("läuft gerade nicht").waitFor();
  check(`${where}: Fehler als Hinweis, danach wieder bedienbar`, (await dlg.count()) === 0 && (await opener.isEnabled()));
  await page.evaluate(() => { delete window.__server.fail.subscribe; });

  // Einstellungen aus dem Panel wirken sofort, ohne dass die Trommel neu entsteht
  await card(0).locator(".vz-drum svg").evaluate((el) => { el.dataset.same = "1"; });
  await page.evaluate(() => window.__set(0, { name: "Neue Maschine", display: { color: "#2563eb", symbol: "snowflake", animation: false, show_end: false, show_usage: false, paused: true } }));
  const now = await card(0).locator(".vz-tile").evaluate((el) => [el.querySelector("h3").textContent, el.style.getPropertyValue("--c"), el.classList.contains("vz-still"), el.querySelector(".vz-info").innerText.includes("Fertig um"), el.querySelector(".vz-info").innerText.includes("kWh"), el.querySelector(".vz-tx").innerText.includes("pausiert"), el.querySelector(".vz-drum svg").dataset.same].join("|"));
  check(`${where}: Name, Farbe, Animation und Anzeige folgen dem Panel`, now === "Neue Maschine|#2563eb|true|false|false|true|1", now);
  await page.evaluate(() => window.__set(0, { reachable: false, contact: new Date(Date.now() - 2 * 86400000).toISOString(), phase: "idle", program: null, start: null, end: null }, "idle"));
  check(`${where}: nicht erreichbar`, (await card(0).locator(".vz-state").textContent()) === "Nicht erreichbar", await card(0).locator(".vz-state").textContent());
  check(`${where}: zuletzt gesehen, mit Datum`, /Zuletzt gesehen \d+\. .+, \d\d:\d\d/.test(await card(0).locator(".vz-info").textContent()), await card(0).locator(".vz-info").textContent());

  // Home Assistant ruft die Karten bei jeder Änderung im ganzen Haus: das Verzeichnis nur durchsuchen, wenn es ein anderes ist
  const searches = await page.evaluate(() => {
    const s = window.__server; const kept = s.entities; let count = 0;
    s.entities = new Proxy(kept, { ownKeys: (all) => { count += 1; return Reflect.ownKeys(all); } });
    for (let i = 0; i < 10; i += 1) { s.states = { ...s.states, "light.x": { ...s.states["light.x"], state: String(i) } }; window.__push(); }
    s.entities = kept; window.__push();
    return count;
  });
  check(`${where}: sucht nicht bei jeder Änderung im Haus`, searches <= 3, String(searches));
  const dish = async (change) => { await page.evaluate(change); return (await card(2).locator(".vz-none").isVisible()) ? "leer" : card(2).locator("h3").textContent(); };
  const found = [
    // Umbenannt: neue Kennung, der alte Zustand ist weg
    await dish(() => { const s = window.__server; const { "sensor.m2": entry, ...rest } = s.entities; const { "sensor.m2": state, ...states } = s.states; window.__dish = [entry, state]; s.entities = { ...rest, "sensor.anders": { ...entry, entity_id: "sensor.anders" } }; s.states = { ...states, "sensor.anders": { ...state, entity_id: "sensor.anders" } }; window.__push(); }),
    await dish(() => { const s = window.__server; const { "sensor.anders": entry, ...rest } = s.entities; s.entities = rest; window.__push(); }),
    await dish(() => { const s = window.__server; const [entry, state] = window.__dish; const { "sensor.anders": old, ...states } = s.states; s.entities = { ...s.entities, "sensor.m2": entry }; s.states = { ...states, "sensor.m2": state }; window.__push(); }),
    // Andere Maschine gewählt, auch solange Home Assistant noch kein Verzeichnis hat
    await dish(() => { document.querySelectorAll("vzug-panel-card")[2].setConfig({ device_id: D[1] }); }),
    await dish(() => { const el = document.querySelectorAll("vzug-panel-card")[2]; el.hass = { ...el.hass, entities: null }; el.setConfig({ device_id: D[2] }); }),
    await dish(() => window.__push()),
  ].join("|");
  check(`${where}: umbenannt, entfernt, neu dazu, andere Maschine`, found === "Geschirrspüler|leer|Geschirrspüler|Tumbler|leer|Geschirrspüler", found);

  // Neues Gerät ohne neues Laden der Seite, andere Sprache, fehlende Maschine
  await page.evaluate(() => {
    const s = window.__server; const id = "d".repeat(32);
    s.states = { ...s.states, "sensor.neu": { entity_id: "sensor.neu", state: "idle", attributes: { ...s.states["sensor.m2"].attributes, name: "Backofen", kind: "other" } } };
    s.entities = { ...s.entities, "sensor.neu": { entity_id: "sensor.neu", platform: "vzug_panel", device_id: id, translation_key: "card" } };
    window.__push();
    document.body.dispatchEvent(new CustomEvent("show-dialog", { bubbles: true, composed: true }));
  });
  check(`${where}: neues Gerät erscheint in der Auswahl`, (await listed()).endsWith("vzug-panel-card-" + "d".repeat(32) + ":Backofen") && (await listed()).split("|").length === 5, await listed());
  await page.evaluate(() => { window.__server.language = "en"; window.__push(); });
  check(`${where}: Sprachwechsel`, (await card(1).locator(".vz-state").textContent()) === "Crease protection" && (await card(1).getByRole("button", { name: "Unloaded" }).isVisible()));
  await page.evaluate(() => { const s = window.__server; s.states = { ...s.states, "sensor.m1": { entity_id: "sensor.m1", state: "unavailable", attributes: { friendly_name: "x", options: ["idle"] } } }; window.__push(); });
  check(`${where}: ohne Daten ein Satz statt eines Fehlers`, (await card(1).locator(".vz-none").isVisible()) && (await card(1).locator(".vz-tile").count()) === 0);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join(" | "));
  await page.close();

  // Administrator: vom Protokoll zu den Einstellungen und zurück
  const boss = await start("&admin=1");
  await boss.page.evaluate(() => window.__add({ type: "custom:vzug-panel-card", device_id: D[0] }));
  await boss.page.locator("vzug-panel-card .vz-ring").waitFor();
  const at = await boss.page.locator("vzug-panel-card .vz-ring").boundingBox();
  await (mobile ? boss.page.touchscreen.tap(at.x + 60, at.y + 60) : boss.page.mouse.click(at.x + 60, at.y + 60));
  const windows = boss.page.locator(".vz-dlg");
  await windows.waitFor();
  await boss.page.waitForTimeout(350);
  await boss.page.screenshot({ path: `${outDir}card-log-${mobile ? "mobile" : "desktop"}.png` });
  await windows.locator(".vz-gear").click();
  await windows.nth(1).waitFor();
  check(`${where}: Zahnrad öffnet die Einstellungen`, (await windows.nth(1).locator(".vz-where").textContent()) === "Einstellungen · Waschküche");
  await boss.page.waitForTimeout(350);
  await boss.page.screenshot({ path: `${outDir}card-settings-${mobile ? "mobile" : "desktop"}.png` });
  await windows.nth(1).locator('[data-key="show_end"]').click();
  await windows.nth(1).getByText("Speichern", { exact: true }).click();
  await windows.nth(1).waitFor({ state: "detached" });
  check(`${where}: gespeichert, das Protokoll ist noch da`, (await windows.count()) === 1 && (await boss.page.evaluate(() => window.__server.options[D[0]].show_end)) === false);
  check(`${where}: ohne Fehler`, !boss.errors.length, boss.errors.join(" | "));
  await boss.page.close();

  // Das Modul lädt vor der Oberfläche
  const late = await start("&late=1");
  check(`${where}: vorerst ein allgemeiner Eintrag`, (await late.page.evaluate(() => window.customCards.map((c) => c.type).join())) === "andere-karte,vzug-panel-card");
  await late.page.evaluate(() => window.__push());
  await late.page.waitForFunction(() => window.customCards.length === 4, null, { timeout: 4000 });
  check(`${where}: danach die Maschinen`, !late.errors.length, late.errors.join());
  await ctx.close();
}
await browser.close();
done();
