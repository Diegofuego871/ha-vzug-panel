// Gruppe "Wiederholen": hinein- und hinausziehen, Bedingungen, Speichern, leere Gruppe, Löschen.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const shot = async (name) => { await p.page.waitForTimeout(350); await p.page.screenshot({ path: `${outDir}group-${name}-${mobile ? "mobile" : "desktop"}.png` }); };
  const layout = async (name) => {
    check(`${where}: ${name}: kein Objekt als Text`, !(await p.frame.locator("vzug-panel").evaluate((el) => /\[object|undefined/.test(el.shadowRoot.textContent))));
    check(`${where}: ${name}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${name}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    await shot(name);
  };
  const cut = () => p.frame.locator("vzug-panel").evaluate((el) => [...el.shadowRoot.querySelectorAll(".vz-pick > button b, .vz-pick > button .vz-sub")].filter((x) => x.scrollWidth > x.clientWidth).map((x) => x.textContent).join());
  await p.frame.locator(".vz-routines").click();
  await p.frame.locator('[aria-label="Bearbeiten: Wäsche fertig"]').click();
  const edit = p.frame.locator(".vz-dlg").nth(1);
  await edit.waitFor();
  const at = (key) => edit.locator(`[data-key="${key}"]`);
  // Reihenfolge als Text, die Gruppe in Klammern
  const order = () => edit.evaluate((dialog) => {
    const name = (card) => card.querySelector("b").textContent.split(" ")[0];
    return [...dialog.querySelectorAll('[data-step]:not(.vz-in *)')].map((card) => (card.matches(".vz-group") ? `(${[...card.querySelectorAll(".vz-in [data-step]")].map(name).join()})` : name(card))).join();
  });
  const says = async (what, want) => check(`${where}: ${what}`, (await order()) === want, await order());
  // Vom Griff eines Schritts zu einem Plus ziehen
  const pull = async (grip, plus, name) => {
    // Beide in die Mitte, weg vom Rand: dort rollt der Dialog beim Ziehen mit. Der Griff bleibt immer sichtbar
    await edit.evaluate((dialog, keys) => {
      const box = dialog.querySelector(".vz-db");
      const [a, b] = keys.map((key) => dialog.querySelector(`[data-key="${key}"]`).getBoundingClientRect().top);
      const area = box.getBoundingClientRect();
      box.scrollTo({ top: box.scrollTop + Math.min((a + b) / 2 - (area.top + area.bottom) / 2, a - area.top - 80), behavior: "instant" });
    }, [grip, plus]);
    const from = await at(grip).boundingBox();
    await p.page.mouse.move(from.x + 16, from.y + 22);
    await p.page.mouse.down();
    // Eine Gruppe klappt beim Ziehen zusammen: erst jetzt steht fest, wo das Ziel liegt
    const to = await at(plus).boundingBox();
    await p.page.mouse.move(from.x + 16, (from.y + to.y) / 2 + 22, { steps: 4 });
    await p.page.mouse.move(from.x + 16, to.y + 22, { steps: 4 });
    if (name) {
      check(`${where}: ${name}: Stelle leuchtet`, (await edit.locator(".vz-drop").count()) === 1 && (await edit.locator(".vz-drop").locator(`[data-key="${plus}"]`).count()) === 1);
      await shot(name);
    }
    await p.page.mouse.up();
  };

  await at("plus2").click();
  await edit.locator('[data-type="group"]').click();
  await says("neue Gruppe", "Pushmeldung,Ton,(),Warten,Erinnern");
  await edit.getByText("Speichern").click();
  await p.frame.getByText("Hier fehlt noch etwas").first().waitFor();
  check(`${where}: leere Gruppe öffnet die Auswahl ohne Gruppe und Erinnern`, (await edit.locator(".vz-in [data-type]").evaluateAll((all) => all.map((el) => el.dataset.type).join())) === "push,sound,action,wait");
  check(`${where}: Texte passen in die Kacheln`, !(await cut()), await cut());
  await layout("leer");
  await edit.locator(".vz-in").getByText("Abbrechen").click();

  await pull("grip1", "plus2.0", "ziehen");
  await says("Ton hineingezogen", "Pushmeldung,(Ton),Warten,Erinnern");
  await pull("grip2", "plus1.1");
  await says("Warten dahinter", "Pushmeldung,(Ton,Warten),Erinnern");
  await pull("grip2", "plus1.1");
  await says("Erinnern bleibt draussen", "Pushmeldung,(Ton,Warten),Erinnern");
  await at("grip1.1").press("ArrowUp");
  await says("mit der Tastatur in der Gruppe", "Pushmeldung,(Warten,Ton),Erinnern");
  await at("grip1.0").press("ArrowUp");
  await says("mit der Tastatur hinaus", "Pushmeldung,Warten,(Ton),Erinnern");
  check(`${where}: Fokus folgt hinaus`, (await p.frame.locator("vzug-panel").evaluate((el) => el.shadowRoot.activeElement.dataset.key)) === "grip1");
  await at("grip1").press("ArrowDown");
  await at("grip1.0").press("ArrowDown");
  await says("wieder hinein, ans Ende", "Pushmeldung,(Ton,Warten),Erinnern");
  await at("grip1").press("ArrowUp");
  await says("ganze Gruppe nach oben", "(Ton,Warten),Pushmeldung,Erinnern");
  await pull("grip0", "plus2");
  await says("ganze Gruppe gezogen", "Pushmeldung,(Ton,Warten),Erinnern");

  // Einstellungen und Bedingungen der Gruppe
  await at("step1").click();
  await edit.locator('.vz-group [aria-label="Alle: mehr"]').click();
  await edit.locator('.vz-group [aria-label="Höchstens: weniger"]').click();
  // Jede Zahl ab einer Minute lässt sich eintippen, auch ausserhalb der Schritte der Knöpfe
  const every = edit.locator(".vz-group").getByLabel("Alle", { exact: true });
  for (const [typed, want] of [["2", "2"], ["137", "137"], ["0", "1"], ["9999", "720"], ["35", "35"]]) {
    await every.fill(typed);
    await every.press("Tab");
    check(`${where}: ${typed} Minuten eingetippt`, (await every.inputValue()) === want, await every.inputValue());
  }
  await at("addCond1").click();
  check(`${where}: Bedingungen passen in die Kacheln`, !(await cut()), await cut());
  await layout("bedingungen");
  await edit.locator('.vz-group [data-type="quiet"]').click();
  await edit.locator('[data-key="addSensor"]').click();
  await p.frame.locator('.vz-sensor[data-id="binary_sensor.flur"]').click();
  await p.frame.locator(".vz-dlg").last().getByText("Übernehmen").click();
  const sub = edit.locator(".vz-group > .vz-step > .vz-tx .vz-sub");
  check(`${where}: Zusammenfassung seit dem Ende`, (await sub.textContent()) === "alle 35 Min., höchstens 2× · solange: Bewegung Flur: ruhig seit dem Programmende", await sub.textContent());
  await edit.locator('[data-id="for"]').click();
  await edit.getByLabel("Seit einer bestimmten Dauer: weniger").click();
  check(`${where}: Zusammenfassung mit Dauer`, (await sub.textContent()).endsWith("ruhig seit 25 Minuten"), await sub.textContent());
  await layout("niemand");
  await edit.locator(".vz-openstep").getByText("Fertig", { exact: true }).click();
  check(`${where}: die Gruppe bleibt offen`, await edit.getByText("Nur solange").isVisible());
  await at("addCond1").click();
  await edit.locator('.vz-group [data-type="time"]').click();
  await edit.locator(".vz-openstep").getByText("Fertig", { exact: true }).click();
  await at("addCond1").click();
  await edit.locator('.vz-group [data-type="home"]').click();
  await edit.locator('.vz-group [aria-label="Löschen: Jemand zuhause"]').click();
  await layout("offen");
  await edit.locator(".vz-group > .vz-step").getByText("Fertig", { exact: true }).click();
  await layout("fertig");
  check(`${where}: Hinweis unter der Gruppe`, (await edit.locator(".vz-again").textContent()) === "nach 35 Minuten nochmals von oben");

  // Zustand mit Dauer bei der Routine selbst
  await at("addCond").click();
  await edit.locator('[data-type="state"]').click();
  await edit.locator('[data-id="input_boolean.ferien"]').click();
  await edit.locator(".vz-openstep").last().getByText("Seit einer bestimmten Dauer", { exact: true }).click();
  check(`${where}: Zustand mit Dauer`, (await at("cond2").textContent()) === "Ferien = off, seit 30 Minuten", await at("cond2").textContent());
  await layout("zustand");

  // Schritt in der Gruppe bearbeiten und testen
  await at("step1.0").click();
  await edit.locator('[data-step="1.0"] [data-id="pip"]').click();
  await edit.locator('[data-step="1.0"] [aria-label="Testen: Ton abspielen"]').click();
  await p.frame.getByText("Schritt ausgeführt").waitFor();
  check(`${where}: Schritt in der Gruppe testen`, (await calls(p.page, "test_step"))[0].step.sound === "pip");
  await edit.getByText("Speichern").click();
  await edit.waitFor({ state: "detached" });
  const saved = (await calls(p.page, "save_routine")).at(-1).routine;
  const group = saved.steps[1];
  check(`${where}: gespeichert`, saved.steps.map((s) => s.type).join() === "push,group,remind" && group.steps.map((s) => s.type).join() === "sound,wait" && group.minutes === 35 && group.times === 2
    && JSON.stringify(group.conditions) === '[{"type":"quiet","entities":["binary_sensor.flur"],"minutes":25},{"type":"time","from":"07:00","to":"22:00"}]' && saved.conditions[2].minutes === 30, JSON.stringify(saved));

  // Vor dem Ende zählt der Start; Löschen fragt nach, weil die Schritte mitgehen
  await p.frame.locator('[aria-label="Bearbeiten: Wäsche fertig"]').click();
  await edit.waitFor();
  await at("step1").click();
  await at("cond1:0").click();
  await edit.locator('[data-id="since"]').click();
  await edit.locator('[data-id="start"]').click();
  check(`${where}: nach dem Start`, (await at("cond1:0").textContent()) === "Bewegung Flur: ruhig seit dem Start", await at("cond1:0").textContent());
  await edit.locator('.vz-group [aria-label="Löschen: Wiederholen"]').click();
  await p.frame.locator(".vz-small").getByText("Abbrechen").click();
  await says("Löschen abgebrochen", "Pushmeldung,(Ton,Warten),Erinnern");
  await edit.locator('.vz-group [aria-label="Löschen: Wiederholen"]').click();
  await p.frame.locator(".vz-small").getByText("Löschen", { exact: true }).click();
  await edit.locator(".vz-group").waitFor({ state: "detached" });
  await says("Gruppe gelöscht", "Pushmeldung,Erinnern");
  check(`${where}: keine Fehler in der Konsole`, !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}
await browser.close();
done();
