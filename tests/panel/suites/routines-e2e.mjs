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
  await edit.locator('[data-type="state"]').click();
  await edit.locator('[data-id="input_boolean.ferien"]').click();
  await layout("bedingung");
  check(`${where}: Bedingung übernimmt den aktuellen Wert`, (await edit.locator('[data-key="cond2"]').textContent()) === "Ferien = off");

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
  check(`${where}: gespeichert`, saved.steps.map((s) => s.type).join() === "push,wait,action,sound,remind" && JSON.stringify(saved.steps[2]) === '{"type":"action","entity_id":"light.waschkueche","service":"toggle"}' && JSON.stringify(saved.steps[3].hours) === '{"from":"07:00","to":"20:30"}' && saved.conditions[0].from === "06:15" && saved.conditions.length === 3, JSON.stringify(saved));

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
const p = await open(browser, { routines: 0, lang: "en" });
await p.frame.locator(".vz-routines").click();
check("ohne Routinen ein Hinweis", (await p.frame.locator(".vz-dlg .vz-empty h2").textContent()) === "No routines yet");
await browser.close();
done();
