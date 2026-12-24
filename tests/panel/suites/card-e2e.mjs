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
  const shown = (el) => ({
    text: [".vz-tl h3", ".vz-state", ".vz-big", ".vz-info", ".vz-notice"].map((part) => el.querySelector(part).innerText).join("|"),
    look: [getComputedStyle(el).backgroundImage, el.className, getComputedStyle(el.querySelector(".vz-sym")).backgroundColor, el.querySelector(".vz-arc").style.strokeDasharray.split(".")[0], el.querySelector(".vz-drum svg").childElementCount].join("|"),
  });
  for (const n of [0, 1]) {
    const [here, there] = [await card(n).locator(".vz-tile").evaluate(shown), await p.frame.locator(".vz-tile").nth(n).evaluate(shown)];
    check(`${where}: Karte ${n + 1} zeigt dasselbe wie das Panel`, here.text === there.text, `${here.text} ≠ ${there.text}`);
    check(`${where}: Karte ${n + 1} sieht aus wie im Panel`, here.look === there.look, `${here.look} ≠ ${there.look}`);
  }
  check(`${where}: ohne Knöpfe des Panels`, (await page.locator(".vz-ib").count()) === 0);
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
