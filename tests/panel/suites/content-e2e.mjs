// Inhalt einer Meldung in Routinen: Vorschau im Schritt, Popup mit Textfeld und Bausteinen, Cursor, Restlaufzeit, Automatik, Verwerfen. Die Texte prüft tests/test_content.py.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const BEN = "notify.mobile_app_ben";
const push = (content = []) => ({ type: "push", targets: [BEN], content, hours: null });
// Baustein ziehen, mit Maus oder Finger; at: Stelle im Fenster, ohne drop bleibt er in der Luft
const drag = async (p, mobile, from, at, drop = true) => {
  // Ein eben abgelegter Baustein fliegt noch an seinen Platz
  await from.evaluate((el) => Promise.all(el.parentNode.getAnimations({ subtree: true }).map((a) => a.finished.catch(() => {}))));
  const a = await from.boundingBox();
  const [x, y] = [a.x + a.width / 2, a.y + a.height / 2];
  const cdp = mobile && (await p.page.context().newCDPSession(p.page));
  const fire = (type, px, py) => (mobile ? cdp.send("Input.dispatchTouchEvent", { type: `touch${type}`, touchPoints: type === "End" ? [] : [{ x: px, y: py }] }) : type === "Move" ? p.page.mouse.move(px, py) : p.page.mouse[type === "Start" ? "down" : "up"]());
  if (!mobile) await p.page.mouse.move(x, y);
  await fire("Start", x, y);
  for (let i = 1; i <= 6; i += 1) await fire("Move", x + ((at.x - x) * i) / 6, y + ((at.y - y) * i) / 6);
  if (drop) await fire("End");
  return () => fire("End");
};
const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const layout = async (name) => {
    check(`${where}: ${name}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
    check(`${where}: ${name}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
    await p.page.waitForTimeout(350);
    await p.page.screenshot({ path: `${outDir}content-${name}-${mobile ? "mobile" : "desktop"}.png` });
  };
  await p.page.evaluate((steps) => {
    const s = window.__server;
    Object.assign(s.devices[0], { name: "Waschmaschine", energy: "0.6", water: "89", last_program: "Bunt <b>40</b>" });
    Object.assign(s.devices[0].options, { push_details: ["program", "water"], others: true, others_all: true });
    s.routines = [{ id: "a".repeat(32), name: "Ende", enabled: true, device_id: "d1", event: "done", minutes: 10, conditions: [], steps }];
    s.rev += 1;
    window.__publish();
  }, [push(), { type: "remind", targets: [BEN], content: ["Bitte!"], minutes: 30, times: 3, unless: [], hours: null }]);
  await p.frame.locator('.vz-tile [title="Einstellungen"]').first().click();
  await p.frame.locator('[data-tab="routines"]').click();
  await p.frame.locator('.vz-dlg [title="Bearbeiten: Ende"]').click();
  const editor = p.frame.locator(".vz-dlg").nth(1);
  const popup = p.frame.locator(".vz-dlg").nth(2);
  const field = popup.locator(".vz-said");
  const text = (box) => box.locator(".vz-note .vz-tx > span").innerText();
  const add = (key) => popup.locator(`[data-add="${key}"]`).click();
  await editor.locator('[data-key="step0"]').click();
  // Kurz vor Mitternacht steht der nächste Tag dabei
  const AUTO = /^Die Wäsche ist fertig\. Bunt <b>40<\/b>, 89 l\.\nTumbler: noch 23 Min\. \((?:\d+\. \S+, )?\d\d:\d\d\)\nGeschirrspüler: noch 1:05 Std\. \((?:\d+\. \S+, )?\d\d:\d\d\)$/;
  check(`${where}: Schritt zeigt die Automatik samt Restlaufzeit`, AUTO.test(await text(editor)) && (await editor.textContent()).includes('Standard: folgt den Einstellungen im Reiter "Meldungen"'), await text(editor));
  await layout("schritt");
  await editor.locator('[data-key="content"]').click();
  await popup.waitFor();
  check(`${where}: Popup öffnet mit der Automatik als Bausteinen`, (await field.innerText()).replace(/\s+/g, " ").trim() === "Fertig-Satz Programm , Wasser . Restlaufzeit anderer Geräte" && AUTO.test(await text(popup)), await field.innerText());
  check(`${where}: Automatik lässt sich nicht nochmals setzen`, await popup.getByRole("button", { name: "Auf Standard zurücksetzen" }).isDisabled());
  check(`${where}: Name des Programms nie als HTML`, !(await popup.locator(".vz-note b b, .vz-note span b").count()));

  // Ziehen: Reihenfolge, Abbruch, neue Zeile. Gemessen wird erst nach der Öffnungsanimation
  await popup.evaluate((el) => Promise.all(el.getAnimations({ subtree: true }).map((a) => a.finished.catch(() => {}))));
  const tok = (name) => field.locator(".vz-tok", { hasText: name }).first();
  const beside = async (name, side) => { const b = await tok(name).boundingBox(); return { x: side === "left" ? b.x + 3 : b.x + b.width - 3, y: b.y + b.height / 2 }; };
  await drag(p, mobile, tok("Wasser"), await beside("Programm", "left"));
  check(`${where}: Baustein gezogen, Komma und Abstand stimmen`, (await text(popup)).startsWith("Die Wäsche ist fertig. 89 l, Bunt <b>40</b>.\nTumbler"), await text(popup));
  const release = await drag(p, mobile, tok("Fertig-Satz"), await beside("Programm", "right"), false);
  check(`${where}: beim Ziehen zeigt ein Strich die Stelle`, (await popup.locator(".vz-caret").isVisible()) && (await p.frame.locator(".vz-ghost").isVisible()));
  const [stroke, ghost] = [await popup.locator(".vz-caret").boundingBox(), await p.frame.locator(".vz-ghost").boundingBox()];
  check(`${where}: der gezogene Baustein verdeckt den Strich nicht`, ghost.y + ghost.height <= stroke.y + 6, JSON.stringify([stroke, ghost]));
  await p.page.screenshot({ path: `${outDir}content-ziehen-${mobile ? "mobile" : "desktop"}.png` });
  await p.page.keyboard.press("Escape");
  // Losgelassen wird erst später: auch dieser Klick darf nichts öffnen
  await p.page.waitForTimeout(300);
  await release();
  check(`${where}: Escape bricht nur das Ziehen ab`, (await popup.isVisible()) && !(await p.frame.locator(".vz-ghost").count()) && !(await popup.locator(".vz-caret").isVisible()) && (await text(popup)).startsWith("Die Wäsche ist fertig. 89 l, Bunt"), await text(popup));
  check(`${where}: nach dem Ziehen öffnet sich keine Option`, !(await popup.locator(".vz-opt").count()));
  const box = await field.boundingBox();
  await drag(p, mobile, tok("Programm"), { x: box.x + 40, y: box.y + box.height - 6 });
  check(`${where}: unter den Text gezogen gibt eine neue Zeile`, /\nGeschirrspüler: [^\n]*\nBunt <b>40<\/b>$/.test(await text(popup)) && (await text(popup)).startsWith("Die Wäsche ist fertig. 89 l.\n"), await text(popup));
  await drag(p, mobile, tok("Programm"), await beside("Wasser", "left"));
  await tok("Wasser").click();
  check(`${where}: Antippen zeigt weiterhin die Optionen`, (await popup.locator(".vz-opt b").textContent()) === "Wasser");
  // Ein markierter Baustein bestimmt die Stelle und bleibt dabei markiert
  const status = () => popup.locator(".vz-status").textContent();
  check(`${where}: eigener Inhalt sagt, dass der Reiter nicht mehr gilt`, (await status()) === 'Eigener Inhalt: Änderungen im Reiter "Meldungen" gelten hier nicht mehr', await status());
  await add("duration");
  await add("energy");
  check(`${where}: Bausteine kommen vor den markierten`, (await text(popup)).startsWith("Die Wäsche ist fertig. Bunt <b>40</b> 1:52 Std. 0,6 kWh 89 l.\n") && (await popup.locator(".vz-tok.vz-on").textContent()) === "Wasser", await text(popup));
  await tok("Wasser").click();
  check(`${where}: nochmals antippen hebt die Markierung auf`, !(await popup.locator(".vz-on, .vz-opt").count()));
  await tok("Dauer").click();
  await add("others");
  check(`${where}: Restlaufzeit vor dem markierten steht auf eigener Zeile`, /Bunt <b>40<\/b>\nTumbler: [^\n]*\nGeschirrspüler: [^\n]*\n1:52 Std\. 0,6/.test(await text(popup)), await text(popup));
  await layout("markiert");
  await popup.getByRole("button", { name: "Auf Standard zurücksetzen" }).click();
  check(`${where}: Standard sagt, dass er dem Reiter folgt`, (await status()) === 'Standard: folgt den Einstellungen im Reiter "Meldungen"', await status());
  check(`${where}: Automatik stellt die Reihenfolge wieder her`, AUTO.test(await text(popup)), await text(popup));

  // Baustein am Cursor, Tastatur bleibt beim Feld
  await field.press("ControlOrMeta+Home");
  await p.page.keyboard.type("Hallo ");
  await add("duration");
  await p.page.keyboard.type("lang. ");
  check(`${where}: Baustein landet am Cursor, danach geht es dort weiter`, (await text(popup)).startsWith("Hallo 1:52 Std. lang. Die Wäsche ist fertig. Bunt"), await text(popup));
  await p.page.keyboard.press("Enter");
  check(`${where}: neue Zeile`, (await text(popup)).startsWith("Hallo 1:52 Std. lang.\nDie Wäsche"), await text(popup));
  await p.page.keyboard.press("Enter");
  check(`${where}: leere Zeile bleibt`, (await text(popup)).startsWith("Hallo 1:52 Std. lang.\n\nDie Wäsche"), await text(popup));
  await p.page.keyboard.press("Backspace");
  check(`${where}: Rücktaste nimmt die leere Zeile zurück`, (await text(popup)).startsWith("Hallo 1:52 Std. lang.\nDie Wäsche"), await text(popup));
  await p.page.keyboard.press("ControlOrMeta+End");
  await p.page.keyboard.press("Enter");
  await p.page.keyboard.type("Ende");
  check(`${where}: neue Zeile ganz am Schluss`, (await text(popup)).endsWith(")\nEnde"), await text(popup));
  for (let i = 0; i < 5; i += 1) await p.page.keyboard.press("Backspace");
  await p.page.keyboard.press("Backspace");
  check(`${where}: Rücktaste löscht den Baustein am Ende`, !(await text(popup)).includes("Tumbler"), await text(popup));
  // Einfügen nur als Text, auch über eine Auswahl
  await field.press("ControlOrMeta+a");
  await field.evaluate((el) => { const data = new DataTransfer(); data.setData("text/plain", "Neu <i>x</i>"); data.setData("text/html", "<b>Fett</b>"); el.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true })); });
  check(`${where}: Eingefügtes nur als Text, Auswahl ersetzt`, (await text(popup)) === "Neu <i>x</i>" && !(await field.locator("i, b, .vz-tok").count()), await text(popup));
  await p.page.keyboard.press("ControlOrMeta+b");
  await p.page.keyboard.type("!");
  check(`${where}: keine Formate`, !(await field.locator("b, strong, [style*=weight]").count()) && (await text(popup)) === "Neu <i>x</i>!");
  // Ohne Cursor im Feld: an die letzte Stelle
  await popup.locator("h2").click();
  await add("energy");
  check(`${where}: ohne Cursor an die letzte Stelle, mit Abstand`, (await text(popup)) === "Neu <i>x</i>! 0,6 kWh", await text(popup));

  // Restlaufzeit: alle oder gewählte Geräte
  await add("others");
  check(`${where}: Restlaufzeit beginnt auf einer neuen Zeile`, (await text(popup)).startsWith("Neu <i>x</i>! 0,6 kWh\nTumbler: noch 23"), await text(popup));
  await field.locator(".vz-tok").last().click();
  const option = popup.locator(".vz-opt");
  const pressed = () => option.locator('[aria-pressed="true"]').allTextContents().then((all) => all.join());
  check(`${where}: Restlaufzeit gilt zuerst für alle, das eigene Gerät fehlt`, (await pressed()) === "Alle Geräte" && (await option.locator(".vz-chip").allTextContents()).join() === "Alle Geräte,Tumbler,Geschirrspüler", await pressed());
  await option.locator('[data-id="d3"]').click();
  check(`${where}: nur das gewählte Gerät`, (await pressed()) === "Geschirrspüler" && !(await text(popup)).includes("Tumbler") && (await text(popup)).includes("Geschirrspüler: noch"), await text(popup));
  await layout("popup");
  await option.locator('[data-id="d3"]').click();
  check(`${where}: keines gewählt heisst alle`, (await pressed()) === "Alle Geräte");
  await option.locator('[data-id="d2"]').click();
  // Läuft es gerade, steht die echte Zeit da
  await p.page.evaluate(() => { const d = window.__server.devices[1]; d.phase = "running"; d.end = new Date(Date.now() + 40 * 60000 + 5000).toISOString(); window.__publish(); });
  await field.locator(".vz-tok").first().click();
  check(`${where}: Baustein erklärt sich`, (await option.textContent()).includes("Zum Beispiel 0,6 kWh"), await option.textContent());
  await option.locator('[title="Löschen: Strom"]').click();
  check(`${where}: Baustein entfernen, laufendes Gerät mit echter Zeit`, /^Neu <i>x<\/i>! +Tumbler: noch 40 Min\. \((?:\d+\. \S+, )?\d\d:\d\d\)$/.test((await text(popup)).replace(/\s+/g, " ")), await text(popup));

  // Verwerfen fragt nach; Übernehmen schreibt in den Entwurf
  await p.page.keyboard.press("Escape");
  await p.frame.getByText("Änderungen verwerfen?").waitFor();
  await p.frame.locator(".vz-dlg").nth(3).getByRole("button", { name: "Abbrechen" }).click();
  await popup.getByRole("button", { name: "Übernehmen" }).click();
  await popup.waitFor({ state: "detached" });
  check(`${where}: Schritt zeigt den eigenen Inhalt`, (await text(editor)).startsWith("Neu <i>x</i>!") && (await editor.textContent()).includes("Eigener Inhalt, nur für diesen Schritt"));
  check(`${where}: Zusammenfassung nennt Bausteine beim Namen`, (await editor.locator('[data-step="0"] .vz-tx .vz-sub').first().textContent()).includes("[Restlaufzeit anderer Geräte]"), await editor.locator('[data-step="0"] .vz-tx .vz-sub').first().textContent());
  await editor.locator('[data-step="0"] [title="Testen: Pushmeldung"]').click();
  await p.frame.locator(".vz-toast").waitFor();
  const tested = (await calls(p.page, "test_step")).at(-1);
  check(`${where}: Test schickt Inhalt und Ereignis`, tested.event === "done" && tested.step.content.at(-1).devices.join() === "d2", JSON.stringify(tested));

  await p.page.evaluate(() => { window.__server.fail.test_step = { code: "test_failed", translation_domain: "vzug_panel", translation_key: "test_timeout", translation_placeholders: { action: "notify.<b>weg</b>", count: "10" } }; });
  await editor.locator('[data-step="0"] [title="Testen: Pushmeldung"]').click();
  await p.frame.locator(".vz-toast.vz-error").waitFor();
  check(`${where}: ein misslungener Test nennt Aktion und Grund`, (await p.frame.locator(".vz-toast span").last().textContent()) === "notify.<b>weg</b> hat innert 10 Sekunden nicht geantwortet. Vielleicht kommt der Test noch an.", await p.frame.locator(".vz-toast").textContent());
  await p.page.evaluate(() => { window.__server.fail = {}; });
  const [ready, form] = [await editor.locator('[data-step="0"] .vz-atend button').boundingBox(), await editor.locator('[data-step="0"] .vz-form').boundingBox()];
  check(`${where}: "Fertig" steht rechts`, Math.abs(ready.x + ready.width - form.x - form.width) < 24 && ready.x > form.x + form.width / 2, JSON.stringify([ready, form]));

  // Vor dem Ende: anderer Satz, andere Bausteine; was noch nicht bekannt ist, ist durchgestrichen
  await editor.locator('[data-key="content"]').click();
  await add("energy");
  await popup.getByRole("button", { name: "Übernehmen" }).click();
  await popup.waitFor({ state: "detached" });
  await editor.locator('[data-id="start"]').click();
  if (!(await editor.locator('[data-key="content"]').count())) await editor.locator('[data-key="step0"]').click();
  check(`${where}: Vorschau folgt dem Ereignis`, !(await text(editor)).includes("kWh"), await text(editor));
  await editor.locator('[data-key="content"]').click();
  check(`${where}: Bausteine passend zum Start`, (await popup.locator("[data-add]").evaluateAll((all) => all.map((el) => el.dataset.add).join())) === "sentence,name,program,time,left,others", await popup.locator("[data-add]").evaluateAll((all) => all.map((el) => el.dataset.add).join()));
  check(`${where}: Strom ist durchgestrichen`, (await field.locator(".vz-gone").allTextContents()).join() === "Strom");
  await layout("start");
  await popup.getByRole("button", { name: "Auf Standard zurücksetzen" }).click();
  check(`${where}: zurück zur Automatik`, (await text(popup)) === "Gestartet.", await text(popup));
  await popup.getByRole("button", { name: "Übernehmen" }).click();
  await popup.waitFor({ state: "detached" });
  await editor.locator('[data-id="done"]').click();

  // Erinnern: eigener Satz, zu lang, leer
  await editor.locator('[data-key="step1"]').click();
  check(`${where}: Erinnerung zeigt ihren Text`, (await text(editor)) === "Bitte!", await text(editor));
  await editor.locator('[data-key="content"]').click();
  await field.fill("x".repeat(501));
  await popup.getByRole("button", { name: "Übernehmen" }).click();
  check(`${where}: zu langer Text wird abgelehnt`, (await p.frame.locator(".vz-toast").textContent()).includes("höchstens 500 Zeichen") && (await popup.isVisible()));
  await field.fill("");
  check(`${where}: leer heisst Automatik`, (await text(popup)) === "Wartet noch aufs Ausräumen.", await text(popup));
  await popup.getByRole("button", { name: "Übernehmen" }).click();
  await popup.waitFor({ state: "detached" });
  await editor.getByRole("button", { name: "Speichern" }).click();
  await editor.waitFor({ state: "detached" });
  const saved = (await calls(p.page, "save_routine")).at(-1).routine;
  check(`${where}: gespeichert wird die Automatik als leer`, saved.steps.every((s) => Array.isArray(s.content) && !s.content.length && !("message" in s)), JSON.stringify(saved.steps));
  // Ablauf-Ansicht: Bausteine beim Namen statt erfundener Werte
  await p.page.evaluate(() => { const s = window.__server; s.routines[0].steps[0].content = ["Fertig: ", { key: "program" }, ".\n", { key: "others", devices: ["*"] }]; s.rev += 1; window.__publish(); });
  await p.frame.locator('.vz-dlg [title^="Ablauf ansehen"]').click();
  check(`${where}: Ablauf zeigt den eigenen Inhalt`, (await p.frame.locator(".vz-dlg").nth(1).locator(".vz-act small").first().textContent()) === '"Fertig: [Programm]. [Restlaufzeit anderer Geräte]"', await p.frame.locator(".vz-dlg").nth(1).locator(".vz-act small").first().textContent());
  check(`${where}: keine Fehler in der Konsole`, !p.errors.filter(Boolean).length, p.errors.join("; "));
  await p.ctx.close();
}
await browser.close();
done();
