// Kacheln: Zustände, Trommel, Nachführen, Leerzustände, Fehler, Sprache, Design; Desktop und Handy.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const tile = (n) => p.frame.locator(".vz-tile").nth(n);
  const text = async (n, part) => (await tile(n).locator(part).textContent()).trim();
  check(`${where}: drei Kacheln`, (await p.frame.locator(".vz-tile").count()) === 3);
  check(`${where}: Name nie als HTML`, (await text(0, "h3")) === "Waschmaschine <b>EG</b>");
  check(`${where}: Restzeit`, (await text(0, ".vz-big")) === "0:42Std.", await text(0, ".vz-big"));
  check(`${where}: Ende und Programm`, /Fertig um (?:\d+\. \S+, )?\d\d:\d\d40 °C Buntwäsche/.test(await text(0, ".vz-info")), await text(0, ".vz-info"));
  check(`${where}: Knitterschutz ist fertig`, (await text(1, ".vz-state")) === "Knitterschutz" && (await text(1, ".vz-big")) === "Fertig");
  check(`${where}: Hinweis der Maschine`, (await text(2, ".vz-notice")) === "Bitte Glanzmittel nachfüllen" && !(await tile(1).locator(".vz-notice").isVisible()));
  check(`${where}: "Ausgeräumt" nur wenn fertig`, !(await tile(0).getByText("Ausgeräumt").isVisible()) && (await tile(1).getByText("Ausgeräumt").isVisible()));
  const holed = await p.frame.locator(".vz-drum").evaluateAll((all) => all.map((el) => [...el.querySelectorAll("svg > circle, svg > rect")].filter((c) => getComputedStyle(c).fill === "none").length).join());
  check(`${where}: Gehäuse der Maschinen ist gefüllt`, holed === "0,0,0", holed);
  const angle = () => tile(0).locator(".vz-spin").evaluate((el) => getComputedStyle(el).transform);
  const first = await angle();
  await p.page.waitForTimeout(250);
  check(`${where}: Trommel dreht sich`, first !== (await angle()));
  check(`${where}: ausgeschaltete Maschine steht`, (await tile(2).locator(".vz-spin").evaluate((el) => getComputedStyle(el).animationName)) === "none");
  const bg = await tile(0).evaluate((el) => getComputedStyle(el).backgroundImage);
  check(`${where}: Farben von Home Assistant`, bg.endsWith(mobile ? "rgb(28, 28, 28) 70%)" : "rgb(255, 255, 255) 70%)"), bg);
  check(`${where}: Menüknopf nur schmal`, (await p.frame.locator(".vz-menu").isVisible()) === mobile);
  const add = p.frame.locator(".vz-add");
  check(`${where}: Gerät hinzufügen`, (await add.isVisible()) && (await add.getAttribute("href")).endsWith("?domain=vzug_panel") && (await add.getAttribute("aria-label")) === "Gerät hinzufügen");
  check(`${where}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
  check(`${where}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
  // Home Assistant setzt hass bei jeder Änderung im ganzen Haus: die Beschriftungen im Kopf ändern sich dabei nicht
  const head = await p.page.evaluate((mobile) => {
    const panel = window.__panel;
    const el = panel.shadowRoot.querySelector(".vz-head");
    const all = () => [el.querySelector("h1").textContent, el.querySelector(".vz-ready").textContent, ...[...el.querySelectorAll(".vz-ib")].map((x) => `${x.title}=${x.getAttribute("aria-label")}`), el.querySelector(".vz-menu").hidden].join();
    const watcher = new el.ownerDocument.defaultView.MutationObserver(() => {});
    watcher.observe(el, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["title", "aria-label"] });
    for (let i = 0; i < 5; i += 1) panel.hass = window.__hass(window.__server.language);
    const changes = watcher.takeRecords().length;
    watcher.disconnect();
    const out = [all()];
    panel.hass = window.__hass("en"); out.push(all());
    panel.hass = window.__hass("de"); out.push(all());
    panel.hass = { ...window.__hass("de"), dockedSidebar: "always_hidden" }; out.push(el.querySelector(".vz-menu").hidden);
    panel.hass = { ...window.__hass("de"), dockedSidebar: "always_hidden", kioskMode: true }; out.push(el.querySelector(".vz-menu").hidden);
    panel.hass = window.__hass("de"); out.push(all());
    // Fenster schmaler oder breiter gezogen, ohne neues hass
    const menu = [mobile, !mobile, mobile].map((value) => { panel.narrow = value; return el.querySelector(".vz-menu").hidden !== value; });
    return { changes, out, menu: menu.join() };
  }, mobile);
  check(`${where}: Menüknopf folgt der Breite`, head.menu === "true,true,true", head.menu);
  const [de, en, back, always, kiosk, last] = head.out;
  check(`${where}: Kopf wird nicht bei jeder Änderung neu beschriftet`, head.changes === 0, String(head.changes));
  check(`${where}: Kopf folgt der Sprache und der Seitenleiste`, de.startsWith("V-ZUG,Fertig") && en.startsWith("V-ZUG,Done") && en.includes("Add an appliance=Add an appliance") && de === back && de === last && !always && kiosk, JSON.stringify(head.out));
  if (mobile) {
    await p.frame.locator(".vz-menu").tap();
    check("Handy: Menüknopf öffnet die Seitenleiste", (await p.page.evaluate("window.__menu")) === 1);
  }
  await p.page.screenshot({ path: `${outDir}base-${mobile ? "mobile" : "desktop"}.png` });

  // Verlauf und Symbol in der Farbe des Geräts
  const tint = await tile(0).evaluate((el) => getComputedStyle(el).backgroundImage);
  check(`${where}: Verlauf in der Farbe des Geräts`, tint.startsWith("linear-gradient(100deg") && tint !== (await tile(1).evaluate((el) => getComputedStyle(el).backgroundImage)), tint);
  check(`${where}: Symbol in der Farbe des Geräts`, (await tile(0).locator(".vz-sym").evaluate((el) => getComputedStyle(el).backgroundColor)) === "rgb(13, 148, 136)");
  if (!mobile) {
    // Sehr breiter Bildschirm: wie in Alarmageddon höchstens 1680 px, mittig
    const size = p.page.viewportSize();
    await p.page.setViewportSize({ width: 3840, height: 1200 });
    const wide = await p.frame.locator("vzug-panel").evaluate((el) => {
      const at = (part) => el.shadowRoot.querySelector(part).getBoundingClientRect();
      const [body, title, acts] = [at(".vz-content > *"), at(".vz-logo svg"), at(".vz-headacts")];
      return [body.width, body.left - (innerWidth - body.right), title.left - body.left, acts.right - body.right].map(Math.round).join();
    });
    check(`${where}: sehr breit bleibt der Inhalt 1680 px und mittig, der Kopf auch`, wide === "1680,0,0,0", wide);
    await p.page.screenshot({ path: `${outDir}base-wide.png` });
    await p.page.setViewportSize(size);
  }

  const gaps = await p.frame.locator(".vz-headacts").evaluate((el) => { const shown = [...el.children].filter((b) => !b.hidden).map((b) => b.getBoundingClientRect()); return shown.slice(1).map((b, i) => Math.round(b.left - shown[i].right)).join(); });
  check(`${where}: Knöpfe oben mit Abstand`, /^28(,28)*$/.test(gaps), gaps);

  if (mobile) {
    // Übliche Namen brechen neben drei Knöpfen nicht mitten im Wort um. "Waschmaschine" braucht fett in Arial 7.84 em; gemessen wird der Platz, die Schrift ist auf jedem Rechner eine andere
    const size = p.page.viewportSize();
    for (const width of [390, 360]) {
      await p.page.setViewportSize({ width, height: 844 });
      const room = await tile(0).locator("h3").evaluate((el) => el.clientWidth / parseFloat(getComputedStyle(el).fontSize));
      check(`${where}: Platz für "Waschmaschine" bei ${width} px`, room >= 7.9, room.toFixed(2));
    }
    await p.page.setViewportSize(size);
  }

  // Neue Werte dürfen die Trommel nicht neu starten
  await tile(0).locator(".vz-drum svg").evaluate((el) => { el.dataset.same = "1"; });
  await p.page.evaluate(() => { Object.assign(window.__server.devices[0], { program: "60 °C Kochwäsche" }); window.__publish(); });
  await tile(0).getByText("60 °C Kochwäsche").waitFor();
  check(`${where}: Trommel bleibt beim Nachführen dieselbe`, (await tile(0).locator(".vz-drum svg").getAttribute("data-same")) === "1");
  await tile(1).getByText("Ausgeräumt").click();
  await tile(1).getByText("Ausgeschaltet").waitFor();
  check(`${where}: "Ausgeräumt" geht an den Server`, (await calls(p.page, "acknowledge"))[0]?.device_id === "d2");
  await p.page.evaluate(() => { Object.assign(window.__server.devices[0], { reachable: false, contact: new Date().toISOString() }); Object.assign(window.__server.devices[2], { phase: "running", start: null, end: null, status: null }); window.__publish(); });
  check(`${where}: nicht erreichbar behält die Restzeit`, (await text(0, ".vz-state")) === "Nicht erreichbar" && (await text(0, ".vz-big")).startsWith("0:4"));
  check(`${where}: Lauf ohne bekanntes Ende`, (await text(2, ".vz-big")) === "Läuft");
  check(`${where}: keine Fehler in der Konsole`, !p.errors.length, p.errors.join("; "));
  await p.ctx.close();
}

// Der Rest hängt nicht am Gerät: er läuft nur beim Desktop
if (!devices.includes(false)) {
  await browser.close();
  done();
}
for (const [data, lang, title] of [["nodevices", "de-CH", "Noch kein Gerät"], ["nodevices", "en", "No appliance yet"], ["nodevices", "fr", "No appliance yet"]]) {
  const p = await open(browser, { data, lang });
  check(`${data} (${lang})`, (await p.frame.locator(".vz-empty h2").textContent()) === title);
  const link = p.frame.locator(".vz-empty a");
  check(`${data} (${lang}): führt zum Verbinden`, (await link.getAttribute("href")) === "/config/integrations/dashboard/add?domain=vzug_panel" && (await link.getAttribute("target")) === "_top");
  check(`${data} (${lang}): keine Routinen ohne Geräte`, !(await p.frame.locator(".vz-routines").isVisible()));
  await p.ctx.close();
}

// Knöpfe der Kachel: überall gleich gross und mit demselben Abstand wie im Protokoll. "Waschmaschine" braucht rund 7.9 em; gemessen wird der Platz, nicht der Umbruch, der von der Schrift abhängt.
// Reicht die Breite nicht für Name und Knöpfe, stehen die Knöpfe unter dem Namen neben der Trommel
for (const [width, height] of [[360, 780], [375, 812], [390, 844], [430, 932], [476, 1034], [820, 1180], [1180, 820], [1024, 768], [1400, 950]]) {
  const p = await open(browser, { mobile: width < 500 });
  await p.page.setViewportSize({ width, height });
  await p.page.evaluate(() => { window.__server.devices[0].name = "Waschmaschine"; window.__publish(); });
  await p.frame.getByText("Waschmaschine", { exact: true }).waitFor();
  const got = await p.frame.locator(".vz-tile").first().evaluate((el) => {
    const box = (x) => el.querySelector(x).getBoundingClientRect();
    const all = [...el.querySelectorAll(".vz-tl .vz-ib")].map((b) => b.getBoundingClientRect()).filter((b) => b.width);
    const [name, knob, last, drum, state, tile] = [box("h3"), all[0], all.at(-1), box(".vz-ring"), box(".vz-state"), el.getBoundingClientRect()];
    return { width: tile.width, below: knob.top >= name.bottom, room: el.querySelector("h3").parentElement.clientWidth / parseFloat(getComputedStyle(el.querySelector("h3")).fontSize),
      knobs: all.map((b, i) => `${Math.round(b.width)}${i ? `+${Math.round(b.left - all[i - 1].right)}` : ""}`).join(), dot: getComputedStyle(all.length && el.querySelector(".vz-tl .vz-ib")).backgroundColor !== "rgba(0, 0, 0, 0)",
      clear: knob.bottom <= drum.top || (knob.left >= drum.right && state.top >= last.bottom - 1), drum: drum.width, inside: last.right <= tile.right, small: el.scrollWidth > el.clientWidth };
  });
  check(`Knöpfe der Kachel bei ${width} px: gross, mit Abstand, Name hat Platz`, got.knobs === "44,44+28,44+28" && got.dot && got.room >= 7.9 && got.clear && got.inside && !got.small && got.drum >= 96, JSON.stringify(got));
  await p.frame.locator('.vz-tile .vz-ib[title="Protokoll"]').first().click({ timeout: 3000 });
  await p.frame.locator(".vz-dlg").first().waitFor();
  await p.page.keyboard.press("Escape");
  await p.page.waitForTimeout(300);
  await p.page.screenshot({ path: `${outDir}tile-${width}.png` });
  await p.ctx.close();
}

// Kopf: Icon der Integration, rechts daneben der Name, auf einer Zeile und frei von den Knöpfen
for (const width of [360, 375, 390, 476, 1400]) {
  const p = await open(browser, { mobile: width < 500, theme: width === 390 ? "dark" : "light" });
  await p.page.setViewportSize({ width, height: 844 });
  const got = await p.frame.locator(".vz-head").evaluate((el) => {
    const range = document.createRange();
    range.selectNodeContents(el.querySelector(".vz-title"));
    const [logo, name, acts, menu] = [el.querySelector(".vz-logo svg").getBoundingClientRect(), range.getBoundingClientRect(), el.querySelector(".vz-headacts").getBoundingClientRect(), el.querySelector(".vz-menu").getBoundingClientRect()];
    return { logo: logo.width, left: logo.left - menu.right, gap: name.left - logo.right, room: acts.left - name.right, lines: range.getClientRects().length, level: Math.abs(logo.top + logo.height / 2 - name.top - name.height / 2), over: el.scrollWidth > el.clientWidth };
  });
  check(`Kopf bei ${width} px: Icon links, Name daneben`, got.logo >= 30 && got.left >= 0 && got.gap >= 6 && got.gap <= 14 && got.room >= 8 && got.lines === 1 && got.level < 2 && !got.over, JSON.stringify(got));
  await p.page.screenshot({ path: `${outDir}head-${width}.png`, clip: { x: 0, y: 0, width, height: 300 } });
  await p.ctx.close();
}

// Easter Egg: dreimal auf das Icon, der Name daneben löst es nicht aus
for (const [where, options] of [["Desktop", {}], ["Handy", { mobile: true, theme: "dark" }]]) {
  const p = await open(browser, options);
  const logo = p.frame.locator(".vz-logo");
  const card = p.frame.locator(".vz-egg");
  const spin = (n) => p.frame.locator(".vz-tile .vz-spin").nth(n).evaluate((el) => el.getAnimations().filter((a) => a.effect.composite === "add").length);
  const name = p.frame.locator(".vz-title");
  await name.click(); await name.click(); await name.click();
  await p.page.waitForTimeout(300);
  check(`${where}: Easter Egg nicht auf dem Namen`, (await spin(0)) === 0);
  await logo.click(); await logo.click();
  await p.page.waitForTimeout(1300);
  await logo.click();
  await p.page.waitForTimeout(200);
  check(`${where}: Easter Egg nicht bei zweimal oder langsam`, (await spin(0)) === 0);
  await p.page.waitForTimeout(1100);
  const began = Date.now();
  await logo.click(); await logo.click(); await logo.click();
  await p.page.waitForTimeout(2200);
  check(`${where}: alle Maschinen drehen, auch ausgeschaltete`, (await Promise.all([0, 1, 2].map(spin))).join() === "1,1,1");
  const shaken = await p.frame.locator(".vz-tile").evaluateAll((all) => all.map((el) => el.style.translate !== "" && el.style.translate !== "0px 0px").join());
  check(`${where}: alle Kacheln rütteln`, shaken === "true,true,true", shaken);
  check(`${where}: Karte noch nicht da`, (await card.count()) === 0);
  await p.page.evaluate("window.__publish()");
  await card.waitFor();
  const after = Date.now() - began;
  check(`${where}: Karte nach drei bis vier Sekunden`, after > 3000 && after < 4600, String(after));
  await p.page.waitForTimeout(500);
  await p.page.screenshot({ path: `${outDir}egg-${where}-fall.png` });
  await p.page.waitForTimeout(2300);
  check(`${where}: Name und Version vom Server`, (await card.textContent()).trim() === "V-ZUG PanelVersion 9.8.7", await card.textContent());
  const middle = await p.frame.locator(".vz-about").evaluate((el) => { const b = el.getBoundingClientRect(); return [b.x + b.width / 2 - innerWidth / 2, b.y + b.height / 2 - innerHeight / 2].map(Math.round).join(); });
  check(`${where}: Karte in der Mitte`, middle === "0,0", middle);
  check(`${where}: Hintergrund mattiert`, (await p.frame.locator(".vz-content").evaluate((el) => el.style.filter)).startsWith("blur(22px)"));
  check(`${where}: Maschinen danach wie vorher`, (await Promise.all([0, 1, 2].map(spin))).join() === "0,0,0" && (await p.frame.locator(".vz-tile").evaluateAll((all) => all.every((el) => !el.style.translate && !el.style.rotate))));
  await p.page.screenshot({ path: `${outDir}egg-${where}.png` });
  if (options.mobile) await card.tap({ position: { x: 20, y: 20 } });
  else await p.page.keyboard.press("Escape");
  await card.waitFor({ state: "detached" });
  check(`${where}: Hintergrund wieder scharf`, (await p.frame.locator(".vz-content").evaluate((el) => getComputedStyle(el).filter)) === "none");
  // Wer inzwischen ein Fenster öffnet, wird nicht gestört
  await logo.click(); await logo.click(); await logo.click();
  await p.page.waitForTimeout(300);
  await p.frame.locator(".vz-routines").click();
  await p.frame.locator(".vz-dlg[open]").waitFor();
  await p.page.waitForTimeout(3600);
  check(`${where}: keine Karte über einem offenen Fenster`, (await card.count()) === 0 && (await spin(0)) === 0);
  await p.page.keyboard.press("Escape");
  await p.frame.locator(".vz-dlg").waitFor({ state: "detached" });
  // Ein zweites Mal, und das Panel verschwindet mittendrin
  await logo.click(); await logo.click(); await logo.click();
  await p.page.waitForTimeout(700);
  check(`${where}: Easter Egg geht wieder`, (await spin(2)) === 1);
  await p.page.evaluate("window.__panel.remove()");
  await p.page.waitForTimeout(3200);
  check(`${where}: endet mit dem Panel`, (await card.count()) === 0);
  await p.page.close();
}
{
  const p = await open(browser, {});
  await p.page.emulateMedia({ reducedMotion: "reduce" });
  const logo = p.frame.locator(".vz-logo");
  await logo.click(); await logo.click(); await logo.click();
  await p.page.waitForTimeout(2200);
  const moves = await p.frame.locator(".vz-tile").evaluateAll((all) => all.map((el) => !!el.style.translate && el.style.translate !== "0px 0px" && el.querySelector(".vz-spin").getAnimations().some((a) => a.effect.composite === "add")).join());
  check("Easter Egg auch bei reduzierter Bewegung: alle schleudern und rütteln", moves === "true,true,true" && !(await p.frame.locator(".vz-egg").count()), moves);
  await p.frame.locator(".vz-egg").waitFor({ timeout: 2500 });
  await p.page.waitForTimeout(150);
  check("Easter Egg auch bei reduzierter Bewegung: Karte fällt", (await p.frame.locator(".vz-about").evaluate((el) => el.style.transform)).includes("translateY"));
  await p.page.keyboard.press("Escape");
  await p.frame.locator(".vz-egg").waitFor({ state: "detached" });
  await p.page.close();
}

const p = await open(browser, { data: "error" });
check("Fehler als Satz, nicht als Text des Servers", (await p.frame.locator(".vz-empty p").textContent()).startsWith("V-ZUG Panel läuft gerade nicht"));
await p.page.evaluate('window.__case = "devices"');
await p.frame.getByText("Erneut versuchen").click();
await p.frame.locator(".vz-tile").first().waitFor();
await p.page.evaluate('window.__panel.hass = window.__hass("en")');
check("Sprachwechsel ohne neues Laden", (await p.frame.locator(".vz-state").first().textContent()) === "Running");
check("nur ein Abonnement", (await p.page.evaluate("window.__server.subscribers.size")) === 1);
await p.page.evaluate("window.__panel.remove()");
check("Abonnement endet mit dem Panel", (await p.page.evaluate("window.__server.subscribers.size")) === 0);
await browser.close();
done();
