// Kachel einer Maschine: Ring mit Fortschritt um die Trommel (Entscheid "Kachel B"). Wird nur nachgeführt, nie neu gebaut: sonst spränge die Trommel.
const V = new URL(import.meta.url).search;
const [{ h, icon, iconButton, button }, { drum }, { ICONS }, { translate }] = await Promise.all(["ui", "drum", "icons", "strings"].map((name) => import(`./${name}.js${V}`)));

const RING = 2 * Math.PI * 62;
const MINUTE = 60000;

// Sprache, Zahlen und Uhrzeiten nach dem Profil des Benutzers in Home Assistant; hass ist eine Funktion, weil es bei jeder Änderung neu ist
export function localContext(hass) {
  const language = () => hass()?.locale?.language || hass()?.language || "en";
  // Wie in den Meldungen (texts.py): auf Deutsch in der Schweiz mit Punkt
  const numbers = () => (language() === "de" && hass()?.config?.country === "CH" ? "de-CH" : language());
  return {
    t: (key, values) => translate(language(), key, values),
    number: (value) => value.replace(".", (1.5).toLocaleString(numbers()).charAt(1)),
    format: () => {
      const l = hass()?.locale || {};
      return { locale: { tag: language(), numbers: numbers(), hour12: l.time_format === "12" ? true : l.time_format === "24" ? false : undefined }, timeZone: l.time_zone === "server" ? hass().config?.time_zone : undefined };
    },
  };
}

// Ein Formatierer kostet rund 0.1 ms, beim Protokoll wären es hunderte. Nur für einen Durchgang behalten: die Zeitzone des Geräts kann wechseln
const FORMATS = new Map();
const formatted = (date, tag, options) => {
  if (Number.isNaN(date.getTime())) return String(date);
  if (!FORMATS.size) queueMicrotask(() => FORMATS.clear());
  const key = `${tag}${JSON.stringify(options)}`;
  if (!FORMATS.has(key)) FORMATS.set(key, new Intl.DateTimeFormat(tag, options));
  return FORMATS.get(key).format(date);
};

// Mit always steht das Datum auch bei heute
export function timeText(ctx, value, always = false) {
  const { locale, timeZone } = ctx.format();
  const date = new Date(value);
  const clock = formatted(date, locale.tag, { hour: "2-digit", minute: "2-digit", hour12: locale.hour12, timeZone });
  const day = (d) => formatted(d, "sv", { year: "numeric", month: "numeric", day: "numeric", timeZone });
  if (!always && day(date) === day(new Date())) return clock;
  return `${formatted(date, locale.tag, { day: "numeric", month: "short", timeZone })}, ${clock}`;
}

// Gewähltes Symbol, sonst das der Art; gleich wie in den Meldungen (notifier.py)
export const symbolOf = (options, kind) => (options.symbol in ICONS ? options.symbol : kind);

// Aussehen des Fensters eines Geräts (openDialog): seine Farbe, sein Symbol und "Fenster · Bereich"
export const lookOf = (device, name, options = device?.options, kind = device?.kind) => device && { color: options.color, symbol: symbolOf(options, kind), where: [name, device.area].filter(Boolean).join(" · ") };

// Was die Kachel zeigt, aus dem Stand des Servers und den (evtl. ungespeicherten) Optionen
export function view(ctx, device, options) {
  const { t } = ctx;
  const now = Date.now();
  const start = device.start ? Date.parse(device.start) : null;
  const end = device.end ? Date.parse(device.end) : null;
  const usage = [device.energy && `${ctx.number(device.energy)} kWh`, device.water && `${ctx.number(device.water)} l`].filter(Boolean).join(" · ");
  const out = { mode: "off", percent: 0, state: t(device.reachable ? "idle" : "unreachable"), big: "–", small: "", when: "", program: "", usage: options.show_usage ? usage : "", done: false };
  if (device.phase === "running") {
    const minutes = end ? Math.ceil((end - now) / MINUTE) : null;
    out.mode = "run";
    if (device.reachable) out.state = t("running");
    out.program = device.program || "";
    if (minutes > 0) {
      out.big = `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
      out.small = t("hours");
      if (options.show_end) out.when = t("doneAt", { time: timeText(ctx, end) });
      if (start && end > start) out.percent = Math.min(100, Math.max(1, ((now - start) / (end - start)) * 100));
    } else {
      out.big = t(end ? "soonDone" : "runningBig");
      out.percent = end ? 100 : 0;
    }
  } else if (device.phase === "crease" || device.phase === "done") {
    out.mode = device.phase === "crease" ? "crease" : "done";
    out.state = t(device.phase === "crease" ? "crease" : "finished");
    out.big = t("finished");
    out.percent = 100;
    out.program = device.program || "";
    if (device.finished) out.when = t("since", { time: timeText(ctx, device.finished) });
    out.done = true;
  } else if (device.last_finished) {
    out.program = [t("last", { program: device.last_program || "" }), timeText(ctx, device.last_finished)].join(" · ");
  }
  if (!device.reachable && !out.when && device.contact) out.when = t("seenAt", { time: timeText(ctx, device.contact) });
  return out;
}

// preview: Vorschau in den Einstellungen. panel: mit den Knöpfen des Panels, auf einer Dashboard-Karte ohne. readonly: nur das Protokoll
// Ein Tipp irgendwo auf die Kachel öffnet das Protokoll (Wunsch des Nutzers), ausser auf einen Knopf
export function createTile(ctx, { preview = false, panel = !preview, readonly = false, onSettings, onDevice, onLog, onAcknowledge, onGrab, onKey } = {}) {
  const { t } = ctx;
  const p = Object.fromEntries(["title", "place", "stateText", "bigText", "smallText", "when", "program", "usage", "notice"].map((name) => [name, h("span")]));
  p.title = h("h3");
  p.symbol = h("span", { class: "vz-sym" });
  p.drum = h("div", { class: "vz-drum" });
  p.ring = h("div", { class: "vz-ring" });
  p.ring.innerHTML = `<svg viewBox="0 0 136 136" aria-hidden="true"><circle class="vz-track" cx="68" cy="68" r="62"/><circle class="vz-arc" cx="68" cy="68" r="62" transform="rotate(-90 68 68)"/></svg>`;
  p.ring.append(p.drum);
  for (const name of ["place", "when", "program", "usage"]) p[name].className = "vz-sub";
  p.notice.className = "vz-notice";
  const ack = !preview && !readonly && button(t("unloaded"), { iconName: "check", onclick: (e) => onAcknowledge(e.currentTarget) });
  const edit = panel && !readonly;
  const gear = edit && iconButton("cog", "", () => onSettings());
  const log = panel && iconButton("history", "", (e) => onLog(e.currentTarget));
  const tune = edit && iconButton("tune", "", () => onDevice());
  const grip = edit && iconButton("drag", "", null, { extra: "vz-move", onpointerdown: (e) => onGrab(e, el), onkeydown: (e) => onKey(e, el) });
  // Liegt unter den Knöpfen. Im Panel gibt es für Tastatur und Vorlesen schon den Knopf "Protokoll", auf der Karte ist diese Fläche der Knopf
  const open = !preview && h(panel ? "div" : "button", { class: "vz-open", type: panel ? undefined : "button", onclick: (e) => onLog(e.currentTarget) });
  const el = h("article", { class: "vz-tile" }, open,
    h("div", { class: `vz-tl${edit ? " vz-knobs" : ""}` }, p.symbol, h("div", { class: "vz-tx" }, p.title, p.place), log, tune, gear, grip),
    h("div", { class: "vz-ringrow" }, p.ring, h("div", { class: "vz-info" }, h("span", { class: "vz-state" }, h("i"), p.stateText), h("div", { class: "vz-big" }, p.bigText, p.smallText), p.when, p.program, p.usage)),
    p.notice, ack);
  p.smallText.className = "vz-small-unit";
  const text = (node, value) => {
    if (node.textContent !== value) node.textContent = value;
    node.hidden = !value;
  };
  let key;
  let symbol;
  return {
    el,
    update(device, options = device.options, kind = device.kind) {
      const v = view(ctx, device, options);
      el.className = `vz-tile vz-${v.mode}${kind === "dry" || kind === "other" ? " vz-warm" : ""}${options.animation ? "" : " vz-still"}${options.paused ? " vz-paused" : ""}`;
      el.style.setProperty("--c", options.color);
      const next = `${kind}:${v.mode === "off"}`;
      if (next !== key) p.drum.innerHTML = drum(kind, v.mode === "off");
      key = next;
      if (symbolOf(options, kind) !== symbol) p.symbol.replaceChildren(icon(symbol = symbolOf(options, kind), 22));
      el.querySelector(".vz-arc").style.strokeDasharray = `${(RING * v.percent) / 100} ${RING}`;
      el.querySelector(".vz-arc").style.opacity = v.percent ? 1 : 0;
      text(p.title, device.name);
      text(p.place, [preview && device.area, options.paused && t("paused")].filter(Boolean).join(" · "));
      text(p.stateText, v.state);
      text(p.bigText, v.big);
      text(p.smallText, v.small);
      text(p.when, v.when);
      text(p.program, v.program);
      text(p.usage, v.usage);
      // Hinweis der Maschine, etwa "Bitte Glanzmittel nachfüllen"
      const notice = v.mode !== "crease" && device.status ? device.status : "";
      p.notice.replaceChildren(...(notice ? [icon("alert", 18), h("span", {}, notice)] : []));
      p.notice.hidden = !notice;
      if (ack) ack.hidden = !v.done;
      if (open && !panel) open.setAttribute("aria-label", t("logOf", { name: device.name }));
      if (log) {
        log.setAttribute("aria-label", t("logOf", { name: device.name }));
        log.title = t("log");
      }
      if (edit) {
        gear.setAttribute("aria-label", t("settingsOf", { name: device.name }));
        gear.title = t("settings");
        tune.setAttribute("aria-label", t("deviceOf", { name: device.name }));
        tune.title = t("device");
        grip.setAttribute("aria-label", t("moveOf", { name: device.name }));
        grip.title = t("moveHint");
      }
    },
  };
}
