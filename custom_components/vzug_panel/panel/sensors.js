// Türen und Melder wählen: Hier steht nur das Gewählte. Hinter dem Plus öffnet ein Fenster mit Suche und Filtern (Entscheid "kontakt-v2 A"),
// denn manche Häuser haben Dutzende davon.
const V = new URL(import.meta.url).search;
const { h, icon, button, chips, openDialog, toast } = await import(`./ui.js${V}`);

// Gleiche Grenze wie VISITS in settings.py (Test)
export const MOST = 20;

// items: [{id, name, kind: "door" | "motion", area}]. own(): Bereich der Maschine, er steht zuoberst. warn: Hinweis zu Bewegungsmeldern
export function sensorField(ctx, { label, items, value, own = () => null, warn, onChange }) {
  const { t } = ctx;
  const el = h("div", { class: "vz-sensors", role: "group", "aria-label": label });
  const change = (next) => { value = next; onChange(next); draw(); };
  const known = (id) => items.find((i) => i.id === id) || { id, name: t("missing", { name: id }), kind: "alert", gone: true };
  const add = button(t("addSensor"), { iconName: "plus", extra: "vz-addsensor", "data-key": "addSensor", onclick: () => chooseSensors(ctx, { label, items, value, own: own(), onDone: change }) });
  const draw = () => {
    el.replaceChildren(h("div", { class: "vz-chips" }, value.map(known).map((i) => h("button", {
      type: "button", class: `vz-chip${i.gone ? " vz-missing" : ""}`, "data-id": i.id, title: i.area, "aria-label": t("removeSensor", { name: i.name }),
      onclick: () => { change(value.filter((id) => id !== i.id)); add.focus({ preventScroll: true }); },
    }, icon(i.kind, 18), h("span", {}, i.name), icon("close", 16))), items.length > 0 && add));
    if (!items.length) el.append(h("p", { class: "vz-sub" }, t("nothingToChoose")));
    if (warn && value.some((id) => known(id).kind === "motion")) el.append(h("div", { class: "vz-check", role: "status" }, icon("alert", 18), h("span", {}, t("sensorPassing"))));
  };
  draw();
  return el;
}

function chooseSensors(ctx, { label, items, value, own, onDone }) {
  const { t, root } = ctx;
  let [chosen, query, kind, area] = [[...value], "", "", ""];
  // Bereich der Maschine zuerst, Sensoren ohne Bereich zuletzt
  const rank = (name) => (name === own ? 0 : name ? 1 : 2);
  const areas = [...new Set(items.map((i) => i.area || ""))].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  const kinds = ["door", "motion"].filter((id) => items.some((i) => i.kind === id));
  const list = h("div");
  const count = h("span", { class: "vz-sub vz-left", role: "status" });
  const tally = () => { count.textContent = t("sensorsChosen", { count: chosen.length }); };
  const line = (i) => {
    const el = h("button", { type: "button", class: "vz-sensor", "data-id": i.id, "aria-pressed": String(chosen.includes(i.id)), onclick: () => {
      const on = !chosen.includes(i.id);
      if (on && chosen.length >= MOST) return toast(root, t("sensorsMost", { count: MOST }), true);
      chosen = on ? [...chosen, i.id] : chosen.filter((id) => id !== i.id);
      el.setAttribute("aria-pressed", String(on));
      tally();
    } }, icon(i.kind, 20), h("span", { class: "vz-tx" }, i.name), h("span", { class: "vz-tick" }, icon("check", 16)));
    return el;
  };
  const draw = () => {
    const words = query.toLocaleLowerCase().split(/\s+/).filter(Boolean);
    const hits = items.filter((i) => (!kind || i.kind === kind) && (area === "" || (i.area || "-") === area) && words.every((w) => `${i.name} ${i.area || ""} ${i.id}`.toLocaleLowerCase().includes(w)));
    list.replaceChildren(...areas.map((name) => [name, hits.filter((i) => (i.area || "") === name)]).filter(([, found]) => found.length).map(([name, found]) => {
      const heading = name === "" ? t("noArea") : name === own ? t("ownArea", { name }) : name;
      return h("section", { "aria-label": heading }, h("h3", { class: "vz-sensorhead" }, heading), h("div", { class: "vz-sensorlist" }, found.map(line)));
    }));
    if (!hits.length) list.append(h("p", { class: "vz-sub vz-lead" }, t("noHits")));
  };
  const filter = (name, all, some, set) => some.length > 1 && h("div", { class: "vz-groups" }, chips({ label: name, value: "", items: [{ id: "", label: all }, ...some], onChange: (id) => { set(id); draw(); dialog.content.scrollTop = 0; } }));
  draw();
  tally();
  const dialog = openDialog(root, t, {
    title: t("chooseSensors"), label: `${t("chooseSensors")}: ${label}`,
    body: h("div", { class: "vz-choosesensors" },
      h("label", { class: "vz-search" }, icon("search", 18), h("input", { type: "search", placeholder: t("search"), "aria-label": `${label}: ${t("search")}`, oninput: (e) => { query = e.target.value; draw(); } })),
      filter(t("sensorKind"), t("allKinds"), kinds.map((id) => ({ id, label: t(`filter_${id}`), iconName: id })), (id) => { kind = id; }),
      filter(t("sensorArea"), t("allAreas"), areas.map((name) => ({ id: name || "-", label: name || t("noArea") })), (id) => { area = id; }),
      list),
    footer: [count, button(t("cancel"), { iconName: "close", onclick: () => dialog.close() }), button(t("apply"), { iconName: "check", primary: true, onclick: () => { dialog.close(); onDone(chosen); } })],
  });
}
