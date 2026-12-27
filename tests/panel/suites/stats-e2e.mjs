// Statistik: jede Summe im Protokoll öffnet sie, vier Werte mal sechs Zeiträume, Balken abfahren, Vergleich, Filter, Tastatur.
import { check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const METRICS = ["runs", "energy", "water", "duration"];
const PERIODS = [1, 7, 30, 90, 180, 365];
// Zwei Läufe an jedem dritten Tag, davor anderthalbmal so viel Strom, dazu einer eben und einer vor 20 Stunden
const seed = `(() => { const s = window.__server; const now = Date.now(); const iso = (t) => new Date(t).toISOString(); s.log.d1 = [];
  const add = (day, hours) => { const end = now - day * 864e5 - hours * 36e5; s.log.d1.push({ id: day + "/" + hours, start: iso(end - 100 * 6e4), finished: iso(end), emptied: null, program: hours === 2 ? "40 °C Buntwäsche" : "60 °C Kochwäsche", energy: day > 30 ? "0.6" : "0.4", water: "50", result: "done" }); };
  for (let day = 398; day >= 0; day -= 3) for (const hours of [2, 5]) add(day, hours);
  add(0, 20); add(0, 0); })()`;

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const shot = async (name) => { await p.page.waitForTimeout(1000); await p.page.screenshot({ path: `${outDir}stats-${name}-${mobile ? "mobile" : "desktop"}.png` }); };
  const log = p.frame.locator(".vz-dlg").first();
  const dlg = p.frame.locator(".vz-dlg").nth(1);
  const show = async (n) => { await p.frame.locator(".vz-tile").nth(n).locator('[title="Protokoll"]').click(); await log.waitFor(); };
  const hero = () => dlg.locator(".vz-hero b").textContent();
  const pick = async (id) => { await dlg.locator(`[data-tab="${id}"]`).click(); };
  const bars = () => dlg.locator(".vz-bars path").evaluateAll((all) => all.filter((el) => el.getAttribute("d")).length);
  // Beschriftungen, die über den Rand ragen oder sich überdecken
  const clashes = () => dlg.locator(".vz-plot").evaluate((el) => {
    const texts = [...el.querySelectorAll("text")].map((x) => [x.textContent, x.getBoundingClientRect()]);
    const box = el.getBoundingClientRect();
    return [...texts.filter(([, r]) => r.left < box.left - 1 || r.right > box.right + 1), ...texts.filter(([, a], i) => texts.some(([, b], j) => j > i && a.left < b.right && b.left < a.right && a.top < b.bottom - 2 && b.top < a.bottom - 2))].map(([x]) => x).join();
  });
  const away = async () => { await dlg.getByRole("button", { name: "Zurück" }).click(); await dlg.waitFor({ state: "detached" }); };

  // Mit dem Protokoll des Nachbaus: gleiche Zahlen wie in den Kacheln, Unbekanntes und Obergrenzen
  await show(0);
  for (const metric of METRICS) {
    const tile = log.locator(`.vz-sums [data-metric="${metric}"]`);
    const value = (await tile.locator("b").textContent()).trim();
    await tile.click();
    await dlg.waitFor();
    check(`${where}: ${metric}: gleicher Wert wie die Kachel`, (await hero()).replace(/ Läufe$/, "") === value, `${await hero()} statt ${value}`);
    check(`${where}: ${metric}: der passende Reiter und 30 Tage`, (await dlg.locator('[aria-selected="true"]').evaluateAll((all) => all.map((el) => el.dataset.tab).join())) === `${metric},30`);
    if (metric === "energy") {
      check(`${where}: sagt, wie viel bekannt ist`, (await dlg.textContent()).includes("Bekannt bei 4 von 5 Läufen."));
      await shot("nachbau");
    }
    const boxes = await p.frame.locator(".vz-dlg").evaluateAll((all) => all.map((el) => el.offsetWidth));
    check(`${where}: ${metric}: gleich breit wie das Protokoll`, boxes[0] === boxes[1], boxes.join());
    await away();
  }
  await log.locator('select[aria-label="Programm"]').selectOption("40 °C Buntwäsche");
  await log.locator('[data-metric="runs"]').click();
  check(`${where}: Filter gelten auch in der Statistik`, (await hero()) === "3 Läufe" && (await dlg.textContent()).includes("Gefiltert wie im Protokoll."), await hero());
  await away();
  await p.page.keyboard.press("Escape");
  await log.waitFor({ state: "detached" });

  // Ein ganzes Jahr
  await p.page.evaluate(seed);
  await show(0);
  await log.locator('[data-metric="energy"]').click();
  await dlg.waitFor();
  await pick("runs");
  const shown = await hero();
  check(`${where}: Protokoll und Statistik zählen dieselben Läufe`, shown === `${await log.locator('[data-metric="runs"] b').textContent()} Läufe`, shown);
  const truth = (days) => p.page.evaluate((n) => { const from = new Date(); if (n === 1) from.setHours(from.getHours() - 23, 0, 0, 0); else { from.setHours(0, 0, 0, 0); from.setDate(from.getDate() - (n - 1)); } return window.__server.log.d1.filter((e) => Date.parse(e.finished) >= from).length; }, days);
  for (const period of PERIODS) {
    await pick(period);
    for (const metric of METRICS) {
      await pick(metric);
      await p.page.waitForTimeout(60);
      const text = await dlg.textContent();
      const bad = (await overflow(p.frame)) || (await tooSmall(p.frame)) || (text.match(/\{\w+\}|\[object|undefined|NaN|Infinity/) || [""])[0] || (await dlg.locator(".vz-seg button").evaluateAll((all) => all.filter((el) => el.scrollWidth > el.clientWidth + 1).map((el) => el.textContent).join()));
      const clash = await clashes();
      check(`${where}: ${metric}, ${period} Tage`, !bad && !clash && (await bars()) > 0 === (await truth(period)) > 0, `${bad} ${clash}`);
    }
    if ([7, 30].includes(period)) {
      await pick("runs");
      check(`${where}: ${period} Tage: Läufe stimmen`, (await hero()) === `${await truth(period)} Läufe`, `${await hero()} statt ${await truth(period)}`);
    }
    if ([1, 30, 90, 365].includes(period)) { await pick(period === 90 ? "duration" : "energy"); await shot(`tage${period}`); }
  }

  // Je nach Uhrzeit steht "18 Uhr" ganz am Rand
  const now = Date.now();
  await dlg.locator(".vz-plot").evaluate((el) => { el.style.letterSpacing = "1.5px"; }); // breite Schrift, wie auf manchem Telefon
  await pick("runs");
  for (const time of ["05:30", "11:30", "17:30", "23:30"]) {
    await p.page.clock.setFixedTime(`${new Date(now).toISOString().slice(0, 10)}T${time}:00Z`);
    await pick(7);
    await pick(1);
    const clash = await clashes();
    check(`${where}: Beschriftung um ${time} UTC ganz sichtbar`, !clash, clash);
  }
  await p.page.clock.setFixedTime(now);
  await dlg.locator(".vz-plot").evaluate((el) => { el.style.letterSpacing = ""; });
  // Ein Tag sind 24 Stundenabschnitte, der letzte ist die laufende Stunde
  await pick(7);
  await pick(1);
  await p.page.waitForTimeout(60);
  const filled = await dlg.locator(".vz-bars path").evaluateAll((all) => all.flatMap((el, i) => (el.getAttribute("d") ? [i] : [])).join());
  const due = await p.page.evaluate(() => window.__server.log.d1.slice(-2).map((e) => 23 - ((new Date().getHours() - new Date(e.finished).getHours() + 24) % 24)).join());
  check(`${where}: 1 Tag: beide Läufe in ihrer Stunde`, (await hero()) === "2 Läufe" && filled === due, `${await hero()}, ${filled} statt ${due}`);
  await pick(30);
  await pick("energy");
  check(`${where}: Vergleich mit dem Zeitraum davor`, /^\d+\u0020% weniger$/.test(await dlg.locator(".vz-delta strong").textContent()) && (await dlg.locator(".vz-delta span").textContent()) === "als davor", await dlg.locator(".vz-hero").textContent());
  await pick(365);
  check(`${where}: ohne volles Vorjahr kein Vergleich`, !(await dlg.locator(".vz-delta").count()));
  await pick(30);
  const sum = await hero();
  const box = await dlg.locator(".vz-plot").boundingBox();
  await p.page.mouse.move(box.x + box.width - 60, box.y + 100);
  await p.page.mouse.down();
  await p.page.mouse.move(box.x + box.width - 90, box.y + 100, { steps: 4 });
  check(`${where}: Balken unter dem Finger`, (await dlg.locator(".vz-hit").count()) === 1 && (await hero()) !== sum && /\d Läufe|\d Lauf/.test(await dlg.locator(".vz-delta strong").textContent()));
  await shot("balken");
  await p.page.mouse.up();
  await p.page.mouse.move(box.x + 100, box.y - 60);
  check(`${where}: danach wieder die Summe`, (await hero()) === sum && !(await dlg.locator(".vz-on").count()));
  await dlg.locator(".vz-plot").focus();
  await p.page.keyboard.press("ArrowLeft");
  const last = await dlg.locator(".vz-hero span").first().textContent();
  await p.page.keyboard.press("ArrowLeft");
  check(`${where}: Pfeiltasten gehen von Balken zu Balken`, (await dlg.locator(".vz-hit").count()) === 1 && (await dlg.locator(".vz-hero span").first().textContent()) !== last);

  // Ein Lauf endet bei offenem Fenster
  await pick("runs");
  const count = parseInt(await hero(), 10);
  await p.page.evaluate(`(() => { const s = window.__server; s.log.d1.push({ id: "neu", start: null, finished: new Date().toISOString(), emptied: null, program: "Ganz neu", energy: null, water: null, result: "done" }); s.devices.find((d) => d.id === "d1").finished = new Date().toISOString(); window.__publish(); })()`);
  await dlg.locator(".vz-hero b", { hasText: `${count + 1} Läufe` }).waitFor({ timeout: 3000 }).catch(() => {});
  check(`${where}: neuer Lauf zählt sofort`, (await hero()) === `${count + 1} Läufe`, await hero());
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  check(`${where}: darunter steht noch das Protokoll`, await log.isVisible());
  await p.page.keyboard.press("Escape");
  await log.waitFor({ state: "detached" });
  await show(1);
  await log.locator('[data-metric="runs"]').click();
  check(`${where}: Tumbler ohne Wasser`, (await dlg.locator('[data-tab="water"]').count()) === 0 && (await dlg.locator('[data-tab="energy"]').count()) === 1);
  const errors = p.errors.filter(Boolean);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join("; "));
  await p.ctx.close();

  const en = await open(browser, { mobile, lang: "en", admin: 0 });
  await en.page.evaluate(seed);
  await en.frame.locator(".vz-tile").first().locator('[title="Log"]').click();
  await en.frame.locator('[data-metric="duration"]').click();
  const enDlg = en.frame.locator(".vz-dlg").nth(1);
  await enDlg.locator('[data-tab="180"]').click();
  check(`${where}: ohne Administratorrechte, englisch`, /1:40/.test(await enDlg.locator(".vz-hero").textContent()) && !(await overflow(en.frame)), await enDlg.locator(".vz-hero").textContent());
  await en.page.waitForTimeout(1000);
  await en.page.screenshot({ path: `${outDir}stats-en-${mobile ? "mobile" : "desktop"}.png` });
  await en.ctx.close();
}
await browser.close();

// Rollbalken, die Platz brauchen, wie am Computer mit Maus: die hohe Grafik braucht ihn, wird durch ihn zu schmal, damit niedrig, und er verschwindet wieder
if (devices.includes(false)) {
  const wide = await launch({ ignoreDefaultArgs: ["--hide-scrollbars"] });
  for (const [width, height, period, tall] of [[640, 790, 30], [701, 830, 30], [640, 700, 30, 250], [900, 900, 365, 330]]) {
    const p = await open(wide);
    await p.page.setViewportSize({ width, height });
    await p.frame.locator(".vz-tile").first().locator('[title="Protokoll"]').click();
    await p.frame.locator('.vz-sums [data-metric="energy"]').click();
    const dlg = p.frame.locator(".vz-dlg").nth(1);
    await dlg.waitFor();
    await dlg.locator(`[data-tab="${period}"]`).click();
    // In Bildern gezählt, nicht nach der Uhr: im Kreis zeichnete sie in jedem Bild neu
    const seen = await dlg.locator(".vz-plot").evaluate(async (plot) => {
      const win = plot.ownerDocument.defaultView;
      const frames = async (count) => { for (let i = 0; i < count; i += 1) await new Promise((ok) => win.requestAnimationFrame(ok)); };
      await frames(15);
      let draws = 0;
      const watch = new win.MutationObserver(() => { draws += 1; });
      watch.observe(plot, { childList: true });
      await frames(20);
      watch.disconnect();
      const [, , drawn, high] = plot.querySelector("svg").getAttribute("viewBox").split(" ").map(Number);
      return { draws, drawn, high, width: plot.clientWidth };
    });
    check(`Desktop: ${width} x ${height} mit Rollbalken: Grafik kommt zur Ruhe`, seen.draws <= 2 && seen.drawn === seen.width && (!tall || seen.high === tall), JSON.stringify(seen));
    await p.ctx.close();
  }
  await wide.close();
}
done();
