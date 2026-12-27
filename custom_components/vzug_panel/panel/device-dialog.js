// Fenster "Gerät": alles, was das Gerät anbietet. Zeigt und bedient die Entitäten von Home Assistant, dieselben wie Automatisierungen und Dashboards.
const V = new URL(import.meta.url).search;
const [{ h, icon, button, badge, toggle, openDialog, confirm }, { ICONS }, { lookOf, timeText }] = await Promise.all(["ui", "icons", "tiles"].map((name) => import(`./${name}.js${V}`)));

const OFFLINE = ["unavailable", "unknown"];
// Steht schon auf der Kachel
const ON_TILE = ["status", "program", "end"];
const ABOUT = ["connection", "errors", "zh_mode", "cloud", "firmware", "refresh", "check_update", "message"];
const EDITABLE = ["switch", "number", "select"];

function groupOf(entry, state) {
  const [domain] = entry.entity_id.split(".");
  const key = entry.translation_key;
  if (["energy", "water"].includes(state.attributes.device_class) || (state.attributes.icon === "mdi:leaf" && !EDITABLE.includes(domain))) return "usage";
  if (key) return ABOUT.includes(key) ? "about" : ON_TILE.includes(key) ? null : "program";
  return EDITABLE.includes(domain) ? "options" : "about";
}

export function openDevice(ctx, deviceId) {
  const { t, root } = ctx;
  const device = () => ctx.data().devices.find((d) => d.id === deviceId);
  const stateOf = (id) => ctx.hass().states[id];
  const show = (state, value) => ctx.hass().formatEntityState(state, value);
  let seen = []; // was die Zeilen zuletzt gelesen haben; leer heisst: bei der nächsten Änderung im Haus alle nachführen
  const run = (el, id, service, data) => ctx.busy(el, () => ctx.hass().callService(id.split(".")[0], service, data, { entity_id: id }, false)).finally(() => { seen = []; });

  const nameOf = (entry) => {
    const full = stateOf(entry.entity_id).attributes.friendly_name || entry.entity_id;
    const prefix = `${device()?.ha_name} `; // Home Assistant kennt den Anzeigenamen nicht
    return entry.name || (full.startsWith(prefix) ? full.slice(prefix.length) : full);
  };

  // Jede Zeile führt sich selbst nach. Während eines Aufrufs bleibt stehen, was gewählt wurde; scheitert er, gilt wieder der Stand des Geräts
  function control(id, el, read, write) {
    let pending = false;
    const sync = () => { if (!pending) read(stateOf(id)); };
    write(async (service, data) => {
      pending = true;
      await run(null, id, service, data);
      pending = false;
      sync();
    });
    return { el, sync };
  }

  const makers = {
    switch(id, name) {
      let send;
      const el = toggle(name, false, (on) => send(on ? "turn_on" : "turn_off"));
      return control(id, el, (s) => { el.setAttribute("aria-checked", String(s.state === "on")); el.disabled = OFFLINE.includes(s.state); }, (fn) => { send = fn; });
    },
    number(id, name) {
      let send;
      const slider = stateOf(id).attributes.mode === "slider";
      const out = h("span", { class: "vz-val" });
      const input = h("input", { type: slider ? "range" : "number", inputmode: slider ? undefined : "numeric", "aria-label": name });
      const label = () => { out.textContent = slider ? input.value : stateOf(id).attributes.unit_of_measurement || ""; };
      input.addEventListener("input", label);
      input.addEventListener("change", () => {
        input.value = Math.min(Number(input.max), Math.max(Number(input.min), Number(input.value) || 0));
        label();
        send("set_value", { value: Number(input.value) });
      });
      // Wer den Regler hält, bestimmt: eine Änderung im Haus stellte ihn sonst zurück, und beim Loslassen ginge nichts ans Gerät
      let held = null; // Zeiger, der ihn hält
      let timer;
      const release = (e) => {
        if (e.pointerId !== held) return;
        for (const type of ["pointerup", "pointercancel"]) removeEventListener(type, release, true);
        // "change" kommt erst nach dem Loslassen
        timer = setTimeout(() => { held = null; if (input.isConnected) row.sync(); }, 300);
      };
      if (slider) input.addEventListener("pointerdown", (e) => {
        clearTimeout(timer);
        held = e.pointerId;
        for (const type of ["pointerup", "pointercancel"]) addEventListener(type, release, true);
      });
      const row = control(id, h("span", { class: "vz-num" }, input, out), (s) => {
        if (held !== null || (input === root.activeElement && !slider)) return;
        for (const name of ["min", "max", "step"]) input[name] = s.attributes[name];
        input.disabled = OFFLINE.includes(s.state);
        input.value = input.disabled ? s.attributes.min : s.state;
        label();
        if (input.disabled) out.textContent = "–";
      }, (fn) => { send = fn; });
      return row;
    },
    select(id, name) {
      let send;
      let shown;
      const el = h("select", { class: "vz-select", "aria-label": name, onchange: () => send("select_option", { option: el.value }) });
      return control(id, el, (s) => {
        const options = s.attributes.options || [];
        const key = JSON.stringify(options);
        // Ohne gültige Wahl steht "–" zuoberst, sonst täuschte die Liste die erste Möglichkeit vor
        if (key !== shown) el.replaceChildren(h("option", { value: "", disabled: true, hidden: true }, "–"), ...options.map((o) => h("option", { value: o }, show(s, o))));
        shown = key;
        el.value = options.includes(s.state) ? s.state : "";
        el.disabled = s.state === "unavailable";
      }, (fn) => { send = fn; });
    },
    button(id, name, entries) {
      const [what, verb] = name.includes(": ") ? name.split(/: (.*)/) : [name, t("run")];
      const el = button(verb, { "aria-label": name, onclick: async () => {
        if (await confirm(root, t, { title: `${name}?`, text: t(entries.find((e) => e.entity_id === id).translation_key ? "runText" : "resetText"), ok: verb })) await run(el, id, "press");
      } });
      return { el, title: what, sync: () => { el.disabled = stateOf(id).state === "unavailable"; } };
    },
    update(id, name, entries) {
      const search = entries.find((e) => e.translation_key === "check_update")?.entity_id;
      const text = h("span", { class: "vz-val" });
      const install = button(t("install"), { primary: true, onclick: async () => {
        if (await confirm(root, t, { title: t("installTitle"), text: t("installText"), ok: t("install"), danger: false })) await run(install, id, "install");
      } });
      const find = button(t("search"), { iconName: "search", "aria-label": t("searchUpdate"), onclick: () => run(find, search, "press") });
      return {
        el: h("span", { class: "vz-num" }, text, install, find),
        sync() {
          const { state, attributes: a } = stateOf(id);
          const [off, busy] = [state === "unavailable", !!a.in_progress];
          text.textContent = off ? "–" : busy ? t("installing", { percent: a.update_percentage ?? 0 }) : t(state === "on" ? "updateReady" : "upToDate", { version: a.installed_version || "–" });
          install.hidden = off || busy || state !== "on";
          find.hidden = !search || off || busy || state === "on";
        },
      };
    },
    sensor(id) {
      const el = h("span", { class: "vz-val" });
      return { el, sync() {
        const s = stateOf(id);
        el.textContent = OFFLINE.includes(s.state) ? "–" : s.attributes.codes?.length ? s.attributes.codes.join(", ") : show(s);
      } };
    },
  };
  makers.binary_sensor = makers.sensor;

  const body = h("div");
  let rows = [];
  let refresh = null;
  const again = button(t("readAgain"), { iconName: "sync", extra: "vz-left", onclick: () => run(again, refresh, "press") });

  function build(entries) {
    const groups = { options: [], program: [], usage: [], about: [] };
    rows = [];
    seen = [];
    refresh = entries.find((e) => e.translation_key === "refresh")?.entity_id;
    again.hidden = !refresh;
    const rank = ["select", "number", "switch", "sensor", "binary_sensor", "update", "button"];
    const list = entries.filter((e) => !["refresh", "check_update", "card", "unloaded"].includes(e.translation_key)).map((entry) => ({ entry, id: entry.entity_id, domain: entry.entity_id.split(".")[0], name: nameOf(entry) }));
    list.sort((a, b) => rank.indexOf(a.domain) - rank.indexOf(b.domain) || a.name.localeCompare(b.name));
    for (const { entry, id, domain, name } of list) {
      const group = groupOf(entry, stateOf(id));
      if (!group || !makers[domain]) continue;
      const row = makers[domain](id, name, entries);
      rows.push({ id, sync: row.sync });
      const mdi = (stateOf(id).attributes.icon || "").replace("mdi:", "");
      groups[group].push(h("div", { class: "vz-set", "data-entity": id }, group === "options" && badge(mdi in ICONS ? mdi : "tune"), h("b", {}, row.title || name), row.el));
    }
    const part = (title, items, empty) => (items.length || empty) && [h("h3", { class: "vz-ch" }, title), items.length ? h("div", {}, items) : h("p", { class: "vz-sub vz-why" }, empty)];
    body.replaceChildren(notice, h("div", { class: "vz-cols" },
      h("div", {}, part(t("options"), groups.options, t("noOptions")), part(t("program"), groups.program)),
      h("div", {}, part(t("usageTitle"), groups.usage), part(t("device"), groups.about),
        h("a", { class: "vz-btn vz-more", href: `/config/devices/device/${deviceId}`, target: "_top" }, t("openInHa")))));
  }

  const notice = h("p", { class: "vz-notice", hidden: true });
  let known;
  let entries = [];
  let key;
  function sync() {
    const hass = ctx.hass();
    if (!device()) return;
    // Home Assistant meldet jede Änderung im ganzen Haus: die Liste nur neu suchen, wenn sich das Verzeichnis geändert hat
    if (hass.entities !== known) {
      known = hass.entities;
      entries = Object.values(known || {}).filter((e) => e.device_id === deviceId && e.platform === "vzug_panel");
    }
    const here = entries.filter((e) => stateOf(e.entity_id));
    const next = here.map((e) => `${e.entity_id}:${e.name}`).join();
    if (next !== key) build(here);
    key = next;
    // Nur nachführen, wenn sich an diesem Gerät etwas geändert hat. Der Fokus zählt mit: ein Zahlenfeld liest nicht, solange er darin steht
    const now = [hass.locale, hass.language, hass.formatEntityState, root.activeElement, ...rows.map((row) => stateOf(row.id))];
    if (now.length !== seen.length || now.some((value, i) => value !== seen[i])) for (const row of rows) row.sync();
    seen = now;
    const mode = here.find((e) => e.translation_key === "zh_mode");
    const text = !device().reachable ? [t("unreachableText"), device().contact && `${t("seenAt", { time: timeText(ctx, device().contact) })}.`].filter(Boolean).join(" ") : mode && ["off", "display"].includes(stateOf(mode.entity_id).state) ? t("displayOnly") : "";
    if (notice.dataset.text !== text) notice.replaceChildren(icon("alert", 18), h("span", {}, text));
    notice.dataset.text = text;
    notice.hidden = !text;
  }
  sync();
  const stops = [ctx.onHass(sync), ctx.onData(sync)];
  const dialog = openDialog(root, t, {
    title: device().name, label: t("deviceOf", { name: device().name }), look: lookOf(device(), t("device")), body, onClose: () => stops.forEach((stop) => stop()),
    footer: [again, button(t("close"), { iconName: "close", onclick: () => dialog.close() })],
  });
  return dialog;
}
