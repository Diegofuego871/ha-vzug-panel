// Einstellungen: Vorschau, Reiter, Speichern, Rückfrage vor dem Verwerfen, fehlende Empfänger, Fehler.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const dlg = p.frame.locator(".vz-dlg").first();
  const gear = (n) => p.frame.locator(".vz-tile").nth(n).locator('[title="Einstellungen"]').click();
  const layout = async (name) => {
    check(`${where}: ${name}: kein Objekt als Text`, !(await p.frame.locator("vzug-panel").evaluate((el) => el.shadowRoot.textContent.includes("[object"))));
    check(`${where}: ${name}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${name}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    await p.page.waitForTimeout(350);
    await p.page.screenshot({ path: `${outDir}settings-${name}-${mobile ? "mobile" : "desktop"}.png` });
  };
  await p.page.evaluate(() => { window.__server.visits = Array.from({ length: 14 }, (_, i) => ({ id: `binary_sensor.melder_${i}`, name: `Melder ${i}`, kind: "motion" })); });
  await gear(2);
  await dlg.waitFor();
  check(`${where}: Vorschau zeigt im Ruhezustand einen Lauf`, (await dlg.locator(".vz-tile .vz-big").textContent()).startsWith("0:42"));
  // Fenster in der Farbe des Geräts, mit Symbol und Ort im Kopf
  const hue = () => dlg.evaluate((el) => [el.classList.contains("vz-hue"), el.style.getPropertyValue("--c"), el.querySelector(".vz-where").textContent, getComputedStyle(el).backgroundImage.startsWith("linear-gradient(100deg")].join());
  check(`${where}: Fenster zeigt Farbe und Ort`, (await hue()) === "true,#0d9488,Einstellungen · Küche,true", await hue());
  // Anzeigename: Stift neben dem Titel
  const title = dlg.locator(".vz-dh h2");
  const pen = dlg.locator('[aria-label="Anzeigename ändern"]');
  const field = dlg.locator(".vz-name input");
  const named = async () => [await title.textContent(), await dlg.locator(".vz-tile h3").textContent()].join();
  await pen.click();
  check(`${where}: Eingabe beginnt mit dem bisherigen Namen`, (await field.inputValue()) === "Geschirrspüler");
  await field.fill("Verworfen");
  await field.press("Escape");
  check(`${where}: Escape verwirft nur den Namen`, (await dlg.isVisible()) && (await named()) === "Geschirrspüler,Geschirrspüler", await named());
  await pen.click();
  await field.fill("  Spüler <b>oben</b> ");
  await layout("name");
  await field.press("Enter");
  check(`${where}: Name sofort in Titel und Vorschau, nie als HTML`, (await named()) === "Spüler <b>oben</b>,Spüler <b>oben</b>", await named());
  await pen.click();
  await field.fill("");
  await dlg.locator(".vz-pane .vz-sub").first().click();
  check(`${where}: leer gilt wieder der Name aus Home Assistant`, (await named()) === "Geschirrspüler,Geschirrspüler", await named());
  await pen.click();
  await field.fill("Spüler oben");
  await field.press("Enter");
  await dlg.locator('[data-key="animation"]').click();
  check(`${where}: Animation aus wirkt sofort in der Vorschau`, (await dlg.locator(".vz-tile .vz-spin").evaluate((el) => getComputedStyle(el).animationName)) === "none");
  await dlg.locator('[data-id="#db2777"]').click();
  check(`${where}: Fenster folgt der gewählten Farbe`, (await hue()).startsWith("true,#db2777,"), await hue());
  check(`${where}: Farbe wirkt sofort in der Vorschau`, (await dlg.locator(".vz-tile .vz-arc").evaluate((el) => getComputedStyle(el).stroke)) === "rgb(219, 39, 119)");
  await dlg.locator('[data-id="other"]').click();
  // Symbol: ohne Wahl das der Art, die Auswahl liegt hinter der Taste
  const path = (el) => el.locator("path").getAttribute("d");
  const auto = await path(dlg.locator(".vz-tile .vz-sym"));
  check(`${where}: ohne Wahl kein Knopf "Automatisch"`, !(await dlg.locator('[data-key="symbolAuto"]').isVisible()));
  await dlg.locator('[data-key="symbol"]').click();
  const grid = p.frame.locator(".vz-syms");
  check(`${where}: 20 Symbole zur Wahl`, (await grid.locator("button").count()) === 20 && (await grid.locator('[aria-checked="true"]').count()) === 0);
  await layout("symbole");
  await grid.locator('[data-id="silverware-fork-knife"]').click();
  await grid.waitFor({ state: "detached" });
  check(`${where}: gewähltes Symbol sofort in der Vorschau, in der Farbe`, (await path(dlg.locator(".vz-tile .vz-sym"))) !== auto && (await dlg.locator(".vz-symbig").evaluate((el) => getComputedStyle(el).backgroundColor)) === "rgb(219, 39, 119)");
  await dlg.locator('[data-key="symbolAuto"]').click();
  check(`${where}: Automatisch nimmt wieder das der Art`, (await path(dlg.locator(".vz-tile .vz-sym"))) === auto);
  await dlg.locator('[data-key="symbol"]').click();
  await grid.locator('[data-id="silverware-fork-knife"]').click();
  await grid.waitFor({ state: "detached" });
  await layout("anzeige");
  await dlg.locator('[data-tab="routines"]').click();
  check(`${where}: Reiter zeigt nur Routinen dieses Geräts`, (await dlg.locator(".vz-empty h2").textContent()) === "Noch keine Routinen");
  await dlg.getByText("Neue Routine").click();
  const edit = p.frame.locator(".vz-dlg").nth(1);
  await edit.locator('[placeholder="z. B. Wäsche fertig"]').fill("Geschirr");
  check(`${where}: das Gerät steht schon fest`, !(await edit.locator('[data-id="d1"]').count()));
  await edit.locator('[data-key="plus0"]').click();
  await edit.locator('[data-type="push"]').click();
  await edit.locator('[data-id="notify.mobile_app_ben"]').click();
  await edit.locator('[data-key="plus1"]').click();
  await edit.locator('[data-type="remind"]').click();
  await edit.locator('[data-step="1"] [data-id="notify.mobile_app_ben"]').click();
  await edit.locator('[data-id="binary_sensor.waschkueche"]').click();
  await layout("routine-besuch");
  await edit.getByText("Speichern").click();
  await edit.waitFor({ state: "detached" });
  const routine = (await calls(p.page, "save_routine"))[0].routine;
  check(`${where}: Routine für dieses Gerät mit Türkontakt`, routine.device_id === "d3" && routine.steps[1].unless.join() === "binary_sensor.waschkueche", JSON.stringify(routine));
  await dlg.getByText("Geschirr", { exact: true }).waitFor();
  await layout("routinen");
  await dlg.locator('[data-tab="push"]').click();
  await dlg.locator('[data-key="push"]').click();
  await dlg.locator('[data-tab="look"]').click();
  await dlg.getByText("Speichern", { exact: true }).click();
  check(`${where}: Meldung ohne Empfänger wird abgelehnt`, (await p.frame.locator(".vz-toast").textContent()) === "Bitte mindestens einen Empfänger wählen." && !(await calls(p.page, "save_device")).length);
  check(`${where}: und der Reiter dazu geöffnet`, await dlg.locator('[data-id="notify.mobile_app_ben"]').isVisible());
  await dlg.locator('[data-id="notify.mobile_app_ben"]').click();
  await dlg.getByText("Test senden").click();
  await p.frame.getByText("Test gesendet").waitFor();
  check(`${where}: Test nutzt den ungespeicherten Entwurf`, (await calls(p.page, "test_push"))[0].options.recipients.join() === "notify.mobile_app_ben");
  const covered = await p.frame.locator(".vz-toast").evaluate((el) => {
    const a = el.getBoundingClientRect();
    return [...el.getRootNode().querySelectorAll(".vz-df button")].some((b) => { const r = b.getBoundingClientRect(); return r.left < a.right && r.right > a.left && r.top < a.bottom && r.bottom > a.top; });
  });
  check(`${where}: Hinweis verdeckt keinen Knopf`, !covered);
  // Hinweis zu den aktiven Routinen: nur eine Fertig-Routine mit Pushmeldung ersetzt, und nur für gewählte Telefone
  const rules = () => dlg.locator(".vz-rules").innerText().then((x) => x.replace(/\n+/g, "|"));
  const given = await p.page.evaluate(() => window.__server.routines);
  const make = (n, name, values) => ({ id: String(n).repeat(32), name, enabled: true, device_id: "d3", event: "done", minutes: 10, conditions: [], steps: [], ...values });
  const tell = { type: "push", targets: ["notify.mobile_app_ben"], content: [] };
  const lamp = { type: "action", entity_id: "light.kueche", service: "turn_on" };
  const use = (list) => p.page.evaluate((r) => { const s = window.__server; s.routines = r; s.rev += 1; window.__publish(); }, list);
  await use([make(1, "Licht", { steps: [lamp] }), make(2, "Bald <b>", { event: "soon", steps: [tell] }), make(3, "Aus", { enabled: false, steps: [tell] }), make(4, "Fremd", { device_id: "d1", steps: [tell] })]);
  const none = 'Diese aktiven Routinen haben keinen Einfluss auf diese Meldung: "Licht", "Bald <b>"';
  check(`${where}: Routine ohne Pushmeldung beim Ende ändert nichts und steht im Hinweis`, (await rules()) === none, await rules());
  await use([make(1, "Licht", { steps: [lamp] }), make(2, "Geschirr", { steps: [tell] })]);
  check(`${where}: Hinweis nennt die ersetzende Routine und das Telefon`, (await rules()) === 'Die Routine "Geschirr" ersetzt diese Meldung an Ben. Sie kommt dort nur, wenn die Routine sie sendet.|Diese aktiven Routinen haben keinen Einfluss auf diese Meldung: "Licht"', await rules());
  await layout("hinweis");
  await dlg.locator('[data-id="notify.mobile_app_ben"]').first().click();
  check(`${where}: Hinweis folgt der Auswahl der Empfänger`, !(await rules()).includes("ersetzt"), await rules());
  await dlg.locator('[data-id="notify.mobile_app_ben"]').first().click();
  await use([]);
  check(`${where}: ohne aktive Routine kein Hinweis`, (await rules()) === "", await rules());
  await use(given);
  await dlg.locator('[data-key="remind"]').click();
  // Lange Auswahl: Gewähltes steigt aus der Liste nach oben und bleibt dort, auch beim Suchen und Rollen
  const picked = dlg.locator(".vz-chosen");
  const pinned = () => picked.locator("button").allTextContents().then((all) => all.join());
  await dlg.locator('.vz-hits [data-id="binary_sensor.melder_9"]').click();
  await dlg.locator('.vz-hits [data-id="binary_sensor.flur"]').click();
  check(`${where}: Gewähltes steht oben, nicht mehr in der Liste`, (await pinned()) === "Melder 9,Bewegung Flur" && !(await dlg.locator('.vz-hits [aria-pressed="true"]').count()), await pinned());
  await dlg.locator(".vz-hits").evaluate((el) => { el.scrollTop = 999; });
  await dlg.locator(".vz-picker input").fill("tür");
  check(`${where}: bleibt beim Suchen und Rollen stehen`, (await pinned()) === "Melder 9,Bewegung Flur" && (await dlg.locator(".vz-hits button").count()) === 1);
  await dlg.locator(".vz-picker input").fill("");
  await dlg.locator(".vz-groups").getByText("Türen und Fenster").click();
  check(`${where}: Filter lässt Gewähltes stehen`, (await pinned()) === "Melder 9,Bewegung Flur" && (await dlg.locator(".vz-hits button").count()) === 1);
  await layout("auswahl");
  await dlg.locator(".vz-groups").getByText("Alle", { exact: true }).click();
  await picked.locator('[data-id="binary_sensor.melder_9"]').click();
  check(`${where}: Abwählen legt es zurück`, (await pinned()) === "Bewegung Flur" && (await dlg.locator('.vz-hits [data-id="binary_sensor.melder_9"]').count()) === 1);

  // Reiter stehen fest über dem Inhalt, auch ganz nach unten gerollt
  await dlg.locator(".vz-db").evaluate((el) => { el.scrollTop = 9999; });
  const bar = dlg.locator('[role="tablist"]');
  const above = () => dlg.locator(".vz-db").evaluate((el) => Math.round(el.getBoundingClientRect().top - el.parentElement.querySelector('[role="tablist"]').getBoundingClientRect().bottom));
  const gap = await above();
  check(`${where}: Reiter stehen über dem Inhalt`, gap >= 0 && gap <= 12, String(gap));
  // Kapsel gleitet wie in Alarmageddon: 0.46 s mit Nachschwingen
  const pill = () => bar.evaluate((el) => new DOMMatrix(getComputedStyle(el.querySelector(".vz-pill")).transform).m41);
  const [start, style] = [await pill(), await bar.locator(".vz-pill").evaluate((el) => getComputedStyle(el).transition)];
  check(`${where}: Kapsel mit den Werten von Alarmageddon`, style.includes("transform 0.46s cubic-bezier(0.3, 1.35, 0.5, 1)"), style);
  const way = await bar.evaluate(async (el) => {
    const shape = el.querySelector(".vz-pill"), seen = [], x = () => new DOMMatrix(getComputedStyle(shape).transform).m41;
    el.querySelector('[data-tab="look"]').click();
    // Bis zum Ende der Animation: auf einem langsamen Rechner beginnt sie später
    for (const t0 = performance.now(); performance.now() - t0 < 600 || (shape.getAnimations().length && performance.now() - t0 < 5000);) { seen.push(x()); await new Promise(requestAnimationFrame); }
    return [...seen, x()];
  });
  check(`${where}: Kapsel gleitet und schwingt nach`, way.some((x) => x > 10 && x < start - 10) && Math.min(...way) < way.at(-1) - 0.5 && Math.abs(way.at(-1) - 3) < 1, `${start} ${way.map(Math.round).join()}`);
  const stuck = await above();
  // Vorschau nur unter "Anzeige", zuunterst; die Leiste links und nicht breiter als bisher
  const [last, wide] = await dlg.evaluate((el) => [!!el.querySelector(".vz-pane > :last-child .vz-tile"), Math.round(el.querySelector('[role="tablist"]').offsetWidth)]);
  check(`${where}: Vorschau zuunterst, Leiste höchstens 540 px`, last && wide <= 540, `${last} ${wide}`);
  await dlg.locator('[data-tab="live"]').click();
  check(`${where}: keine Vorschau in den anderen Reitern`, !(await dlg.locator(".vz-tile").count()));
  await dlg.locator('[data-tab="look"]').click();
  check(`${where}: Wechsel lässt die Leiste stehen`, stuck === gap, `${gap} ${stuck}`);
  if (mobile) {
    // Den gewählten Reiter mit dem Finger auf den dritten ziehen
    await bar.evaluate((el) => {
      const on = el.querySelector('[aria-selected="true"]'), to = el.querySelector('[data-tab="push"]');
      const [a, b] = [on, to].map((x) => x.getBoundingClientRect());
      const fire = (type, x, y = a.top + 20) => on.dispatchEvent(new PointerEvent(type, { bubbles: true, composed: true, pointerId: 7, pointerType: "touch", clientX: x, clientY: y }));
      fire("pointerdown", a.left + 20);
      for (let i = 1; i <= 6; i += 1) fire("pointermove", a.left + 20 + ((b.left - a.left) * i) / 6);
      fire("pointerup", b.left + 20);
    });
    check(`${where}: Kapsel mit dem Finger gezogen`, (await bar.locator('[aria-selected="true"]').getAttribute("data-tab")) === "push");
  }
  await bar.locator('[data-tab="push"]').click();
  await dlg.locator('[aria-label="Alle: mehr"]').click();
  await dlg.locator('[aria-label="Höchstens: mehr"]').click();
  await dlg.locator('[aria-label="Höchstens: mehr"]').click();
  await dlg.locator('[data-key="remind"]').scrollIntoViewIfNeeded();
  await layout("erinnern");
  await dlg.locator('[data-key="quiet"]').click();
  await dlg.locator('[aria-label="Ruhe von"]').fill("21:30");
  await dlg.locator('[aria-label="Ruhe von"]').blur();
  // Zeitfelder im 12-Stunden-Format brauchen am meisten Platz
  check(`${where}: Zeitfeld zeigt die ganze Zeit`, (await dlg.locator('[aria-label="Ruhe von"]').evaluate((el) => el.clientWidth)) >= 148);
  // Inhalt der Meldung: ein- und ausschalten, ziehen, Pfeiltasten; die Vorschau folgt
  const note = () => dlg.locator(".vz-note .vz-tx span").textContent();
  const detail = (id) => dlg.locator(`[data-key="detail:${id}"]`);
  check(`${where}: Meldung ab Werk`, (await note()) === "Fertig. Automatik, 0,8 kWh, 14 l.", await note());
  await dlg.locator('[data-key="show:energy"]').click();
  await dlg.locator('[data-key="show:duration"]').click();
  check(`${where}: Details umgeschaltet`, (await note()) === "Fertig. Automatik, 14 l, 1:52 Std.", await note());
  await dlg.locator(".vz-details").evaluate((el) => el.scrollIntoView({ block: "center" }));
  const [from, to] = [await detail("water").boundingBox(), await detail("program").boundingBox()];
  await p.page.mouse.move(from.x + 16, from.y + 22);
  await p.page.mouse.down();
  await p.page.mouse.move(from.x + 16, (from.y + to.y) / 2, { steps: 5 });
  await p.page.mouse.move(from.x + 16, to.y + 8, { steps: 5 });
  await p.page.screenshot({ path: `${outDir}settings-details-ziehen-${mobile ? "mobile" : "desktop"}.png` });
  await p.page.mouse.up();
  check(`${where}: Details gezogen`, (await note()) === "Fertig. 14 l, Automatik, 1:52 Std.", await note());
  await detail("water").press("ArrowDown");
  check(`${where}: Details mit der Tastatur`, (await note()) === "Fertig. Automatik, 14 l, 1:52 Std." && (await detail("water").evaluate((el) => el.getRootNode().activeElement === el)), await note());
  await detail("water").press("ArrowUp");
  // Erst messen, wenn die Zeilen fertig geglitten sind
  await dlg.locator(".vz-details").evaluate((el) => Promise.all(el.getAnimations({ subtree: true }).map((a) => a.finished)));
  const again = await detail("water").boundingBox();
  await p.page.mouse.move(again.x + 16, again.y + 22);
  await p.page.mouse.down();
  await p.page.mouse.move(again.x + 16, again.y + 110, { steps: 6 });
  const lifted = await dlg.locator(".vz-detail.vz-lift").count();
  await p.page.keyboard.press("Escape");
  await p.page.mouse.up();
  check(`${where}: Escape bricht nur das Ziehen ab`, lifted === 1 && (await p.frame.locator("dialog[open]").count()) === 1 && (await note()) === "Fertig. 14 l, Automatik, 1:52 Std.", `${lifted} ${await note()}`);
  await layout("details");
  const other = (id) => dlg.locator(`[data-key="others:${id}"]`);
  await dlg.locator('[data-key="others"]').click();
  check(`${where}: Restlaufzeit gilt zuerst für alle`, (await dlg.locator('[data-key="others_all"]').getAttribute("aria-checked")) === "true" && !(await other("d1").isVisible()));
  await dlg.locator('[data-key="others_all"]').click();
  check(`${where}: sonst ein Schalter je anderem Gerät`, (await other("d1").isVisible()) && (await other("d2").isVisible()) && !(await other("d3").count()));
  await dlg.locator('[data-tab="look"]').click();
  await dlg.getByText("Speichern", { exact: true }).click();
  check(`${where}: ohne Gerät wird abgelehnt`, (await p.frame.locator(".vz-toast").textContent()) === "Bitte mindestens ein Gerät wählen." && !(await calls(p.page, "save_device")).length);
  await other("d2").click();
  await layout("meldungen");
  await dlg.locator('[data-tab="live"]').click();
  await dlg.locator('[data-key="live"]').click();
  await dlg.getByText("Test starten").click();
  check(`${where}: Test ohne Telefon wird nicht geschickt`, (await p.frame.locator(".vz-toast").textContent()) === "Bitte mindestens einen Empfänger wählen." && !(await calls(p.page, "test_live")).length);
  check(`${where}: Live für Telefone und Gruppen, Telefone zuerst`, (await dlg.locator(".vz-extra .vz-section").first().locator(".vz-chip").allTextContents()).join() === "Anna,Ben,Familie");
  await dlg.locator('[data-id="notify.mobile_app_anna"]').click();
  await dlg.locator('[data-id="notify.familie"]').click();
  await dlg.getByText("Test starten").click();
  await p.frame.getByText("Der Test läuft 30 Sekunden").waitFor();
  const live = (await calls(p.page, "test_live"))[0];
  check(`${where}: Live-Test mit dem Entwurf`, live.device_id === "d3" && live.options.color === "#db2777" && live.options.symbol === "silverware-fork-knife");
  await dlg.locator('[data-id="time"]').click();
  // Jede Dauer lässt sich eintippen; unter 10 gehen die Knöpfe in Einerschritten
  const keep = dlg.getByLabel('Eine Weile "Fertig"', { exact: true });
  await keep.fill("3");
  await keep.press("Tab");
  await dlg.getByLabel('Eine Weile "Fertig": weniger').click();
  check(`${where}: Dauer nach dem Ende frei wählbar`, (await keep.inputValue()) === "2");
  await dlg.locator('[data-id="ack"]').click();
  check(`${where}: ohne Dauer kein Zahlenfeld`, !(await keep.isVisible()));
  await layout("live");
  // Ein neuer Stand vom Server darf den Entwurf nicht überschreiben
  await p.page.evaluate("window.__publish()");
  await p.page.evaluate('window.__server.fail.save_device = "unknown_error"');
  await dlg.getByText("Speichern", { exact: true }).click();
  await p.frame.getByText("Das hat nicht geklappt").waitFor();
  check(`${where}: nach einem Fehler bleibt der Entwurf offen`, await dlg.isVisible());
  await p.page.evaluate("window.__server.fail = {}");
  await dlg.getByText("Speichern", { exact: true }).click();
  await dlg.waitFor({ state: "detached" });
  const { options } = (await calls(p.page, "save_device")).at(-1);
  const want = { name: "Spüler oben", kind: "other", animation: false, show_end: true, show_usage: true, color: "#db2777", symbol: "silverware-fork-knife", push: true, recipients: ["notify.mobile_app_ben"], push_details: ["water", "program", "duration"], remind: true, remind_minutes: 35, remind_times: 5, remind_unless: ["binary_sensor.flur"], quiet: true, quiet_from: "21:30", quiet_to: "07:00", others: true, others_all: false, others_devices: ["d2"], live: true, live_recipients: ["notify.mobile_app_anna", "notify.familie"], live_style: "time", live_keep: "ack", live_minutes: 2, paused: false };
  check(`${where}: alles gespeichert`, JSON.stringify(options) === JSON.stringify(want), JSON.stringify(options));

  await gear(1);
  await dlg.locator('[data-tab="push"]').click();
  check(`${where}: verschwundener Empfänger ist sichtbar und abwählbar`, (await dlg.locator(".vz-missing").textContent()) === "notify.weg (nicht gefunden)");
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  await gear(1);
  await dlg.getByText("Meldungen und Routinen pausieren").click();
  for (let i = 0; i < 2; i += 1) await p.page.keyboard.press("Escape");
  const ask = p.frame.locator(".vz-small");
  await p.page.waitForTimeout(200);
  check(`${where}: zweimal Escape verwirft nichts`, (await dlg.isVisible()) && !(await ask.count()));
  await p.page.keyboard.press("Escape");
  await ask.waitFor();
  await p.page.waitForTimeout(350);
  await p.page.screenshot({ path: `${outDir}settings-rueckfrage-${mobile ? "mobile" : "desktop"}.png` });
  const box = await ask.boundingBox();
  const view = p.page.viewportSize();
  check(`${where}: Rückfrage nur so hoch wie ihr Inhalt`, box.height < 260, String(box.height));
  check(`${where}: Rückfrage steht in der Mitte`, Math.abs(box.y + box.height / 2 - view.height / 2) < 3 && Math.abs(box.x + box.width / 2 - view.width / 2) < 3, JSON.stringify(box));
  await ask.getByText("Verwerfen", { exact: true }).click();
  await dlg.waitFor({ state: "detached" });
  check(`${where}: Verwerfen speichert nicht`, (await calls(p.page, "save_device")).length === 2);

  // Inzwischen anderswo geändert: Hinweis, der Entwurf bleibt, nochmals Speichern gilt
  await gear(1);
  await dlg.getByText("Meldungen und Routinen pausieren").click();
  await p.page.evaluate(() => { const d = window.__server.devices[1]; d.options = { ...d.options, name: "Von anderswo" }; window.__publish(); });
  await dlg.getByText("Speichern", { exact: true }).click();
  await p.frame.getByText("Diese Einstellungen wurden inzwischen anderswo geändert").waitFor();
  const kept = await p.page.evaluate(() => { const o = window.__server.devices[1].options; return `${o.name}|${o.paused}`; });
  check(`${where}: fremde Änderung nicht still überschrieben`, (await dlg.isVisible()) && kept === "Von anderswo|false", kept);
  await dlg.getByText("Speichern", { exact: true }).click();
  await dlg.waitFor({ state: "detached" });
  const saved = await p.page.evaluate(() => { const o = window.__server.devices[1].options; return `${o.name}|${o.paused}`; });
  check(`${where}: nochmals Speichern gilt`, saved === "|true", saved);
  const errors = p.errors.filter(Boolean);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join("; "));
  await p.ctx.close();
}
await browser.close();
done();
