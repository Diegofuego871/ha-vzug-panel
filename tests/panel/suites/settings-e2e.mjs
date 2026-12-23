// Einstellungen: Vorschau, Reiter, Speichern, Rückfrage vor dem Verwerfen, fehlende Empfänger, Fehler.
import { calls, check, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of [false, true]) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const dlg = p.frame.locator(".vz-dlg").first();
  const gear = (n) => p.frame.locator(".vz-tile").nth(n).locator('[title="Einstellungen"]').click();
  const layout = async (name) => {
    check(`${where}: ${name}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${name}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    await p.page.waitForTimeout(350);
    await p.page.screenshot({ path: `${outDir}settings-${name}-${mobile ? "mobile" : "desktop"}.png` });
  };
  await gear(2);
  await dlg.waitFor();
  check(`${where}: Vorschau zeigt im Ruhezustand einen Lauf`, (await dlg.locator(".vz-tile .vz-big").textContent()).startsWith("0:42"));
  await dlg.locator('[data-key="animation"]').click();
  check(`${where}: Animation aus wirkt sofort in der Vorschau`, (await dlg.locator(".vz-tile .vz-spin").evaluate((el) => getComputedStyle(el).animationName)) === "none");
  await dlg.locator('[data-id="#db2777"]').click();
  check(`${where}: Farbe wirkt sofort in der Vorschau`, (await dlg.locator(".vz-tile .vz-arc").evaluate((el) => getComputedStyle(el).stroke)) === "rgb(219, 39, 119)");
  await dlg.locator('[data-id="other"]').click();
  await layout("anzeige");
  await dlg.locator('[data-tab="done"]').click();
  await layout("fertig");
  await dlg.locator('[data-tab="push"]').click();
  await dlg.locator('[data-key="push"]').click();
  await dlg.locator('[data-tab="look"]').click();
  await dlg.getByText("Speichern").click();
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
  await dlg.locator('[data-key="remind"]').click();
  await dlg.locator('[aria-label="Erinnern: mehr"]').click();
  await dlg.locator('[data-key="quiet"]').click();
  await dlg.locator('[aria-label="Ruhe von"]').fill("21:30");
  await dlg.locator('[aria-label="Ruhe von"]').blur();
  // Zeitfelder im 12-Stunden-Format brauchen am meisten Platz
  check(`${where}: Zeitfeld zeigt die ganze Zeit`, (await dlg.locator('[aria-label="Ruhe von"]').evaluate((el) => el.clientWidth)) >= 148);
  await layout("meldungen");
  await dlg.locator('[data-tab="live"]').click();
  await dlg.locator('[data-key="live"]').click();
  check(`${where}: Live nur für Telefone`, (await dlg.locator(".vz-extra .vz-section").first().locator(".vz-chip").count()) === 2);
  await dlg.locator('[data-id="notify.mobile_app_anna"]').click();
  await dlg.locator('[data-id="time"]').click();
  await dlg.locator('[data-id="ack"]').click();
  await layout("live");
  // Ein neuer Stand vom Server darf den Entwurf nicht überschreiben
  await p.page.evaluate("window.__publish()");
  await p.page.evaluate('window.__server.fail.save_device = "unknown_error"');
  await dlg.getByText("Speichern").click();
  await p.frame.getByText("Das hat nicht geklappt").waitFor();
  check(`${where}: nach einem Fehler bleibt der Entwurf offen`, await dlg.isVisible());
  await p.page.evaluate("window.__server.fail = {}");
  await dlg.getByText("Speichern").click();
  await dlg.waitFor({ state: "detached" });
  const { options } = (await calls(p.page, "save_device")).at(-1);
  const want = { kind: "other", animation: false, show_end: true, show_usage: true, color: "#db2777", push: true, recipients: ["notify.mobile_app_ben"], remind: true, remind_minutes: 35, quiet: true, quiet_from: "21:30", quiet_to: "07:00", live: true, live_recipients: ["notify.mobile_app_anna"], live_style: "time", live_keep: "ack", paused: false };
  check(`${where}: alles gespeichert`, JSON.stringify(options) === JSON.stringify(want), JSON.stringify(options));

  await gear(1);
  await dlg.locator('[data-tab="push"]').click();
  check(`${where}: verschwundener Empfänger ist sichtbar und abwählbar`, (await dlg.locator(".vz-missing").textContent()) === "notify.weg (nicht gefunden)");
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  await gear(1);
  await dlg.getByText("Maschine pausieren").click();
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
  const errors = p.errors.filter(Boolean);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join("; "));
  await p.ctx.close();
}
await browser.close();
done();
