// Protokoll: Summen, Filter, Suche, Sortierung, unbekannte Werte, neuer Lauf bei offenem Fenster.
import { calls, check, devices, done, launch, open, outDir, overflow, tooSmall } from "../lib.mjs";

const browser = await launch();
for (const mobile of devices) {
  const where = mobile ? "Handy" : "Desktop";
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  const dlg = p.frame.locator(".vz-dlg").first();
  const show = (n) => p.frame.locator(".vz-tile").nth(n).locator('[title="Protokoll"]').click();
  const rows = () => dlg.locator("tbody .vz-c-program").allTextContents().then((all) => all.map((x) => x.slice(0, 9)).join());
  const sums = () => dlg.locator(".vz-sums b").allTextContents().then((all) => all.join());
  const pick = (label, value) => dlg.locator(`select[aria-label="${label}"]`).selectOption(value);
  await show(0);
  await dlg.waitFor();
  check(`${where}: nur dieses Gerät`, (await calls(p.page, "log"))[0].device_id === "d1");
  check(`${where}: neueste zuerst, 30 Tage`, (await rows()) === "40 °C Bun,40 °C Bun,Sprint 20,60 °C <b>,40 °C Bun", await rows());
  check(`${where}: Name des Programms nie als HTML`, (await dlg.locator("tbody b").count()) === 0);
  // "<0.1" ist eine Obergrenze; Abgebrochenes und Unbekanntes zählt nicht zur Dauer
  check(`${where}: Summen`, (await sums()) === "5,≤ 2,1 kWh,335 l,1:25 Std.", await sums());
  check(`${where}: Unbekanntes bleibt leer`, (await dlg.locator("tbody tr").nth(3).locator(".vz-c-duration").textContent()) === "–");
  check(`${where}: Abbruch ist erkennbar`, (await dlg.locator(".vz-aborted").allTextContents()).join() === " · Abgebrochen");
  check(`${where}: nichts ragt hinaus`, !(await overflow(p.frame)), await overflow(p.frame));
  // Safari behält sonst nach dem Drehen alte Höhen. Nachstellen lässt es sich nur mit WebKit, hier zählt die Regel dagegen
  check(`${where}: Felder nehmen ihre Höhe vom Inhalt`, (await dlg.locator(".vz-sums").evaluate((el) => { const probe = el.cloneNode(); probe.className = "vz-pick"; el.after(probe); const all = [el, probe].map((x) => getComputedStyle(x).gridAutoRows).join(); probe.remove(); return all; })) === "max-content,max-content");
  check(`${where}: Knöpfe gross genug`, !(await tooSmall(p.frame)), await tooSmall(p.frame));
  await p.page.waitForTimeout(350);
  await p.page.screenshot({ path: `${outDir}log-${mobile ? "mobile" : "desktop"}.png` });

  if (mobile) await pick("Sortieren", "energy:desc");
  else await dlg.locator('[data-sort="energy"]').click();
  check(`${where}: nach Strom, Unbekanntes zuletzt`, (await dlg.locator("tbody .vz-c-energy").allTextContents()).join() === "1,1 kWh,0,5 kWh,0,4 kWh,<0,1 kWh,–");
  if (!mobile) {
    await dlg.locator('[data-sort="energy"]').click();
    check(`${where}: zweiter Klick dreht um, Unbekanntes bleibt zuletzt`, (await dlg.locator("tbody .vz-c-energy").allTextContents()).join() === "<0,1 kWh,0,4 kWh,0,5 kWh,1,1 kWh,–" && (await dlg.locator('[aria-sort="ascending"]').textContent()) === "Strom");
  }
  await pick("Zeitraum", "365");
  check(`${where}: ganzes Jahr`, (await dlg.locator("tbody tr").count()) === 6);
  await pick("Programm", "40 °C Buntwäsche");
  await pick("Ergebnis", "done");
  check(`${where}: Filter wirken zusammen, Summen auch`, (await dlg.locator("tbody tr").count()) === 2 && (await sums()) === "2,0,9 kWh,201 l,1:56 Std.", await sums());
  await pick("Programm", "");
  await dlg.locator('input[type="search"]').fill("koch 95");
  check(`${where}: Suche nach Wörtern`, (await rows()) === "95 °C Koc", await rows());
  await dlg.locator('input[type="search"]').fill("gibt es nicht");
  check(`${where}: Fenster zeigt Gerät, Farbe und Ort`, (await dlg.evaluate((el) => [el.classList.contains("vz-hue"), el.querySelector(".vz-where").textContent].join())).startsWith("true,Protokoll · "));
  check(`${where}: keine Treffer`, (await dlg.locator(".vz-empty h2").textContent()) === "Keine Treffer");
  await dlg.locator('input[type="search"]').fill("");

  // Ein Lauf endet, während das Fenster offen ist
  await p.page.evaluate(`(() => { const s = window.__server; s.log.d1.push({ id: "neu", start: null, finished: new Date().toISOString(), emptied: null, program: "Ganz neu", energy: null, water: null, result: "done" }); s.devices.find((d) => d.id === "d1").phase = "done"; window.__publish(); })()`);
  await dlg.getByText("Ganz neu").first().waitFor({ state: "attached" });
  check(`${where}: neuer Lauf kommt dazu, der Filter bleibt`, (await dlg.locator("tbody tr").count()) === 6 && (await dlg.locator('select[aria-label="Zeitraum"]').inputValue()) === "365");
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });

  await show(1);
  await dlg.waitFor();
  check(`${where}: Tumbler ohne Wasser`, !(await dlg.locator(".vz-c-water").first().isVisible()) && (await sums()) === "1,0,9 kWh,1:35 Std.", await sums());
  // Ein Tipp irgendwo auf die Kachel öffnet dasselbe; oben das Zahnrad zu den Einstellungen, weit genug vom X, und kein Knopf zum Gerät
  await dlg.locator(".vz-df button").click();
  await dlg.waitFor({ state: "detached" });
  const ring = await p.frame.locator(".vz-tile").first().locator(".vz-ring").boundingBox();
  await (mobile ? p.page.touchscreen.tap(ring.x + 60, ring.y + 60) : p.page.mouse.click(ring.x + 60, ring.y + 60));
  await dlg.waitFor();
  check(`${where}: Tipp auf die Kachel öffnet das Protokoll`, (await dlg.locator(".vz-where").textContent()).startsWith("Protokoll"));
  await dlg.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
  const head = await dlg.locator(".vz-dh button:visible").evaluateAll((all) => all.map((el) => { const r = el.getBoundingClientRect(); return [el.title, Math.round(r.left), Math.round(r.right)]; }));
  check(`${where}: Zahnrad mit Abstand zum X`, head.map(([title]) => title).join() === "Einstellungen,Schliessen" && head[1][1] - head[0][2] === 28, JSON.stringify(head));
  // Der Rahmen des Fokus liesse das X beim Öffnen grösser wirken als das Zahnrad
  check(`${where}: beim Öffnen kein Rahmen um das X`, await dlg.locator('.vz-dh [aria-label="Schliessen"]').evaluate((el) => !el.matches(":focus") && el.closest(".vz-dlg").matches(":focus-within")));
  await p.page.waitForTimeout(350);
  await p.page.screenshot({ path: `${outDir}log-gear-${mobile ? "mobile" : "desktop"}.png` });
  await dlg.locator(".vz-gear").click();
  const settings = p.frame.locator(".vz-dlg").nth(1);
  await settings.waitFor();
  check(`${where}: Zahnrad öffnet die Einstellungen darüber`, (await settings.locator(".vz-where").textContent()).startsWith("Einstellungen"));
  await p.page.evaluate(() => { const d = window.__server.devices[0]; d.options = { ...d.options, name: "Anders", color: "#9333ea" }; window.__publish(); });
  await settings.locator('.vz-dh [title="Schliessen"]').click();
  await settings.waitFor({ state: "detached" });
  check(`${where}: Name und Farbe folgen im offenen Protokoll`, (await dlg.evaluate((el) => `${el.querySelector("h2").textContent}|${el.style.getPropertyValue("--c")}`)) === "Anders|#9333ea");
  await p.page.evaluate(() => { window.__server.admin = false; window.__publish(); });
  check(`${where}: ohne Administratorrechte kein Zahnrad`, !(await dlg.locator(".vz-gear").isVisible()));
  await p.page.evaluate(() => { const s = window.__server; s.admin = true; s.devices[0].options = { ...s.devices[0].options, name: "" }; window.__publish(); });
  await dlg.locator(".vz-df button").click();
  await dlg.waitFor({ state: "detached" });
  await show(2);
  check(`${where}: leeres Protokoll erklärt sich`, (await dlg.locator(".vz-empty h2").textContent()) === "Noch keine Einträge" && !(await dlg.locator(".vz-filter").isVisible()));
  await p.page.keyboard.press("Escape");
  await dlg.waitFor({ state: "detached" });
  await p.page.evaluate('window.__server.fail.log = "unknown_device"');
  await show(0);
  await p.frame.getByText("Dieses Gerät gibt es nicht mehr").waitFor();
  check(`${where}: Fehler beim Laden öffnet kein Fenster`, !(await dlg.count()));
  const errors = p.errors.filter(Boolean);
  check(`${where}: keine Fehler in der Konsole`, !errors.length, errors.join("; "));
  await p.ctx.close();

  // Die Suche klebt beim Scrollen oben; auf dem Telefon nur sie, die Auswahlfelder scrollen weg. Auswahlfelder zeichnet das Panel selbst: iPhones machen sie sonst nur 28 px hoch
  {
    const o = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
    await o.page.evaluate(() => {
      window.__server.log.d1 = Array.from({ length: 80 }, (_, i) => ({ id: String(i), start: null, finished: new Date(Date.now() - (80 - i) * 6 * 36e5).toISOString(), emptied: null, program: i === 40 ? "Wolle" : "Sprint 20", energy: "0.4", water: "38", result: "done" }));
    });
    await o.frame.locator('.vz-tile [title="Protokoll"]').first().click();
    const box = o.frame.locator(".vz-dlg");
    await box.waitFor();
    await box.evaluate((el) => Promise.all(el.getAnimations().map((x) => x.finished)));
    const state = () => box.evaluate((el) => {
      const db = el.querySelector(".vz-db");
      const top = (x) => Math.round(el.querySelector(x).getBoundingClientRect().top - db.getBoundingClientRect().top);
      const search = el.querySelector(".vz-search").getBoundingClientRect();
      const on = el.getRootNode().elementFromPoint(search.left + search.width / 2, search.top + search.height / 2);
      return { search: top(".vz-search"), select: top(".vz-select"), stuck: !!el.querySelector(".vz-stuck"), reach: !!on?.closest(".vz-search"), scroll: db.scrollTop, row: top("tbody tr"), over: db.scrollWidth > db.clientWidth };
    });
    const selects = await box.locator(".vz-filter .vz-select:visible").evaluateAll((all) => all.map((el) => { const css = getComputedStyle(el); return [el.offsetHeight, css.appearance, css.backgroundImage.startsWith("url(")].join(); }).join(" "));
    check(`${where}: Auswahlfelder gross, selbst gezeichnet`, new Set(selects.split(" ")).size === 1 && selects.startsWith(mobile ? "48,none,true" : "44,none,true"), selects);
    const before = await state();
    check(`${where}: zuerst klebt nichts`, !before.stuck && before.search > 60, JSON.stringify(before));
    await box.locator(".vz-db").evaluate((el) => { el.scrollTop = 900; });
    await o.page.waitForTimeout(400);
    const after = await state();
    check(`${where}: Suche klebt oben und ist erreichbar`, after.stuck && after.search >= 4 && after.search <= 12 && after.reach && !after.over && (mobile ? after.select < 0 : Math.abs(after.select - after.search) <= 4), JSON.stringify(after));
    await o.page.screenshot({ path: `${outDir}log-stuck-${mobile ? "mobile" : "desktop"}.png` });
    // Wer dort sucht, sieht die Treffer gleich darunter, und das Feld bleibt bei jedem Buchstaben, wo es ist
    await box.locator('input[type="search"]').focus();
    const places = [];
    for (const letter of "wolle") {
      await o.page.keyboard.type(letter);
      await o.page.waitForTimeout(200);
      places.push((await state()).search);
    }
    check(`${where}: Suchfeld springt bei keinem Buchstaben`, places.every((top) => Math.abs(top - after.search) <= 1), `${places} statt ${after.search}`);
    const found = await state();
    check(`${where}: Suche bleibt beim Tippen stehen, Treffer darunter`, (await box.locator("tbody tr").count()) === 1 && Math.abs(found.search - after.search) <= 1 && found.row > found.search && found.row < (mobile ? 80 : 130), JSON.stringify(found));
    await o.page.screenshot({ path: `${outDir}log-found-${mobile ? "mobile" : "desktop"}.png` });
    await box.locator('input[type="search"]').fill("");
    await box.locator(".vz-db").evaluate((el) => { el.scrollTop = 0; });
    await o.page.waitForTimeout(400);
    const back = await state();
    check(`${where}: ganz oben wieder wie zuvor`, !back.stuck && back.search === before.search, JSON.stringify([before, back]));

    // Ist der Browser beschäftigt, liefert der Beobachter mehrere Stände auf einmal: hier sammeln und zusammen übergeben
    await box.locator(".vz-df button").click();
    await box.waitFor({ state: "detached" });
    await o.page.evaluate(() => {
      const win = document.getElementById("panel-frame").contentWindow;
      window.__seen = [];
      win.IntersectionObserver = class extends win.IntersectionObserver {
        constructor(tell, options) {
          super((all) => window.__seen.push(...all), options);
          window.__tell = () => tell(window.__seen.splice(0));
        }
      };
    });
    await o.frame.locator('.vz-tile [title="Protokoll"]').first().click();
    await box.waitFor();
    const collected = (count) => o.page.waitForFunction((n) => window.__seen.length === n, count);
    await collected(1);
    await o.page.evaluate(() => window.__tell());
    for (const [i, top] of [900, 0].entries()) {
      await box.locator(".vz-db").evaluate((el, y) => { el.scrollTop = y; }, top);
      await collected(i + 1);
    }
    await o.page.evaluate(() => window.__tell());
    const jumped = await state();
    check(`${where}: rasch hinunter und wieder hinauf klebt nichts`, !jumped.stuck && jumped.scroll === 0, JSON.stringify(jumped));
    await o.ctx.close();
  }

  // Alle Fenster eines Geräts übereinandergelegt: Symbol, Name, Zeile darunter, Knopf und X am selben Ort (Wunsch des Nutzers)
  for (const width of mobile ? [360, 375, 390, 440, 476] : [820, 1400]) {
    const o = await open(browser, { mobile });
    await o.page.setViewportSize({ width, height: 900 });
    const places = async (label) => {
      const box = o.frame.locator(".vz-dlg").last();
      await box.waitFor();
      await box.evaluate((el) => Promise.all(el.getAnimations().map((a) => a.finished)));
      const got = await box.evaluate((el) => {
        const shell = el.getBoundingClientRect();
        const at = (node) => { const r = node.getBoundingClientRect(); return [r.left - shell.left, r.top - shell.top].map((n) => Math.round(n * 10) / 10).join("/"); };
        const buttons = [...el.querySelectorAll(".vz-dh > .vz-ib")].filter((b) => b.offsetWidth);
        const range = document.createRange();
        range.selectNodeContents(el.querySelector(".vz-dh h2"));
        return { x: at(buttons.at(-1)), size: buttons.map((b) => b.offsetWidth).join(), all: [el.querySelector(".vz-dh > .vz-sym"), range, el.querySelector(".vz-where"), ...buttons].map(at).join(" "),
          free: !el.querySelector("button:focus") && el.matches(":focus-within"), font: getComputedStyle(el.querySelector(".vz-dh h2")).fontSize };
      });
      if (["log", "settings"].includes(label)) await o.page.screenshot({ path: `${outDir}same-${label}-${width}.png` });
      return got;
    };
    const seen = {};
    // Ein kurzer Name: ob "Waschmaschine" umbricht, hängt von der Schrift ab, den Platz dafür misst all-e2e.mjs
    for (const name of ["Tumbler", "Waschmaschine im Keller unter der Treppe links"]) {
      await o.page.evaluate((n) => { window.__server.devices[0].name = n; window.__publish(); }, name);
      for (const [label, title] of [["log", "Protokoll"], ["settings", "Einstellungen"], ["device", "Gerät"]]) {
        await o.frame.locator(`.vz-tile [title="${title}"]`).first().click();
        seen[label] = await places(label);
        if (label === "settings") {
          await o.frame.locator(".vz-dlg .vz-eyes").click();
          seen.flow = await places("flow");
          await o.page.keyboard.press("Escape");
          await o.frame.locator(".vz-dlg").nth(1).waitFor({ state: "detached" });
        }
        await o.page.keyboard.press("Escape");
        await o.frame.locator(".vz-dlg").first().waitFor({ state: "detached" });
      }
      const long = name.length > 20 ? "langer Name, " : "";
      check(`${where}: ${long}${width} px: X in allen Fenstern am selben Ort`, new Set(Object.values(seen).map((v) => v.x)).size === 1, JSON.stringify(seen));
      if (!long) check(`${where}: ${width} px: Protokoll und Einstellungen decken sich`, seen.log.all === seen.settings.all && seen.log.font === seen.settings.font && seen.log.size === "44,44" && seen.settings.size === "44,44", JSON.stringify([seen.log, seen.settings]));
      check(`${where}: ${long}${width} px: kein Knopf hat beim Öffnen den Fokus`, Object.values(seen).every((v) => v.free), JSON.stringify(seen));
    }
    await o.ctx.close();
  }

  // Langes Protokoll: ein Lauf je Stunde. Uhrzeiten und Zeitraum folgen der Zeitzone des Geräts und dem Profil, auch bei offenem Fenster
  const q = await open(browser, { mobile });
  const cdp = await q.ctx.newCDPSession(q.page);
  const zone = (timezoneId) => cdp.send("Emulation.setTimezoneOverride", { timezoneId });
  await zone("Europe/Zurich");
  await q.page.evaluate(() => {
    const s = window.__server;
    s.log.d1 = Array.from({ length: 800 }, (_, i) => ({ id: String(i), start: null, finished: new Date(Date.now() - (800 - i) * 36e5).toISOString(), emptied: null, program: "Sprint 20", energy: null, water: null, result: "done" }));
    // Wie oft ein Formatierer entsteht: jeder kostet rund 0.1 ms
    const win = document.getElementById("panel-frame").contentWindow;
    window.__formats = 0;
    win.Intl.DateTimeFormat = new Proxy(win.Intl.DateTimeFormat, { construct: (...call) => { window.__formats += 1; return Reflect.construct(...call); } });
    for (const name of ["toLocaleString", "toLocaleDateString", "toLocaleTimeString"]) {
      const real = win.Date.prototype[name];
      win.Date.prototype[name] = function (...values) { window.__formats += 1; return real.apply(this, values); };
    }
  });
  const list = q.frame.locator(".vz-dlg").first();
  const chart = q.frame.locator(".vz-dlg").nth(1);
  // Erwartet, ohne den Code des Panels gerechnet: jüngster Lauf und Zahl der Läufe in 30 Tagen
  const wanted = (timeZone, hour12) => q.page.evaluate(([timeZone, hour12]) => {
    const DAY = 864e5;
    const wall = (time) => Date.parse(`${new Date(time).toLocaleString("sv", { timeZone }).replace(" ", "T")}Z`);
    const all = window.__server.log.d1;
    const from = (Math.floor(wall(Date.now()) / DAY) - 29) * DAY;
    const last = new Date(all.at(-1).finished);
    return [`${last.toLocaleDateString("de", { day: "numeric", month: "short", timeZone })}, ${last.toLocaleTimeString("de", { hour: "2-digit", minute: "2-digit", hour12, timeZone })}`, all.filter((e) => wall(Date.parse(e.finished)) >= from).length].join("|");
  }, [timeZone, hour12]);
  const got = async () => [await list.locator("tbody .vz-c-finished").first().textContent(), await list.locator('[data-metric="runs"] b').textContent()].join("|");
  // Ein weiterer Lauf: das offene Protokoll liest neu
  const again = async () => {
    await q.page.evaluate(() => { const s = window.__server; const now = new Date().toISOString(); s.log.d1.push({ ...s.log.d1[0], id: now, finished: now }); s.devices[0].finished = now; window.__publish(); });
    await q.page.waitForTimeout(150);
  };
  const same = async (name, timeZone, hour12) => { const [a, b] = [await got(), await wanted(timeZone, hour12)]; check(`${where}: ${name}`, a === b, `${a} statt ${b}`); };
  await q.frame.locator(".vz-tile").first().locator('[title="Protokoll"]').click();
  await list.locator("tbody tr").first().waitFor();
  const formats = await q.page.evaluate(() => window.__formats);
  check(`${where}: Formatierer entstehen nicht je Lauf`, formats < 300, String(formats));
  await same("Protokoll in der Zeitzone des Geräts", "Europe/Zurich");
  await zone("America/New_York");
  await again();
  await same("andere Zeitzone bei offenem Protokoll", "America/New_York");
  await q.page.evaluate(() => { window.__panel.hass = { ...window.__hass("de"), locale: { language: "de", time_format: "12", time_zone: "server" } }; });
  await again();
  await same("anderes Profil bei offenem Protokoll", "Europe/Zurich", true);
  await q.page.evaluate(() => { window.__panel.hass = window.__hass("de"); });
  await again();
  await list.locator('[data-metric="runs"]').click();
  await chart.locator(".vz-hero").waitFor();
  await zone("Asia/Tokyo");
  await chart.locator('[data-tab="7"]').click();
  await chart.locator('[data-tab="30"]').click();
  const [counted, right] = [await chart.locator(".vz-hero b").textContent(), (await wanted("Asia/Tokyo")).split("|")[1]];
  check(`${where}: andere Zeitzone bei offener Statistik`, counted === `${right} Läufe`, `${counted} statt ${right}`);
  // Von Hand geänderte Datei: ein unlesbarer Zeitpunkt zählt nicht und stört nicht
  await q.page.evaluate(() => { window.__server.log.d1.unshift({ ...window.__server.log.d1[0], id: "kaputt", finished: "gestern" }); });
  await again();
  check(`${where}: unlesbarer Zeitpunkt stört nicht`, (await chart.locator(".vz-hero b").textContent()) === `${(await wanted("Asia/Tokyo")).split("|")[1]} Läufe` && !q.errors.length, q.errors.join("; "));
  await q.ctx.close();
}
// Erkanntes Ausräumen ist als ungefähr gekennzeichnet und sagt, woran es erkannt wurde
if (devices.includes(false)) {
  const o = await open(browser);
  await o.page.evaluate(() => {
    const at = (m) => new Date(Date.now() + m * 6e4).toISOString();
    window.__server.log.d1 = [["tap", 7], ["next", 6], ["dryer", 125], ["off", 90], [null, 5], [null, null]].map(([sign, after], i) => ({ id: String(i), start: null, finished: at(-9000 + i * 300), emptied: after === null ? null : at(-9000 + i * 300 + after), emptied_by: sign, program: "A", energy: null, water: null, result: "done" })).reverse();
  });
  await o.frame.locator('.vz-tile [title="Protokoll"]').first().click();
  await o.frame.locator("tbody .vz-c-emptied").first().waitFor();
  const cells = await o.frame.locator("tbody .vz-c-emptied").evaluateAll((all) => all.map((el) => `${el.textContent}|${el.title}`).join(", "));
  check("Ausgeräumt: genau, ungefähr, höchstens", cells === "–|, 0:05|, ca. 1:30|Erkannt: Gerät ausgeschaltet, max. 2:05|Erkannt: Tumbler daneben gestartet, ca. 0:06|Erkannt: nächstes Programm gestartet, 0:07|\"Ausgeräumt\" getippt", cells);
  await o.ctx.close();
}
// Am Telefon steht es ausgeschrieben unter dem Lauf, mit dem Grund; wo nichts bekannt ist, fehlt die Zeile
if (devices.includes(true)) {
  const o = await open(browser, { mobile: true });
  await o.page.evaluate(() => {
    const at = (m) => new Date(Date.now() + m * 6e4).toISOString();
    window.__server.log.d1 = [["tap", 7], ["off", 90], [null, null]].map(([sign, after], i) => ({ id: String(i), start: null, finished: at(-9000 + i * 300), emptied: after === null ? null : at(-9000 + i * 300 + after), emptied_by: sign, program: "A", energy: null, water: null, result: "done" })).reverse();
  });
  await o.frame.locator('.vz-tile [title="Protokoll"]').first().click();
  await o.frame.locator("tbody .vz-c-emptied").first().waitFor({ state: "attached" });
  const lines = await o.frame.locator("tbody .vz-c-emptied").evaluateAll((all) => all.map((el) => (getComputedStyle(el).display === "none" ? "" : ["::before", "", "::after"].map((x) => (x ? (getComputedStyle(el, x).content.match(/"((?:[^"\\]|\\.)*)"/g) || []).map((y) => y.slice(1, -1)).join("") : el.textContent)).join(""))).join("|"));
  check("Handy: Ausgeräumt nach, mit Grund", lines === "|Ausgeräumt nach ca. 1:30 · Gerät ausgeschaltet|Ausgeräumt nach 0:07", lines);
  check("Handy: nichts ragt hinaus", !(await overflow(o.frame)), await overflow(o.frame));
  await o.ctx.close();
}
// In der Schweiz steht auf Deutsch der Punkt, wie in den Meldungen (test_push); Österreich und Deutschland haben das Komma
if (devices.includes(false)) {
  for (const [country, lang, usage, sum] of [["CH", "de", "0.4 kWh", "≤ 2.1 kWh"], ["AT", "de", "0,4 kWh", "≤ 2,1 kWh"], ["CH", "en", "0.4 kWh", "≤ 2.1 kWh"]]) {
    const o = await open(browser, { lang });
    await o.page.evaluate(([where, language]) => { window.__server.country = where; window.__panel.hass = window.__hass(language); window.__publish(); }, [country, lang]);
    const tile = await o.frame.locator(".vz-tile").nth(1).textContent();
    await o.frame.locator(".vz-tile").first().locator(`[title="${lang === "de" ? "Protokoll" : "Log"}"]`).click();
    const box = o.frame.locator(".vz-dlg").first();
    await box.waitFor();
    const cells = await box.locator("tbody .vz-c-energy").allTextContents();
    const sums = await box.locator(".vz-sums b").allTextContents();
    await box.locator('[data-metric="energy"]').click();
    const chart = await o.frame.locator(".vz-dlg").last().textContent();
    const [right, wrong] = usage.includes(",") ? [/\d,\d+ kWh/, /\d\.\d+ kWh/] : [/\d\.\d+ kWh/, /\d,\d+ kWh/];
    check(`Zahlen: ${country}, ${lang}`, tile.includes(usage) && cells.includes(usage) && sums.includes(sum) && right.test(chart) && !wrong.test(chart), `${tile} | ${cells} | ${sums} | ${chart}`);
    await o.ctx.close();
  }
}
await browser.close();
done();
