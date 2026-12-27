// Routinen: Liste, Editor, Schritte einfügen, ziehen, testen, Konflikt, Löschen.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const shot = async (name) => { await p.page.waitForTimeout(350); await p.page.screenshot({ path: `${outDir}routines-${name}-${mobile ? "mobile" : "desktop"}.png` }); };
  const layout = async (name) => {
    check(`${where}: ${name}: kein Objekt als Text`, !(await p.frame.locator("vzug-panel").evaluate((el) => el.shadowRoot.textContent.includes("[object"))));
    check(`${where}: ${name}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${name}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    await shot(name);
  };
  await p.frame.locator(".vz-routines").click();
  const list = p.frame.locator(".vz-dlg").first();
  await list.getByText("Wäsche fertig").waitFor();
  await layout("liste");
  const of = list.locator(".vz-step .vz-of").first();
  check(`${where}: Liste nennt das Gerät`, /Waschmaschine/.test(await of.textContent()) && (await list.locator(".vz-of svg").count()) === (await list.locator(".vz-of").count()), await of.textContent());
  await list.locator('[role="switch"]').click();
  await p.page.waitForTimeout(100);
  check(`${where}: Schalter in der Liste`, (await calls(p.page, "save_routine"))[0].routine.enabled === false);

  await list.locator('[aria-label="Bearbeiten: Wäsche fertig"]').click();
  const edit = p.frame.locator(".vz-dlg").nth(1);
  await edit.waitFor();
  const order = () => edit.locator(".vz-step[data-step] > .vz-tx > b").allTextContents().then((x) => x.join());
  check(`${where}: Schritte in Reihenfolge`, (await order()) === "Pushmeldung,Ton abspielen,Warten,Erinnern", await order());
  check(`${where}: Zusammenfassung`, (await edit.locator('[data-step="1"] .vz-tx .vz-sub').textContent()) === "media_player.kueche · Glocke · 35 %");
  await layout("editor");

  // Schritt nach dem ersten einfügen: Licht
  await edit.locator('[data-key="plus1"]').click();
  await layout("auswahl");
  await edit.locator('[data-type="action"]').click();
  await edit.locator('[data-step="1"] input[type=search]').fill("wasch");
  await edit.locator('[data-id="light.waschkueche"]').click();
  await edit.locator('[data-id="toggle"]').click();
  await layout("schritt");
  await edit.locator('[data-step="1"]').getByText("Fertig", { exact: true }).click();
  check(`${where}: neuer Schritt an der Stelle`, (await order()) === "Pushmeldung,Aktion,Ton abspielen,Warten,Erinnern", await order());

  // Zeit nur für den Ton
  await edit.locator('[data-key="step2"]').click();
  await edit.locator('[data-step="2"] [data-key="hours"]').click();
  await edit.locator('[data-step="2"] input[type=time]').last().fill("20:30", { timeout: 3000 });
  await layout("zeiten");
  check(`${where}: Zeit steht in der Zusammenfassung`, (await edit.locator('[data-step="2"] > .vz-tx .vz-sub').textContent()) === "media_player.kueche · Glocke · 35 % · 07:00 bis 20:30", await edit.locator('[data-step="2"] > .vz-tx .vz-sub').textContent());

  // Auf diesem Gerät anhören: vorausgeladen, sofort beim Tippen, nicht über den Medienplayer
  const tone = edit.locator('[data-step="2"] .vz-tone > button');
  const audio = () => tone.evaluate((el) => el.ownerDocument.defaultView.__audio);
  await tone.evaluate((el) => {
    const win = el.ownerDocument.defaultView;
    const { play, pause } = win.HTMLMediaElement.prototype;
    win.__audio = [];
    win.HTMLMediaElement.prototype.play = function () { win.__audio.push(this.src.slice(0, 5)); return play.call(this); };
    win.HTMLMediaElement.prototype.pause = function () { win.__audio.push("pause"); return pause.call(this); };
  });
  const fetched = async () => (await calls(p.page, "fetch")).map((c) => c.path.split("/").pop()).join();
  check(`${where}: Ton vorausgeladen`, (await fetched()) === "bell.mp3", await fetched());
  check(`${where}: Knopf spielt beim Tippen`, await tone.evaluate((el) => { el.click(); return el.ownerDocument.defaultView.__audio.join() === "blob:" && el.title === "Anhalten"; }));
  await tone.click();
  check(`${where}: nochmals tippen hält an`, (await audio()).join() === "blob:,pause" && (await tone.getAttribute("aria-label")) === "Auf diesem Gerät anhören", (await audio()).join());
  await tone.click();
  await edit.locator('[data-step="2"] [aria-label="Auf diesem Gerät anhören"]').waitFor({ timeout: 6000 });
  check(`${where}: nach dem Ende wieder bereit`, true);
  await tone.click();
  await edit.locator('[data-step="2"] [data-id="pip"]').click();
  check(`${where}: anderer Ton hält an und lädt`, (await tone.getAttribute("title")) === "Auf diesem Gerät anhören" && (await fetched()) === "bell.mp3,pip.mp3", await fetched());
  await p.page.evaluate(() => { window.__server.fail.fetch = true; });
  await edit.locator('[data-step="2"] [data-id="chime"]').click();
  await tone.click();
  await p.frame.getByText("liess sich auf diesem Gerät nicht abspielen").waitFor();
  check(`${where}: nicht abspielbar wird gemeldet`, (await tone.getAttribute("title")) === "Auf diesem Gerät anhören");
  await p.page.evaluate(() => { window.__server.fail.fetch = false; });
  await edit.locator('[data-step="2"] [data-id="bell"]').click();
  check(`${where}: Test auf dem Medienplayer bleibt davon getrennt`, !(await calls(p.page, "test_step")).length);

  // Lautstärke: Regler und Zahl führen einander nach
  const [slider, number] = [edit.getByLabel("Lautstärke", { exact: true }), edit.getByLabel("Lautstärke in Prozent")];
  const volumes = async () => `${await slider.inputValue()} ${await number.inputValue()} ${(await edit.locator('[data-step="2"] > .vz-tx .vz-sub').textContent()).match(/(\d+) %/)[1]}`;
  await number.fill("42");
  check(`${where}: Zahl stellt den Regler`, (await volumes()) === "42 42 42", await volumes());
  await slider.fill("60");
  check(`${where}: Regler stellt die Zahl`, (await volumes()) === "60 60 60", await volumes());
  await number.fill("250");
  await number.press("Tab");
  check(`${where}: Zahl bleibt im Bereich`, (await volumes()) === "100 100 100", await volumes());
  await number.fill("");
  await number.press("Tab");
  check(`${where}: leere Zahl ändert nichts`, (await volumes()) === "100 100 100", await volumes());
  await number.fill("35");
  await number.scrollIntoViewIfNeeded();
  await layout("ton");
  await edit.locator('[data-step="2"]').getByText("Fertig", { exact: true }).click();
  await edit.locator('[data-key="step3"]').click();
  check(`${where}: Warten hat keine Zeiten`, !(await edit.locator('[data-key="hours"]').count()));
  await edit.locator('[data-step="3"]').getByText("Fertig", { exact: true }).click();

  // Letzten Schritt am Griff nach oben ziehen
  await edit.locator('[data-key="grip4"]').scrollIntoViewIfNeeded();
  await edit.locator('[data-key="grip2"]').scrollIntoViewIfNeeded();
  const [from, to] = [await edit.locator('[data-key="grip3"]').boundingBox(), await edit.locator('[data-key="grip2"]').boundingBox()];
  await p.page.mouse.move(from.x + 16, from.y + 22);
  await p.page.mouse.down();
  await p.page.mouse.move(to.x + 16, (from.y + to.y) / 2, { steps: 4 });
  await p.page.mouse.move(to.x + 16, to.y + 10, { steps: 6 });
  await shot("ziehen");
  await p.page.mouse.up();
  check(`${where}: Ziehen sortiert um`, (await order()) === "Pushmeldung,Aktion,Warten,Ton abspielen,Erinnern", await order());
  await edit.locator('[data-key="grip2"]').press("ArrowUp");
  check(`${where}: Pfeiltaste sortiert um`, (await order()) === "Pushmeldung,Warten,Aktion,Ton abspielen,Erinnern", await order());
  check(`${where}: Fokus folgt dem Schritt`, (await p.frame.locator("vzug-panel").evaluate((el) => el.shadowRoot.activeElement.dataset.key)) === "grip1");

  // Bedingung Zeitfenster: beide Felder da und verstellbar
  await edit.locator('[data-key="cond0"]').click();
  await edit.locator('.vz-times input[type="time"]').first().fill("06:15", { timeout: 3000 });
  check(`${where}: Zeitfenster verstellbar`, (await edit.locator('[data-key="cond0"]').textContent()) === "06:15 bis 22:00", await edit.locator('[data-key="cond0"]').textContent());
  await layout("zeitfenster");

  // Bedingung Zustand
  await edit.locator('[data-key="addCond"]').click();
  await p.page.evaluate(() => { for (const [id, name, kind] of [["binary_sensor.flur", "Bewegung Flur", "motion"], ["binary_sensor.praesenz", "Präsenz Bad", "occupancy"], ["binary_sensor.fenster", "Fenster Bad", "window"], ["binary_sensor.leck", "Leck Bad", "moisture"], ["person.anna", "Anna"]]) window.__state(id, "off", { friendly_name: name, device_class: kind }); });
  await edit.locator('[data-type="state"]').click();
  // Filter: nur Gruppen, die es gibt; zusammen mit der Suche
  const groups = edit.locator(".vz-groups");
  const hits = async () => (await edit.locator(".vz-hits button").allTextContents()).join();
  check(`${where}: Filter für vorhandene Gruppen`, (await groups.locator("button").allTextContents()).join() === "Alle,Bewegungsmelder,Türen und Fenster,Personen,Schalter,Sensoren,Übrige", (await groups.locator("button").allTextContents()).join());
  await groups.getByText("Bewegungsmelder").click();
  check(`${where}: Filter Bewegungsmelder`, (await hits()) === "Bewegung Flur,Präsenz Bad", await hits());
  await layout("filter");
  await edit.locator(".vz-picker input").fill("bad");
  check(`${where}: Filter und Suche zusammen`, (await hits()) === "Präsenz Bad", await hits());
  await groups.getByText("Türen und Fenster").click();
  check(`${where}: Filter wechseln behält die Suche`, (await hits()) === "Fenster Bad", await hits());
  await edit.locator(".vz-picker input").fill("");
  await groups.getByText("Alle", { exact: true }).click();
  await edit.locator('[data-id="input_boolean.ferien"]').click();
  await layout("bedingung");
  check(`${where}: Bedingung übernimmt den aktuellen Wert`, (await edit.locator('[data-key="cond2"]').textContent()) === "Ferien = off");
  await edit.locator(".vz-openstep").last().getByText("Seit dem Programmende", { exact: true }).click();
  check(`${where}: Zustand seit dem Programmende`, (await edit.locator('[data-key="cond2"]').textContent()) === "Ferien = off, seit dem Programmende", await edit.locator('[data-key="cond2"]').textContent());
  const hint = edit.getByText("Gleich beim Programmende stimmt das fast immer");
  check(`${where}: Hinweis ohne "Nach X Minuten"`, await hint.isVisible());
  await layout("zustand");

  // Bedingung "X Minuten danach": höchstens einmal, und alle Bedingungen zusammen
  await edit.locator('[data-key="addCond"]').click();
  await layout("bedingungen");
  await edit.locator('[data-type="after"]').click();
  await edit.getByLabel("Minuten nach dem Programmende", { exact: true }).fill("2");
  await p.page.keyboard.press("Tab");
  check(`${where}: Minuten nach dem Ende`, (await edit.locator('[data-key="cond3"]').textContent()) === "2 Minuten nach dem Programmende", await edit.locator('[data-key="cond3"]').textContent());
  check(`${where}: alle Bedingungen müssen zutreffen`, await edit.getByText("Nur wenn alles zutrifft").isVisible());
  check(`${where}: Hinweis weg mit "Nach X Minuten"`, !(await hint.isVisible()));
  await layout("danach");
  await edit.locator('[data-key="addCond"]').click();
  check(`${where}: nur einmal wählbar`, (await edit.locator('[data-type="quiet"]').isVisible()) && !(await edit.locator('[data-type="after"]').count()));
  await edit.locator(".vz-pick").getByText("Abbrechen").click();
  check(`${where}: Fenster zeigt das Gerät der Routine`, (await edit.locator(".vz-where").textContent()) === "Routine · Waschmaschine <b>EG</b>");

  await edit.locator('[data-step="3"] [aria-label="Testen: Ton abspielen"]').click();
  await p.frame.getByText("Schritt ausgeführt").waitFor();
  check(`${where}: Schritt testen`, (await calls(p.page, "test_step"))[0].step.type === "sound");
  await edit.getByText("Ablauf testen").click();
  await p.frame.getByText("Der Ablauf läuft").waitFor();

  // Inzwischen anderswo geändert: Hinweis, Entwurf bleibt, nochmals Speichern gilt
  await p.page.evaluate(() => { window.__server.rev += 1; window.__publish(); });
  await edit.getByText("Speichern").click();
  await p.frame.getByText("inzwischen anderswo geändert").waitFor();
  check(`${where}: Konflikt behält den Entwurf`, await edit.isVisible());
  await edit.getByText("Speichern").click();
  await edit.waitFor({ state: "detached" });
  const saved = (await calls(p.page, "save_routine")).at(-1).routine;
  check(`${where}: gespeichert`, saved.steps.map((s) => s.type).join() === "push,wait,action,sound,remind" && JSON.stringify(saved.steps[2]) === '{"type":"action","entity_id":"light.waschkueche","service":"toggle"}' && JSON.stringify(saved.steps[3].hours) === '{"from":"07:00","to":"20:30"}' && saved.conditions[0].from === "06:15" && saved.conditions.length === 4 && saved.conditions[2].since === true && saved.conditions[2].minutes === 0 && JSON.stringify(saved.conditions[3]) === '{"type":"after","minutes":2}', JSON.stringify(saved));

  // Neu: was fehlt, wird der Reihe nach genannt
  await list.getByText("Neue Routine").click();
  await edit.waitFor();
  const says = async (text) => { await edit.getByText("Speichern").click(); check(`${where}: "${text}"`, (await p.frame.locator(".vz-toast").textContent()) === text, await p.frame.locator(".vz-toast").textContent()); };
  await says("Bitte einen Namen eingeben.");
  await edit.locator('[placeholder="z. B. Wäsche fertig"]').fill("<i>Bald</i>");
  await says("Bitte ein Gerät wählen.");
  await edit.locator('[data-id="d2"]').click();
  await edit.locator('[data-id="soon"]').click();
  await says("Bitte mindestens einen Schritt einfügen.");
  await edit.locator('[data-key="plus0"]').click();
  await edit.locator('[data-type="push"]').click();
  await says("Hier fehlt noch etwas");
  await edit.locator('[data-id="notify.mobile_app_anna"]').click();
  await edit.getByText("Speichern").click();
  await edit.waitFor({ state: "detached" });
  check(`${where}: Name der Routine nie als HTML`, (await list.locator(".vz-step .vz-tx b").nth(1).textContent()) === "<i>Bald</i>");

  await list.locator('[aria-label="Löschen: Wäsche fertig"]').click();
  await p.frame.locator(".vz-small").getByText("Löschen", { exact: true }).click();
  await p.page.waitForTimeout(150);
  check(`${where}: gelöscht nach Rückfrage`, (await list.locator(".vz-step").count()) === 1);
  await list.locator('[aria-label="Schliessen"]').click();
  check(`${where}: Liste geschlossen`, !(await p.frame.locator(".vz-dlg").count()));
  check(`${where}: keine Fehler in der Konsole`, !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}
// Der Rest hängt nicht am Gerät: er läuft nur beim Desktop
if (!devices.includes(false)) {
  await browser.close();
  done();
}
// Schalter in der Liste, schnell nacheinander: jede Änderung gilt. Eine wirklich fremde Änderung bleibt ein Konflikt
{
  const p = await open(browser, {});
  const server = (action, value) => p.page.evaluate(action, value);
  await server(() => { const s = window.__server; s.routines = [1, 2, 3].map((n) => ({ ...s.routines[0], id: String(n).repeat(32), name: `R${n}` })); s.rev += 1; window.__publish(); });
  await p.frame.locator(".vz-routines").click();
  const list = p.frame.locator(".vz-dlg").first();
  const switches = list.locator('[role="switch"]');
  const enabled = () => server(() => window.__server.routines.map((r) => Number(r.enabled)).join(""));
  const tap = (which) => list.evaluate((el, all) => { const found = el.querySelectorAll('[role="switch"]'); for (const i of all) found[i].click(); }, which);
  await switches.nth(2).waitFor();
  await tap([0, 1, 2]);
  await p.page.waitForTimeout(400);
  check("drei Schalter schnell nacheinander", (await enabled()) === "000" && !(await p.frame.locator(".vz-toast").count()), `${await enabled()} ${await p.frame.locator(".vz-toast").allTextContents()}`);
  check("alle drei stehen auf aus", (await switches.evaluateAll((all) => all.map((el) => el.getAttribute("aria-checked")).join())) === "false,false,false");
  await server(() => { window.__server.rev += 1; });
  await tap([0, 1]);
  await p.frame.getByText("inzwischen anderswo geändert").first().waitFor();
  await p.page.waitForTimeout(300);
  check("fremde Änderung bleibt ein Konflikt", (await enabled()) === "000" && (await switches.first().getAttribute("aria-checked")) === "false");
  await server(() => window.__publish());
  await tap([1]);
  await p.page.waitForTimeout(300);
  check("danach wieder bedienbar", (await enabled()) === "010", await enabled());
  await server(() => { const s = window.__server; s.routines[1] = { ...s.routines[1], enabled: false }; s.rev += 1; window.__publish(); });
  check("eine Änderung von anderswo erscheint in der Liste", (await switches.nth(1).getAttribute("aria-checked")) === "false");
  check("keine Fehler in der Konsole", !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}
// Escape mit gedrücktem Griff schliesst das Fenster: das Loslassen kommt dort nicht mehr an, der Zeitgeber zum Mitrollen endet trotzdem
{
  const p = await open(browser, {});
  await p.page.evaluate(() => {
    const win = document.getElementById("panel-frame").contentWindow;
    const [start, stop] = [win.setInterval, win.clearInterval];
    window.__rolling = new Set();
    win.setInterval = (run, ms, ...rest) => { const id = start.call(win, run, ms, ...rest); if (ms === 16) window.__rolling.add(id); return id; };
    win.clearInterval = (id) => { window.__rolling.delete(id); stop.call(win, id); };
  });
  const rolling = (count) => p.page.waitForFunction((n) => window.__rolling.size === n, count, { timeout: 3000 }).then(() => true, () => false);
  await p.frame.locator(".vz-routines").click();
  await p.frame.locator('.vz-dlg [aria-label^="Bearbeiten"]').first().click();
  const edit = p.frame.locator(".vz-dlg").nth(1);
  await edit.waitFor();
  await edit.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
  const grip = await edit.locator('[data-key="grip1"]').boundingBox();
  await p.page.mouse.move(grip.x + 16, grip.y + 22);
  await p.page.mouse.down();
  await p.page.mouse.move(grip.x + 16, grip.y + 60, { steps: 3 });
  const during = await rolling(1);
  await p.page.keyboard.press("Escape");
  await edit.waitFor({ state: "detached" });
  await p.page.mouse.up();
  check("Fenster beim Ziehen geschlossen: kein Zeitgeber bleibt", during && (await rolling(0)), String(during));
  check("Fenster beim Ziehen geschlossen: keine Fehler in der Konsole", !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}
const p = await open(browser, { routines: 0, lang: "en" });
await p.frame.locator(".vz-routines").click();
check("ohne Routinen ein Hinweis", (await p.frame.locator(".vz-dlg .vz-empty h2").textContent()) === "No routines yet");
await browser.close();
done();
