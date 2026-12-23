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
  check(`${where}: Ende und Programm`, /Fertig um \d\d:\d\d40 °C Buntwäsche/.test(await text(0, ".vz-info")), await text(0, ".vz-info"));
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
      const [body, title, acts] = [at(".vz-content > *"), at(".vz-head h1"), at(".vz-headacts")];
      return [body.width, body.left - (innerWidth - body.right), title.left - body.left, acts.right - body.right].map(Math.round).join();
    });
    check(`${where}: sehr breit bleibt der Inhalt 1680 px und mittig, der Kopf auch`, wide === "1680,0,0,0", wide);
    await p.page.screenshot({ path: `${outDir}base-wide.png` });
    await p.page.setViewportSize(size);
  }

  if (mobile) {
    // Übliche Namen brechen neben drei Knöpfen nicht mitten im Wort um
    const size = p.page.viewportSize();
    for (const width of [390, 360]) {
      await p.page.setViewportSize({ width, height: 844 });
      const broken = await tile(0).locator("h3").evaluate((el) => {
        const before = el.textContent;
        const lines = ["Waschmaschine", "Geschirrspüler"].filter((name) => { el.textContent = name; return el.getBoundingClientRect().height > 30; });
        el.textContent = before;
        return lines.join();
      });
      check(`${where}: Namen bei ${width} px auf einer Zeile`, !broken, broken);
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
  await p.page.evaluate(() => { Object.assign(window.__server.devices[0], { reachable: false }); Object.assign(window.__server.devices[2], { phase: "running", start: null, end: null, status: null }); window.__publish(); });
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
