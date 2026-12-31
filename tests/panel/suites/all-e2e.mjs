// Gesamter Ablauf: Knopf im Kopf der Einstellungen, alle Routinen und Meldungen auf einem Zeitstrahl mit Herkunft, Ruhezeit, Erinnerungen, Entwurf. Die Zeiten prüft tests/test_flow.py.
import { check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const [BEN, ANNA] = ["notify.mobile_app_ben", "notify.mobile_app_anna"];
const push = (targets = [BEN]) => ({ type: "push", targets, content: [] });
const LAMP = { type: "action", entity_id: "light.kueche", service: "turn_on" };
const QUIET = { type: "quiet", entities: ["binary_sensor.waschkueche"], minutes: 0 };
const routine = (n, name, values) => ({ id: String(n).repeat(32), name, enabled: true, device_id: "d1", event: "done", minutes: 10, conditions: [], steps: [], ...values });
const END = routine("b", "Programmende <b>Waschmaschine</b>", { conditions: [{ type: "time", from: "07:00", to: "22:00" }], steps: [push(), { type: "sound", players: ["media_player.kueche"], sound: "bell", volume: 35, repeat: 1, hours: { from: "08:00", to: "20:00" } }] });
const REMINDER = routine("c", "Waschmaschine Reminder", { conditions: [{ type: "after", minutes: 15 }, QUIET], steps: [{ type: "group", minutes: 15, times: 6, conditions: [QUIET], steps: [push()] }] });
const MESSAGES = { push: true, recipients: [BEN, ANNA], remind: true, remind_minutes: 30, remind_times: 3, remind_unless: [], quiet: true, quiet_from: "22:00", quiet_to: "07:00" };

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const start = async (options = {}) => {
    const p = await open(browser, { mobile, theme: mobile ? "dark" : "light", ...options });
    p.set = (routines, values, d = {}) => p.page.evaluate(([r, v, x]) => {
      const s = window.__server; s.routines = r; s.rev += 1; Object.assign(s.devices[0], x); Object.assign(s.devices[0].options, v);
      s.states["binary_sensor.waschkueche"] = { state: "off", attributes: { friendly_name: "Bewegung Waschküche" } }; window.__publish();
    }, [routines, values, d]);
    return p;
  };
  const p = await start();
  const settings = p.frame.locator(".vz-dlg").first();
  const dlg = p.frame.locator(".vz-dlg").nth(1);
  const eyes = settings.locator(".vz-eyes");
  // Eine Zeile je Zeitpunkt: Uhrzeit|Ereignis|Herkunft+Anzahl der Schritte
  const line = () => dlg.locator(".vz-at").evaluateAll((all) => all.map((el) => [el.querySelector(".vz-time").firstChild?.textContent || "", el.querySelector(".vz-what > b")?.textContent || "", [...el.querySelectorAll(".vz-part")].map((x) => `${x.querySelector(".vz-src").textContent.slice(0, 13)}:${x.querySelectorAll(".vz-act:not(.vz-skip)").length}`).join("+")].join("|")).join(" / "));
  const at = async (name, time) => { const el = dlg.locator(`input[aria-label*="${name}"]`); await el.fill(time); await el.dispatchEvent("change"); };
  const layout = async (name) => {
    check(`${where}: ${name}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${name}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    check(`${where}: ${name}: kein Platzhalter`, !/\{\w+\}|\[object|undefined|NaN|null/.test(await dlg.textContent()), await dlg.textContent());
    await p.page.waitForTimeout(350);
    await p.page.screenshot({ path: `${outDir}all-${name}-${mobile ? "mobile" : "desktop"}.png` });
  };

  await p.set([END, REMINDER, routine("d", "Alt", { enabled: false, steps: [LAMP] })], MESSAGES, { name: "Waschmaschine" });
  await p.frame.locator('.vz-tile [title="Einstellungen"]').first().click();
  await settings.waitFor();
  // Erst messen, wenn das Fenster ganz offen ist: beim Aufgehen ist es noch leicht verkleinert
  await settings.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
  for (const tab of ["look", "routines", "push", "live"]) {
    await settings.locator(`[data-tab="${tab}"]`).click();
    const [a, b] = [await eyes.boundingBox(), await settings.locator('.vz-dh [aria-label="Schliessen"]').boundingBox()];
    check(`${where}: Knopf auf dem Reiter ${tab}, mit Abstand neben dem X`, a && Math.round(b.x - a.x - a.width) === 28 && a.width === 44 && Math.abs(a.y - b.y) < 1, JSON.stringify([a, b]));
    if (tab === "routines") {
      await p.page.waitForTimeout(500);
      await p.page.screenshot({ path: `${outDir}all-kopf-${mobile ? "mobile" : "desktop"}.png` });
    }
  }
  await settings.locator('[data-tab="routines"]').click();
  const signs = await settings.evaluate((el) => [".vz-eyes path", '[title^="Ablauf ansehen"] path'].map((x) => el.querySelector(x).getAttribute("d")));
  check(`${where}: anderes Zeichen als das Auge der Routine`, signs[0] && signs[1] && signs[0] !== signs[1]);
  // "Waschmaschine" braucht rund 7.9 em; gemessen wird der Platz, nicht der Umbruch, der von der Schrift abhängt
  for (const width of mobile ? [360, 375, 390, 430] : [820]) {
    await p.page.setViewportSize({ width, height: 844 });
    const room = await settings.evaluate((el) => { const [name, pen] = [el.querySelector(".vz-name"), el.querySelector(".vz-name .vz-ib")]; const css = getComputedStyle(pen); return (name.clientWidth - pen.offsetWidth - parseFloat(css.marginLeft) - parseFloat(css.marginRight) - (parseFloat(getComputedStyle(name).columnGap) || 0)) / parseFloat(getComputedStyle(name.querySelector("h2")).fontSize); });
    check(`${where}: Name hat im Kopf Platz bei ${width} px`, room >= 7.9, String(room));
  }
  await p.page.setViewportSize(mobile ? { width: 390, height: 844 } : { width: 1400, height: 950 });
  // Jede Routine, die eine Standardmeldung ersetzt, sagt es: in der Liste und hinter ihrem Auge
  await settings.locator('[data-tab="routines"]').click();
  const hints = await settings.locator(".vz-step").evaluateAll((all) => all.map((el) => el.querySelector(".vz-instead")?.textContent || "").join("|"));
  check(`${where}: Liste nennt die ersetzte Standardmeldung, ausgeschaltete Routinen nicht`, hints === "Ersetzt die Standardmeldung an Ben|Ersetzt die Standardmeldung an Ben|", hints);
  await settings.locator('[title^="Ablauf ansehen"]').nth(1).click();
  await dlg.waitFor();
  const skipped = await dlg.locator(".vz-at").first().locator(".vz-skip b").allTextContents();
  check(`${where}: Ablauf der Routine zeigt sie ausgegraut`, skipped.join() === "Standardmeldung an Ben,Standarderinnerung an Ben" && (await dlg.textContent()).includes("auch wenn ihre Bedingungen nicht zutreffen"), skipped.join());
  await layout("einzeln");
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  await eyes.click();
  await dlg.waitFor();
  check(`${where}: Titel und Gerät`, (await dlg.locator("h2").textContent()) === "Gesamter Ablauf" && (await dlg.locator(".vz-where").textContent()) === "Waschmaschine");
  check(`${where}: nur das Programmende ist gefragt`, (await dlg.locator('input[type="time"]:visible').count()) === 1);

  // 20:30: Meldung an Anna, Ben bekommt sie von der Routine; Ton entfällt; Erinnerungen von beiden Seiten
  await at("Programm endet", "20:30");
  const want = "20:30|Programm fertig|Meldungen:1+Programmende :1 / 20:45||Waschmaschine:1 / 21:00||Meldungen:1+Waschmaschine:1 / 21:15||Waschmaschine:1 / 21:30||Meldungen:1+Waschmaschine:1 / 21:45||Waschmaschine:0 / 07:00||Meldungen:1 / |Danach geschieht nichts mehr|";
  check(`${where}: ein Zeitstrahl mit Herkunft`, (await line()) === want, await line());
  check(`${where}: Name der Routine nie als HTML`, (await dlg.locator(".vz-src b").count()) === 0);
  const text = await dlg.textContent();
  check(`${where}: sagt, dass Ben die Meldung von der Routine bekommt`, /Standardmeldung an BenEntfällt: Dafür sorgt "Programmende <b>Waschmaschine<\/b>", "Waschmaschine Reminder"/.test(text) && /Standarderinnerung an BenEntfällt: Dafür sorgt "Waschmaschine Reminder"/.test(text));
  check(`${where}: Ruhezeit verschiebt die Erinnerung`, text.includes("Statt um 22:00: Ruhezeit 22:00 bis 07:00"), text);
  check(`${where}: Ruhezeit gilt nicht für Routinen`, text.includes("gilt nur für die Meldungen. Routinen laufen auch dann."));
  check(`${where}: wer da war, beendet nur die eine Routine`, (await dlg.locator(".vz-stops > div", { hasText: "Jemand war da" }).locator(".vz-src").allTextContents()).join() === "Waschmaschine Reminder" && (await dlg.locator(".vz-stops > div", { hasText: "Ausgeräumt" }).locator(".vz-src").count()) === 2);
  check(`${where}: ausgeschaltete Routine ist genannt`, text.includes("Ausgeschaltet, darum nicht dabei: Alt"));
  await layout("abend");
  await dlg.locator(".vz-part button").click();
  check(`${where}: Wiederholungen aufklappen`, (await line()).includes("22:00||Waschmaschine:1 / 22:15||Waschmaschine:1"), await line());

  await at("Programm endet", "23:10");
  check(`${where}: in der Ruhezeit kommt die Meldung später`, (await dlg.textContent()).includes("Die Meldung kommt erst um 07:00") && (await line()).startsWith("23:10|Programm fertig|Meldungen:0+Programmende :0") && (await line()).includes("07:00||Meldungen:1 / 07:30||Meldungen:1"), await line());
  await layout("nacht");
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });

  // Der Entwurf zählt schon vor dem Speichern
  await settings.locator('[data-tab="push"]').click();
  await settings.locator('[data-key="remind"]').click();
  await eyes.click();
  await at("Programm endet", "12:00");
  check(`${where}: ungespeicherte Änderung zählt und wird gesagt`, (await dlg.textContent()).includes("noch nicht gespeichert") && (await line()).split("Meldungen").length === 2, await line());
  await dlg.getByRole("button", { name: "Schliessen" }).last().click();
  await dlg.waitFor({ state: "detached" });
  await settings.locator('[data-key="remind"]').click();
  await eyes.click();
  check(`${where}: ohne Änderung kein Hinweis`, !(await dlg.textContent()).includes("noch nicht gespeichert"));

  // Alle vier Ereignisse, mit angenommenem Start und Knitterschutz
  await p.set([routine("1", "Start", { event: "start", steps: [push(), { type: "group", minutes: 50, times: 9, conditions: [], steps: [LAMP] }] }), routine("2", "Bald", { event: "soon", steps: [push()] }), routine("3", "Knitter", { event: "crease", steps: [push(), { ...push(), type: "remind", minutes: 600, times: 3, unless: [], hours: null }] })], { quiet: false });
  check(`${where}: fragt auch nach Start und Knitterschutz`, (await dlg.locator('input[type="time"]:visible').count()) === 3);
  const given = await dlg.locator('input[type="time"]').evaluateAll((all) => all.map((el) => el.defaultValue || el.getAttribute("value") || el.value));
  check(`${where}: Vorgaben auf die volle Stunde`, given.length === 3 && given.every((x) => /^\d\d:00$/.test(x)) && new Set(given).size === 3, given.join());
  await at("Programm startet", "10:00");
  await at("Programm endet", "12:00");
  await at("Knitterschutz", "12:30");
  check(`${where}: alle vier Ereignisse`, (await line()) === "10:00|Programm startet|Start:2 / 10:50||Start:1 / 11:40||Start:1 / 11:50||Bald:1 / 12:00|Programm fertig|Meldungen:1 / 12:30|Knitterschutz endet|Meldungen:1+Knitter:1 / 13:00||Meldungen:1 / 13:30||Meldungen:1 / 22:30||Knitter:1 / 00:00|Gilt als ausgeräumt: keine Wiederholung und keine Erinnerung mehr| / |Danach geschieht nichts mehr|", await line());
  await layout("alle");
  await p.set([], { push: false });
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  await p.page.keyboard.press("Escape");
  await settings.waitFor({ state: "detached" });
  await p.frame.locator('.vz-tile [title="Einstellungen"]').first().click();
  await eyes.click();
  check(`${where}: nichts eingerichtet`, (await dlg.textContent()).includes("noch nichts eingerichtet") && !(await dlg.locator(".vz-at").count()));
  const errors = p.errors.filter(Boolean);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join("; "));
  await p.ctx.close();

  const en = await start({ lang: "en" });
  await en.set([END, REMINDER], MESSAGES);
  await en.frame.locator('.vz-tile [title="Settings"]').first().click();
  await en.frame.locator(".vz-eyes").click();
  await en.frame.locator(".vz-at").first().waitFor();
  check(`${where}: englisch, nichts ragt hinaus`, !(await overflow(en.frame)) && /Complete sequence/.test(await en.frame.locator(".vz-dlg").nth(1).textContent()));
  await en.ctx.close();
}
await browser.close();
done();
