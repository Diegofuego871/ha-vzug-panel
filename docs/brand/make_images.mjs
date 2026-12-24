// Bilder für README und Handbuch aus dem echten Panel im Nachbau (tests/panel), alle Daten erfunden, das Telefon im Titelbild ist gezeichnet:
//   cd tests/panel && npm ci && CHROMIUM_PATH=<Chromium> node ../../docs/brand/make_images.mjs [hero|routine|message|group|phones] [de|en]
// Schreibt nach docs/images/<Name>-<Sprache>.png oder .gif. Das Titelbild braucht ffmpeg.
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { startServer } from "../../tests/panel/server.mjs";

const { chromium } = createRequire(new URL("../../tests/panel/lib.mjs", import.meta.url))("playwright-core");
const OUT = fileURLToPath(new URL("../images/", import.meta.url));
mkdirSync(OUT, { recursive: true });
const NOW = new Date("2026-12-19T14:03:30+01:00"); // ein Samstag, Waschtag
const WORDS = {
  de: { wash: "Waschmaschine", dry: "Tumbler", dish: "Geschirrspüler", laundry: "Waschküche", kitchen: "Küche", bath: "Bad", color: "40 °C Buntwäsche", normal: "Normal trocken", auto: "Automatik", salt: "Bitte Glanzmittel nachfüllen",
    motion: "Bewegung Waschküche", routine: "Wäsche-Wecker", text: ["Hol mich hier raus! "], done: "Die Wäsche ist fertig.", usage: "0,5 kWh", ack: "Ausgeräumt", later: "Später erinnern", at: "Fertig um 14:05", left: (m) => `${m} Min.`, day: "Samstag, 19. Dezember", now: "jetzt", clock: ["14:03", "14:04", "14:05"], add: "Restlaufzeit anderer Geräte" },
  en: { wash: "Washing machine", dry: "Dryer", dish: "Dishwasher", laundry: "Laundry room", kitchen: "Kitchen", bath: "Bathroom", color: "40 °C Coloureds", normal: "Normal dry", auto: "Automatic", salt: "Please refill rinse aid",
    motion: "Motion laundry room", routine: "Laundry alarm", text: ["Get me out of here! "], done: "The laundry is done.", usage: "0.5 kWh", ack: "Unloaded", later: "Remind me later", at: "Done at 2:05 PM", left: (m) => `${m} min`, day: "Saturday, December 19", now: "now", clock: ["2:03", "2:04", "2:05"], add: "Time left of other appliances" },
};
const PORT = Number(process.env.PANEL_PORT || 8971);

async function open(browser, lang, { width, height, theme = "light", mobile = false, scale = 2 }) {
  const w = WORDS[lang];
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: scale, isMobile: mobile, hasTouch: mobile, locale: lang === "de" ? "de-CH" : "en-US", timezoneId: "Europe/Zurich" });
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  await page.clock.setFixedTime(NOW);
  // Auswahl der Empfänger, Medienplayer und Melder in der Sprache des Bildes
  await page.addInitScript((words) => {
    let make;
    const choices = (all) => ({ ...all, players: [{ id: "media_player.kitchen", name: words.kitchen }, { id: "media_player.bath", name: words.bath }], visits: [{ id: "binary_sensor.motion", name: words.motion, kind: "motion" }] });
    const wrapped = (language) => { const hass = make(language); const real = hass.callWS; return { ...hass, callWS: async (msg) => (msg.type === "vzug_panel/choices" ? choices(await real(msg)) : real(msg)) }; };
    Object.defineProperty(window, "__hass", { configurable: true, get: () => wrapped, set: (f) => { make = f; } });
  }, { kitchen: w.kitchen, bath: w.bath, motion: w.motion });
  await page.goto(`http://127.0.0.1:${PORT}/?lang=${lang}&theme=${theme}&narrow=${mobile ? 1 : 0}`);
  const frame = page.frameLocator("#panel-frame");
  await frame.locator(".vz-content > *").first().waitFor();
  await page.evaluate((words) => {
    const s = window.__server, now = Date.now();
    const at = (m) => new Date(now + m * 6e4).toISOString();
    Object.assign(s.devices[0], { name: words.wash, area: words.laundry, program: words.color, start: at(-75), end: at(41.5) });
    Object.assign(s.devices[1], { name: words.dry, area: words.laundry, program: words.normal, finished: at(-12) });
    Object.assign(s.devices[2], { name: words.dish, area: words.kitchen, status: words.salt, last_program: words.auto, last_finished: at(-900) });
    s.devices[2].options.color = "#2563eb";
    for (const [id, name] of [["media_player.kitchen", words.kitchen], ["media_player.bath", words.bath], ["binary_sensor.motion", words.motion]]) s.states[id] = { entity_id: id, state: "off", attributes: { friendly_name: name } };
    const quiet = { type: "quiet", entities: ["binary_sensor.motion"], minutes: 0 };
    const push = { type: "push", targets: ["notify.mobile_app_ben"], content: [], hours: null };
    const tone = { type: "sound", players: ["media_player.kitchen"], sound: "bell", volume: 35, repeat: 2, hours: { from: "08:00", to: "20:00" } };
    s.routines = [{ id: "a".repeat(32), name: words.routine, enabled: true, device_id: "d1", event: "done", minutes: 10, conditions: [], steps: [{ ...push }, { type: "wait", minutes: 15 }, { type: "group", minutes: 15, times: 3, conditions: [quiet], steps: [tone, { ...push, content: words.text }] }] }];
    s.rev += 1;
    // Ein Jahr Wäsche: am Wochenende mehr, im Winter etwas mehr Strom; immer gleich "zufällig"
    let seed = 7;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    s.log.d1 = [];
    for (let day = 380; day >= 1; day -= 1) {
      const date = new Date(now - day * 864e5);
      const runs = [0, 6].includes(date.getDay()) ? 1 + (random() > 0.4) : random() > 0.62 ? 1 : 0;
      for (let i = 0; i < runs; i += 1) {
        const end = now - day * 864e5 - i * 72e5, minutes = Math.round(70 + random() * 60);
        s.log.d1.push({ id: `${day}/${i}`, start: new Date(end - minutes * 6e4).toISOString(), finished: new Date(end).toISOString(), emptied: null, program: words.color, energy: (0.35 + random() * 0.6 + (day < 45 ? 0 : 0.12)).toFixed(1), water: String(Math.round(55 + random() * 45)), result: "done" });
      }
    }
    window.__state("sun.sun", "above_horizon");
    window.__publish();
  }, { ...w, left: null });
  return { page, frame, ctx, w };
}
const label = (lang, key, name) => ({ edit: { de: "Bearbeiten", en: "Edit" }, flow: { de: "Ablauf ansehen", en: "View sequence" } })[key][lang] + `: ${name}`;
// Schriften geladen, Fenster ganz offen
const settle = async (page) => { await page.evaluate(() => document.fonts.ready); await page.waitForTimeout(600); };
const edit = async ({ page, frame, w }, lang) => {
  await frame.locator(".vz-routines").click();
  await frame.locator(`.vz-dlg [title="${label(lang, "edit", w.routine)}"]`).click();
  const dlg = frame.locator(".vz-dlg").nth(1);
  await dlg.waitFor();
  await page.evaluate(() => document.activeElement?.blur());
  return dlg;
};
const steps = (page, list) => page.evaluate((value) => { const s = window.__server; s.routines[0].steps = value; s.rev += 1; window.__publish(); }, list);

// Titelbild: Panel links, gezeichnetes Telefon rechts. Jedes Bild wird einzeln gestellt, damit die Trommeln gleichmässig laufen
const FPS = 12, LENGTH = 10, SOON = 1.6, DONE = 3.2, TAP = 7;
async function hero(browser, lang) {
  const at = await open(browser, lang, { width: 1180, height: 470, scale: 1 });
  const { page, frame, w } = at;
  await page.addStyleTag({ content: `
    #panel-frame { width: 856px !important; height: 470px; }
    .phone { position: absolute; left: 872px; top: 26px; width: 262px; height: 560px; padding: 9px; border-radius: 48px; background: #0b0f14; box-shadow: 0 24px 60px rgba(15,23,42,.32), inset 0 0 0 2px #39424d; font-family: Inter, system-ui, sans-serif; color: #fff; }
    .screen { position: relative; height: 100%; border-radius: 40px; overflow: hidden; background: linear-gradient(160deg, #0f766e 0%, #134e4a 34%, #1e1b4b 100%); }
    .island { position: absolute; left: 50%; top: 11px; width: 76px; height: 22px; margin-left: -38px; border-radius: 11px; background: #000; }
    .day { margin-top: 50px; text-align: center; font-size: 13px; font-weight: 600; opacity: .85; } .clock { text-align: center; font-size: 62px; line-height: 1.05; font-weight: 700; letter-spacing: -2px; opacity: .95; }
    .note { position: absolute; left: 10px; right: 10px; top: 158px; padding: 12px; border-radius: 20px; background: rgba(255,255,255,.2); font-size: 12.5px; line-height: 1.4; }
    .note .top { display: flex; align-items: center; gap: 8px; font-weight: 700; font-size: 13px; } .note .top .now { margin-left: auto; font-weight: 500; font-size: 11px; opacity: .75; }
    .dot { display: grid; place-items: center; width: 26px; height: 26px; border-radius: 8px; background: #0d9488; } .dot svg { width: 17px; height: 17px; fill: #fff; }
    .note p { margin: 6px 0 0; } .bar { height: 7px; margin-top: 10px; border-radius: 4px; background: rgba(255,255,255,.25); } .bar i { display: block; height: 100%; border-radius: 4px; background: #5eead4; }
    .row { display: flex; justify-content: space-between; margin-top: 6px; font-weight: 600; } .acts { display: grid; gap: 6px; margin-top: 10px; } .acts b { padding: 9px; border-radius: 12px; background: rgba(255,255,255,.2); text-align: center; font-size: 12.5px; }
    .tap { position: absolute; width: 40px; height: 40px; border-radius: 50%; background: rgba(255,255,255,.75); }` });
  const symbol = await page.evaluate(async () => (await import("/vzug_panel_files/icons.js?v=test")).ICONS?.["washing-machine"] || "");
  await page.evaluate(([words, path]) => {
    const s = window.__server;
    s.devices = s.devices.slice(0, 2);
    const icon = `<span class="dot"><svg viewBox="0 0 24 24"><path d="${path}"/></svg></span>`;
    document.body.insertAdjacentHTML("beforeend", `<div class="phone"><div class="screen"><div class="island"></div><div class="day">${words.day}</div><div class="clock"></div>
      <div class="note live"><div class="top">${icon}<span>${words.wash}</span></div><div class="bar"><i></i></div><div class="row"><span>${words.at}</span><span class="left"></span></div></div>
      <div class="note push"><div class="top">${icon}<span>${words.wash}</span><span class="now">${words.now}</span></div><p>${words.done} ${words.color}, ${words.usage}, 46 l.</p><div class="acts"><b class="ack">${words.ack}</b><b>${words.later}</b></div><div class="tap"></div></div></div></div>`);
  }, [{ ...w, left: null }, symbol]);
  // Minuten zählen ab dem Ende um 14:05
  const end = new Date("2026-12-19T14:05:00+01:00").getTime();
  const phase = async (values) => (await page.clock.setFixedTime(end + values.now * 6e4), page.evaluate(([v, end]) => {
    const t = (m) => (m === null ? null : new Date(end + m * 6e4).toISOString());
    const d = window.__server.devices[0];
    Object.assign(d, v, { start: t(v.start), end: t(v.end), finished: t(v.finished), last_finished: t(v.last_finished) });
    window.__publish();
  }, [{ program: w.color, start: null, end: null, finished: null, last_finished: null, last_program: null, energy: "0.5", water: "46", ...values }, end]));
  const stages = [[0, { now: -1.7, phase: "running", start: -117, end: 0 }], [SOON, { now: -0.8, phase: "running", start: -117, end: 0 }], [DONE, { now: 0.1, phase: "done", finished: 0 }], [TAP + 0.35, { now: 0.2, phase: "idle", program: null, last_program: w.color, last_finished: 0 }]];
  const dir = mkdtempSync(join(tmpdir(), "vzug-hero-"));
  let stage = -1;
  for (let i = 0; i < FPS * LENGTH; i += 1) {
    const t = i / FPS;
    while (stages[stage + 1]?.[0] <= t) { stage += 1; await phase(stages[stage][1]); }
    await page.evaluate(([now, words, SOON, DONE, TAP]) => {
      const root = window.__panel.shadowRoot;
      for (const a of root.querySelector(".vz-content").getAnimations({ subtree: true })) if (a instanceof document.getElementById("panel-frame").contentWindow.CSSTransition) a.finish(); else { a.pause(); a.currentTime = now * 1000; }
      const $ = (q) => document.querySelector(q);
      const ease = (from, length) => { const x = Math.min(1, Math.max(0, (now - from) / length)); return 1 - (1 - x) ** 3; };
      $(".clock").textContent = words.clock[now < SOON ? 0 : now < DONE ? 1 : 2];
      $(".left").textContent = words.minutes[now < SOON ? 0 : 1];
      $(".bar i").style.width = now < SOON ? "97%" : "99%";
      $(".live").style.opacity = 1 - ease(DONE, 0.25);
      const come = ease(DONE + 0.25, 0.55), go = ease(TAP + 0.35, 0.4);
      $(".push").style.opacity = come * (1 - go);
      $(".push").style.transform = `translateY(${(1 - come) * -46}px) scale(${1 - go * 0.12})`;
      const open = ease(DONE + 1.5, 0.4);
      $(".acts").style.cssText = `opacity:${open};max-height:${open * 90}px;margin-top:${open * 10}px;overflow:hidden`;
      const press = ease(TAP - 0.5, 0.3), ack = $(".ack");
      $(".tap").style.cssText = `left:${ack.offsetLeft + ack.offsetWidth / 2 - 20}px;top:${ack.offsetTop + ack.offsetHeight / 2 - 20 + (1 - press) * 40}px;opacity:${press * (1 - go) * 0.8};transform:scale(${now > TAP && now < TAP + 0.2 ? 0.75 : 1})`;
      ack.style.background = now > TAP ? "#0d9488" : "";
    }, [t, { clock: w.clock, minutes: [w.left(2), w.left(1)] }, SOON, DONE, TAP]);
    await page.screenshot({ path: join(dir, `${String(i).padStart(4, "0")}.png`) });
  }
  const files = ["-framerate", String(FPS), "-i", join(dir, "%04d.png")];
  execFileSync("ffmpeg", ["-loglevel", "error", "-y", ...files, "-filter_complex", "split[a][b];[a]palettegen=max_colors=160:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", `${OUT}hero-${lang}.gif`]);
  rmSync(dir, { recursive: true });
  await at.ctx.close();
}

// Fenster auf demselben weichen Grund wie die Telefone
const GROUND = "linear-gradient(120deg,#ccfbf1,#e0f2fe 55%,#ede9fe)";
async function present(browser, dlg, file) {
  const { width, height } = await dlg.boundingBox();
  const shot = (await dlg.screenshot()).toString("base64");
  const radius = await dlg.evaluate((el) => getComputedStyle(el).borderTopLeftRadius);
  const page = await browser.newPage({ viewport: { width: Math.round(width) + 112, height: Math.round(height) + 96 }, deviceScaleFactor: 1.6 });
  await page.setContent(`<style>body{margin:0;height:100vh;display:grid;place-items:center;background:${GROUND}} img{display:block;width:${width}px;border-radius:${radius};box-shadow:0 24px 50px rgba(15,23,42,.28)}</style><img src="data:image/png;base64,${shot}">`);
  await page.screenshot({ path: `${OUT}${file}.png` });
  await page.close();
}

async function routine(browser, lang) {
  const at = await open(browser, lang, { width: 900, height: 900 });
  const dlg = await edit(at, lang);
  await settle(at.page);
  // Das Fenster ist höchstens 840 px hoch: ab "Dann" zeigen, bis zur Gruppe "Wiederholen"
  await dlg.evaluate((el) => { const body = el.querySelector(".vz-db"); const first = el.querySelector(".vz-grip"); body.scrollTop += first.getBoundingClientRect().top - body.getBoundingClientRect().top - 98; });
  await at.page.waitForTimeout(200);
  await present(browser, dlg, `routine-${lang}`);
  await at.ctx.close();
}

async function message(browser, lang) {
  const at = await open(browser, lang, { width: 900, height: 860 });
  await at.page.evaluate(() => { const t = (m) => new Date(Date.now() + m * 6e4).toISOString(); Object.assign(window.__server.devices[1], { phase: "running", status: null, start: t(-60), end: t(23), finished: null }); });
  await steps(at.page, [{ type: "push", targets: ["notify.mobile_app_ben"], hours: null, content: [...at.w.text, { key: "energy" }, ", ", { key: "water" }, ".\n", { key: "others", devices: ["*"] }] }]);
  const dlg = await edit(at, lang);
  await dlg.locator('[data-key="step0"]').click();
  await dlg.locator('[data-key="content"]').click();
  const popup = at.frame.locator(".vz-dlg").nth(2);
  await popup.waitFor();
  await settle(at.page);
  await present(browser, popup, `message-${lang}`);
  await at.ctx.close();
}

// Drei Telefone nebeneinander: Panel, Ablauf, Statistik
async function phones(browser, lang) {
  const shots = [];
  for (const view of ["panel", "flow", "stats"]) {
    const at = await open(browser, lang, { width: 390, height: 844, theme: "dark", mobile: true });
    if (view === "flow") {
      await at.frame.locator(".vz-routines").click();
      await at.frame.locator(`.vz-dlg [title="${label(lang, "flow", at.w.routine)}"]`).click();
      await at.frame.locator(".vz-dlg").nth(1).waitFor();
    }
    if (view === "stats") {
      await at.frame.locator(`.vz-tile [title="${lang === "de" ? "Protokoll" : "Log"}"]`).first().click();
      await at.frame.locator('.vz-sums [data-metric="energy"]').click();
      await at.frame.locator(".vz-dlg").nth(1).locator('[data-tab="365"]').click();
    }
    await settle(at.page);
    shots.push((await at.page.screenshot()).toString("base64"));
    await at.ctx.close();
  }
  const page = await browser.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 1.6 });
  await page.setContent(`<style>body{margin:0;height:800px;display:flex;justify-content:center;align-items:center;gap:36px;background:${GROUND}}
    div{padding:9px;border-radius:50px;background:#0b0f14;box-shadow:0 24px 50px rgba(15,23,42,.35)} img{display:block;width:326px;border-radius:41px}</style>${shots.map((s) => `<div><img src="data:image/png;base64,${s}"></div>`).join("")}`);
  await page.screenshot({ path: `${OUT}phones-${lang}.png` });
  await page.close();
}

const JOBS = { hero, routine, message, phones };
const wanted = process.argv.slice(2);
const pick = (all) => { const some = all.filter((x) => wanted.includes(x)); return some.length ? some : all; };
const server = await startServer(PORT);
await Promise.all(pick(["de", "en"]).map(async (lang) => {
  // Zeitfelder folgen der Sprache des Browsers, nicht der Seite
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, args: [`--lang=${lang === "de" ? "de-CH" : "en-US"}`], env: { ...process.env, LANGUAGE: lang === "de" ? "de_CH" : "en_US" } });
  for (const name of pick(Object.keys(JOBS))) { await JOBS[name](browser, lang); console.log(`${name}-${lang}`); }
  await browser.close();
}));
server.close();
