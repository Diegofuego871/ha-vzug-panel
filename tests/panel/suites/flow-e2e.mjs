// Ablauf einer Routine: Auge in der Liste, Zeitstrahl mit Uhrzeiten, Entfallenes, Wiederholungen, andere Annahme. Die Zeiten selbst prüft tests/test_flow.py.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const PUSH = { type: "push", targets: ["notify.mobile_app_ben"], message: "" };
const SOUND = { type: "sound", players: ["media_player.kueche"], sound: "bell", volume: 35, repeat: 2, hours: { from: "08:00", to: "20:00" } };
const QUIET = { type: "quiet", entities: ["binary_sensor.waschkueche"], minutes: 0 };
const LAUNDRY = { name: "Waschküche <b>leer</b>", event: "done", conditions: [{ type: "after", minutes: 15 }, QUIET], steps: [{ type: "group", minutes: 15, times: 2, conditions: [QUIET], steps: [SOUND, PUSH] }] };

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const set = (values) => p.page.evaluate((v) => { const s = window.__server; Object.assign(s.routines[0], v); s.rev += 1; s.states["binary_sensor.waschkueche"] = { state: "off", attributes: { friendly_name: "Bewegung Waschküche" } }; window.__publish(); }, values);
  const dlg = p.frame.locator(".vz-dlg").last();
  const line = () => dlg.locator(".vz-at").evaluateAll((all) => all.map((el) => `${el.querySelector(".vz-time").firstChild?.textContent || ""}|${el.querySelector(".vz-what").firstChild.textContent}`));
  const layout = async (name) => {
    check(`${where}: ${name}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${name}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    check(`${where}: ${name}: kein Platzhalter und kein Objekt als Text`, !/\{\w+\}|\[object|undefined|NaN|null/.test(await dlg.textContent()), await dlg.textContent());
    await p.page.waitForTimeout(350);
    await p.page.screenshot({ path: `${outDir}flow-${name}-${mobile ? "mobile" : "desktop"}.png` });
  };
  const at = async (time) => { await dlg.locator('input[type="time"]').fill(time); await dlg.locator('input[type="time"]').dispatchEvent("change"); };

  await set(LAUNDRY);
  await p.frame.locator(".vz-routines").click();
  await p.frame.locator('[title^="Ablauf ansehen"]').first().waitFor();
  await p.page.waitForTimeout(350);
  await p.page.screenshot({ path: `${outDir}flow-liste-${mobile ? "mobile" : "desktop"}.png` });
  const before = (await p.page.evaluate("window.__server.calls.length"));
  await p.frame.locator('[title^="Ablauf ansehen"]').first().click();
  await dlg.locator(".vz-at").first().waitFor();
  const start = await dlg.locator('input[type="time"]').inputValue();
  const off = await p.page.evaluate((time) => { const [h, m] = new Date(window.__server.devices[0].end).toLocaleTimeString("sv", { hour: "2-digit", minute: "2-digit", timeZone: window.__panel.hass.config?.time_zone }).split(":").map(Number); const gap = Math.abs(h * 60 + m - parseInt(time, 10) * 60); return Math.min(gap, 1440 - gap); }, start);
  check(`${where}: Annahme ist die volle Stunde beim erwarteten Ende`, /^\d\d:00$/.test(start) && off <= 30, `${start} ${off}`);
  check(`${where}: Name nie als HTML`, (await dlg.locator("h2").textContent()).includes("<b>leer</b>"));
  await at("19:40");
  check(`${where}: Zeitstrahl`, (await line()).join(" / ") === "19:40|Programm fertig / |15 Minuten warten / 19:55|Erste Meldung / |15 Minuten warten / 20:10|1. Wiederholung / |15 Minuten warten / 20:25|2. Wiederholung / |Ende der Routine", (await line()).join(" / "));
  check(`${where}: Ton nach 20 Uhr entfällt`, (await dlg.locator(".vz-skip").count()) === 2 && (await dlg.locator(".vz-act").count()) === 6 && /Entfällt: nur/.test(await dlg.locator(".vz-skip small").first().textContent()));
  check(`${where}: erste Meldung und Erinnerung im Wortlaut`, (await dlg.locator(".vz-act small").nth(1).textContent()).startsWith('"Die Wäsche ist fertig."') && (await dlg.locator(".vz-act small").last().textContent()) === '"Wartet noch aufs Ausräumen."');
  check(`${where}: nennt, was geprüft wird`, /seit 19:40 niemand da war: Bewegung Waschküche/.test(await dlg.locator(".vz-check").first().textContent()), await dlg.locator(".vz-check").first().textContent());
  check(`${where}: nennt, was vorzeitig beendet`, /Keine weitere Meldung, sobald.*Bewegung Waschküche.*Ausgeräumt.*nächste Programm/.test(await dlg.locator(".vz-stops").textContent()));
  await layout("waschkueche");

  await set({ ...LAUNDRY, steps: [{ ...LAUNDRY.steps[0], times: 20 }, PUSH] });
  await dlg.locator(".vz-at button").waitFor();
  check(`${where}: viele Wiederholungen sind zusammengefasst`, (await line()).length === 12 && /^17 weitere, zuletzt um 00:55$/.test((await dlg.locator(".vz-at button").textContent()).trim()), (await dlg.locator(".vz-at button").textContent()));
  check(`${where}: Schritt danach läuft auf jeden Fall`, /Keine Wiederholung mehr, sobald.*laufen trotzdem weiter/.test(await dlg.locator(".vz-stops").textContent()));
  await layout("viele");
  await dlg.locator(".vz-at button").click();
  check(`${where}: auf Wunsch alle`, (await line()).length === 45, String((await line()).length));

  await set({ event: "done", conditions: [{ type: "time", from: "07:00", to: "22:00" }, { type: "home" }], steps: [PUSH, { type: "wait", minutes: 30 }, { ...PUSH, type: "remind", minutes: 30, times: 2, unless: [], hours: { from: "07:00", to: "21:00" } }] });
  await at("20:15");
  check(`${where}: Erinnerung wartet auf ihre Zeit`, (await line()).some((x) => /wartet bis 07:00/.test(x)) && (await line()).some((x) => x === "07:00|1. Erinnerung"), (await line()).join(" / "));
  check(`${where}: zwei Wartezeiten sind eine`, (await line())[1] === "|1:00 Std. warten", (await line())[1]);
  await layout("erinnern");
  await at("23:00");
  check(`${where}: ausserhalb der Zeit läuft sie nicht`, (await line()).length === 2 && /läuft die Routine nicht/.test(await dlg.locator(".vz-no").textContent()) && !(await dlg.locator(".vz-stops").count()));
  await layout("ausserhalb");

  const LAMP = { type: "action", entity_id: "light.kueche", service: "turn_on" };
  await set({ event: "soon", minutes: 10, enabled: false, conditions: [{ type: "state", entity_id: "input_boolean.ferien", state: "off", since: false, minutes: 5 }, { ...QUIET, minutes: 20 }], steps: [{ type: "group", minutes: 4, times: 5, conditions: [], steps: [PUSH] }, LAMP] });
  await at("12:00");
  check(`${where}: vor dem Ende, bis zum Ende`, (await line())[0] === "11:50|Programm bald fertig" && (await dlg.locator(".vz-act small").allTextContents()).slice(0, 3).join() === '"In 10 Min. fertig.","In 6 Min. fertig.","In 2 Min. fertig."' && (await dlg.textContent()).includes("keine Wiederholung mehr"), (await line()).join(" / "));
  check(`${where}: ausgeschaltet wird gesagt`, (await dlg.textContent()).includes("Diese Routine ist ausgeschaltet"));
  await layout("bald");
  for (const event of ["start", "crease"]) {
    await set({ event, enabled: true, conditions: [{ type: "after", minutes: 20 }, QUIET, { type: "state", entity_id: "input_boolean.ferien", state: "off", since: true, minutes: 0 }], steps: [PUSH, { ...PUSH, type: "remind", minutes: 30, times: 2, unless: [] }, LAMP] });
    await layout(event);
  }
  check(`${where}: Ansehen ruft den Server nie`, (await p.page.evaluate("window.__server.calls.length")) === before);
  await dlg.getByRole("button", { name: "Bearbeiten", exact: true }).click();
  await p.frame.locator(".vz-dlg .vz-flow").last().waitFor({ timeout: 4000 });
  await p.page.keyboard.press("Escape");
  const errors = p.errors.filter(Boolean);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join("; "));
  await p.ctx.close();

  const en = await open(browser, { mobile, lang: "en" });
  await en.page.evaluate((v) => { Object.assign(window.__server.routines[0], v); window.__server.rev += 1; window.__publish(); }, LAUNDRY);
  await en.frame.locator(".vz-routines").click();
  await en.frame.locator('[title^="View sequence"]').first().click();
  await en.frame.locator(".vz-dlg").last().locator(".vz-at").first().waitFor();
  check(`${where}: englisch, nichts ragt hinaus`, !(await overflow(en.frame)) && /Repetition 2/.test(await en.frame.locator(".vz-dlg").last().textContent()));
  await en.page.waitForTimeout(350);
  await en.page.screenshot({ path: `${outDir}flow-en-${mobile ? "mobile" : "desktop"}.png` });
  await en.ctx.close();
}
await browser.close();
done();
