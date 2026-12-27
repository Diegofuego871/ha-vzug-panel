// Routinen: Liste und Editor als Ablauf von oben nach unten (Entscheid "Routinen A").
const V = new URL(import.meta.url).search;
const [{ h, icon, button, iconButton, badge, toggle, chips, picker, stepper, minuteStepper, field, section, toggleRow, openDialog, confirm, toast, phoneItems }, { lookOf }, { STEPS, CONDITIONS, openFlow, silenced }, { contentPart, contentText }, { sensorField }] = await Promise.all(["ui", "tiles", "flow", "content", "sensors"].map((name) => import(`./${name}.js${V}`)));

const EVENTS = { done: "check", soon: "timer", crease: "hanger", start: "play" };
// Filter in der Auswahl einer Entität, mit Symbol
const FILTERS = { motion: "motion", door: "door", person: "home", light: "bulb", switch: "power", cover: undefined, sensor: "state", media: "speaker", other: undefined };
const CLASSES = { motion: "motion", occupancy: "motion", presence: "motion", moving: "motion", door: "door", window: "door", garage_door: "door", opening: "door" };
const DOMAINS = { person: "person", device_tracker: "person", light: "light", switch: "switch", input_boolean: "switch", cover: "cover", sensor: "sensor", media_player: "media" };
const filterOf = (id, attributes) => {
  const domain = id.split(".")[0];
  return domain === "binary_sensor" ? CLASSES[attributes.device_class] || "sensor" : DOMAINS[domain] || "other";
};
// "Erinnern" wiederholt sich schon selbst, und eine Gruppe in einer Gruppe versteht niemand mehr
const NOT_IN_GROUP = ["remind", "group"];

const newStep = (type, choices) => ({
  push: { type, targets: [], content: [] },
  sound: { type, players: [], sound: choices.sounds[0], volume: 35, repeat: 1 },
  action: { type, entity_id: "", service: "" },
  wait: { type, minutes: 30 },
  remind: { type, targets: [], content: [], minutes: 30, times: 3, unless: [] },
  group: { type, minutes: 30, times: 3, conditions: [], steps: [] },
})[type];
const newCondition = (type) => ({ time: { type, from: "07:00", to: "22:00" }, home: { type }, after: { type, minutes: 30 }, quiet: { type, entities: [], minutes: 0 }, state: { type, entity_id: "", state: "", minutes: 0, since: false } })[type];

// Einen Ton auf diesem Gerät anhören, nicht auf dem Medienplayer. Er kommt mit der Anmeldung von Home Assistant und wird vorausgeladen: das iPhone
// spielt nur, was direkt beim Tippen startet.
function tonePlayer({ t, root, hass }) {
  const loaded = new Map();
  let playing = null;
  let closed = false;
  let el = null;
  const load = async (id) => {
    const answer = await hass().fetchWithAuth(`/api/vzug_panel/sound/1/${id}.mp3`);
    if (!answer.ok) throw new Error(String(answer.status));
    const blob = await answer.blob();
    if (closed || loaded.has(id)) return;
    const audio = new Audio(URL.createObjectURL(blob));
    audio.addEventListener("ended", () => { if (playing === audio) stop(); });
    loaded.set(id, audio);
  };
  const paint = () => {
    if (!el) return;
    el.replaceChildren(icon(playing ? "stop" : "play"));
    el.title = t(playing ? "listenStop" : "listen");
    el.setAttribute("aria-label", el.title);
  };
  const stop = () => {
    playing?.pause();
    if (playing) playing.currentTime = 0;
    playing = null;
    paint();
  };
  const play = async (id) => {
    if (playing) return stop();
    let audio;
    try {
      if (!loaded.has(id)) await load(id);
      if (closed || playing) return;
      audio = loaded.get(id);
      playing = audio;
      paint();
      await audio.play();
    } catch (err) {
      // Angehalten, bevor der Ton begann, ist kein Fehler
      if (closed || (audio && playing !== audio)) return;
      stop();
      toast(root, t("err_listen"), true);
    }
  };
  return {
    stop,
    button: (current) => {
      const own = iconButton("play", t("listen"), () => play(current()));
      el = own;
      return own;
    },
    // Misslingt das Vorausladen, versucht es der Knopf nochmals und meldet den Fehler
    prepare: (id) => { stop(); if (!loaded.has(id)) load(id).catch(() => {}); },
    close: () => { stop(); closed = true; for (const audio of loaded.values()) URL.revokeObjectURL(audio.src); },
  };
}

// Die Routine für ein anderes Gerät. Steht dieses darin als "anderes Gerät", tritt das bisherige an seine Stelle
export function copyOf(routine, name, from, to) {
  const { id: _, ...copy } = structuredClone(routine);
  const steps = copy.steps.flatMap((step) => (step.type === "group" ? step.steps : [step]));
  for (const piece of steps.flatMap((step) => step.content || [])) if (piece.devices && from !== to) piece.devices = [...new Set(piece.devices.map((other) => (other === to ? from : other)))];
  return { ...copy, name, device_id: to, enabled: false };
}

function openCopy(ctx, routine) {
  const { t, root } = ctx;
  const { devices, routines } = ctx.data();
  const own = devices.find((d) => d.id === routine.device_id);
  const others = devices.filter((d) => d !== own);
  let target = own || others[0];
  // Der Name des Geräts im Titel geht mit: "Waschmaschine Ende" heisst beim Tumbler "Tumbler Ende"
  const proposal = () => {
    if (target !== own) return (own?.name && routine.name.includes(own.name) ? routine.name.replace(own.name, () => target.name) : routine.name).slice(0, 60).trim();
    const taken = routines.filter((r) => r.device_id === own.id).map((r) => r.name);
    for (let count = 1; ; count += 1) {
      const end = ` (${t("copyWord")}${count > 1 ? ` ${count}` : ""})`;
      const name = routine.name.slice(0, 60 - end.length).trim() + end;
      if (!taken.includes(name)) return name;
    }
  };
  let typed = false;
  const name = h("input", { class: "vz-input", maxlength: 60, value: proposal(), oninput: () => { typed = true; } });
  const where = h("select", { class: "vz-select vz-wide", onchange: () => { target = devices.find((d) => d.id === where.value); if (!typed) name.value = proposal(); } },
    own && h("option", { value: own.id }, t("copyHere", { name: own.name })), others.map((d) => h("option", { value: d.id }, [d.name, d.area].filter(Boolean).join(" · "))));
  const ok = button(t("duplicate"), { iconName: "copy", primary: true, onclick: async () => {
    if (!name.value.trim()) return toast(root, t("needName"), true);
    if (!(await ctx.busy(ok, () => ctx.call("save_routine", { routine: copyOf(routine, name.value.trim(), routine.device_id, target.id), rev: ctx.data().rev })))) return;
    dialog.close();
    toast(root, t("copied", { name: target.name }));
  } });
  const dialog = openDialog(root, t, {
    title: t("copyTitle"), small: true, body: [field(t("copyTo"), where), field(t("name"), name), h("p", { class: "vz-sub" }, t("copyText"))],
    footer: [button(t("cancel"), { iconName: "close", onclick: () => dialog.close() }), ok],
  });
}

// Liste der Routinen, mit deviceId nur die eines Geräts. Führt sich selbst nach, bis stop aufgerufen wird.
export function routineList(ctx, deviceId) {
  const { t, root } = ctx;
  const list = h("div", { class: "vz-flow" });
  // Schalter der Liste speichern nacheinander. Eine eigene Änderung davor erhöht den Stand um eins; jede andere Abweichung bleibt ein Konflikt
  const own = new Map();
  const wanted = new Map();
  let queue = Promise.resolve();
  const turn = (routine, enabled) => {
    let { rev } = ctx.data();
    wanted.set(routine.id, enabled);
    queue = queue.then(async () => {
      while (own.has(rev)) rev = own.get(rev);
      if (await ctx.busy(null, () => ctx.call("save_routine", { routine: { ...routine, enabled }, rev }))) own.set(rev, rev + 1);
      else {
        wanted.clear();
        draw();
      }
    });
  };
  const edit = (routine) => openEditor(ctx, routine, deviceId);
  const draw = () => {
    const { devices } = ctx.data();
    const routines = ctx.data().routines.filter((r) => !deviceId || r.device_id === deviceId);
    for (const r of routines) if (wanted.get(r.id) === r.enabled) wanted.delete(r.id); // angekommen
    list.replaceChildren(...(routines.length ? routines.map((r) => {
      const device = devices.find((d) => d.id === r.device_id);
      // Mit dem Gerät darüber liest es sich als Satz: "Waschmaschine" "ist fertig"
      const what = !device ? t("deviceGone") : deviceId ? `${device.name} ${t(`event_${r.event}`)}` : t(`event_${r.event}`);
      const look = !deviceId && lookOf(device);
      const gone = silenced(r, device?.options).push;
      const of = look && h("span", { class: "vz-of", style: `--c:${look.color}` }, h("span", {}, icon(look.symbol, 15)), h("span", {}, device.name));
      return h("div", { class: "vz-step", "data-id": r.id }, badge(device ? EVENTS[r.event] : "alert"),
        toggle(t("enabledOf", { name: r.name }), wanted.get(r.id) ?? r.enabled, (enabled) => turn(r, enabled)),
        h("div", { class: "vz-tx" }, h("b", {}, r.name), of, h("span", { class: "vz-sub" }, `${what}${device?.options.paused ? ` · ${t("paused")}` : ""}`),
          gone.length > 0 && h("span", { class: "vz-instead", title: t("flowInstead") }, icon("bell", 15), h("span", {}, t("instead", { names: phoneItems(gone).map((p) => p.name).join(", ") })))),
        h("div", { class: "vz-acts" }, iconButton("eye", t("flowOf", { name: r.name }), () => openFlow(ctx, r.id, edit)), iconButton("pen", t("editOf", { name: r.name }), () => edit(r)), devices.length > 0 && iconButton("copy", t("copyRoutineOf", { name: r.name }), () => openCopy(ctx, r)), iconButton("trash", t("deleteOf", { name: r.name }), async () => {
          const { rev } = ctx.data();
          if (await confirm(root, t, { title: t("deleteTitle"), text: t("deleteText", { name: r.name }), ok: t("delete") })) await ctx.busy(null, () => ctx.call("delete_routine", { routine_id: r.id, rev }));
        }, { danger: true })));
    }) : [h("div", { class: "vz-empty" }, h("h2", {}, t("noRoutinesTitle")), h("p", {}, t("noRoutinesText")))]));
  };
  draw();
  return { el: list, add: () => edit(), stop: ctx.onData(draw) };
}

export function openRoutines(ctx) {
  const { t, root } = ctx;
  const list = routineList(ctx);
  return openDialog(root, t, { title: t("routines"), body: list.el, onClose: list.stop, footer: [button(t("newRoutine"), { iconName: "plus", primary: true, onclick: list.add })] });
}

// Aus den Einstellungen eines Geräts geöffnet, steht es fest und wird nicht zur Wahl gestellt
async function openEditor(ctx, routine, deviceId) {
  const { t, root } = ctx;
  let choices;
  try {
    choices = await ctx.call("choices");
  } catch (err) {
    return toast(root, ctx.errorText(err), true);
  }
  const { devices } = ctx.data();
  const draft = routine ? structuredClone(routine) : { name: "", enabled: true, device_id: deviceId || (devices.length === 1 ? devices[0].id : ""), event: "done", minutes: 10, conditions: [], steps: [] };
  const original = JSON.stringify(draft);
  const look = () => {
    const device = ctx.data().devices.find((d) => d.id === draft.device_id);
    return device && { ...lookOf(device), where: `${t("routine")} · ${device.name}` };
  };
  let { rev } = ctx.data();
  // Ein Schritt heisst nach seiner Stelle: "2" ist der dritte, "2.0" der erste in der Gruppe an dieser Stelle. "" ist der Ablauf selbst.
  const stepsOf = (list) => (list ? draft.steps[Number(list)].steps : draft.steps);
  const pathOf = (list, index) => (list ? `${list}.${index}` : `${index}`);
  const split = (path) => { const at = path.lastIndexOf("."); return [at < 0 ? "" : path.slice(0, at), Number(path.slice(at + 1))]; };
  const stepAt = (path) => { const [list, index] = split(path); return stepsOf(list)[index]; };
  // Bedingungen: "" sind jene der Routine, sonst die der Gruppe an dieser Stelle; eine einzelne heisst "0" oder "2:0"
  const conditionsOf = (scope) => (scope ? draft.steps[Number(scope)].conditions : draft.conditions);
  const conditionKey = (scope, index) => (scope ? `${scope}:${index}` : `${index}`);
  // Was gerade offen ist: ein Schritt, eine Bedingung oder eine Auswahl hinter einem Plus
  let open = null;
  const isOpen = (kind, index) => open?.kind === kind && open.index === index;

  const states = () => ctx.hass().states;
  const nameOf = (id) => states()[id]?.attributes.friendly_name || id;
  const phones = phoneItems(choices.notify);
  const phoneNames = (ids) => ids.map((id) => phones.find((p) => p.id === id)?.name || id).join(", ");
  const flow = h("div", { class: "vz-flow" });
  const go = (next, focus) => { open = next; draw(focus); };

  // Vor dem Ende gibt es noch kein Programmende: dann zählt der Start
  const sinceWhat = () => (["done", "crease"].includes(draft.event) ? "end" : "start");
  const describe = {
    push: (s) => s.targets.length && `${phoneNames(s.targets)}${s.content.length ? `: ${contentText(t, s.content, draft.event)}` : ""}`,
    sound: (s) => s.players.length && `${s.players.map(nameOf).join(", ")} · ${t(`sound_${s.sound}`)} · ${s.volume} %${s.repeat > 1 ? ` · ${s.repeat}×` : ""}`,
    action: (s) => s.entity_id && s.service && `${nameOf(s.entity_id)}: ${t(`service_${s.service}`)}`,
    wait: (s) => t("inMinutes", { count: s.minutes }),
    remind: (s) => s.targets.length && t(s.unless.length ? "remindSummaryUnless" : "remindSummary", { names: phoneNames(s.targets), count: s.minutes, times: s.times, visits: s.unless.map(nameOf).join(", ") }),
    time: (c) => t("fromTo", { from: c.from, to: c.to }),
    home: () => t("cond_home"),
    after: (c) => t(`afterSummary_${sinceWhat()}`, { count: c.minutes }),
    quiet: (c) => c.entities.length && t(`quietSummary_${c.minutes ? "for" : sinceWhat()}`, { names: c.entities.map((id) => choices.visits.find((v) => v.id === id)?.name || nameOf(id)).join(", "), count: c.minutes }),
    state: (c) => { const text = c.entity_id && c.state && `${nameOf(c.entity_id)} = ${c.state}`; return text && (c.minutes || c.since) ? t(`stateSummary_${c.since ? sinceWhat() : "for"}`, { text, count: c.minutes }) : text; },
    group: (s) => s.steps.length && [t("groupSummary", { count: s.minutes, times: s.times }), s.conditions.length && t("groupWhile", { list: s.conditions.map((c) => describe[c.type](c) || t("incomplete")).join(", ") })].filter(Boolean).join(" · "),
  };
  // Nur die Zusammenfassung nachführen: ein Neuzeichnen nähme dem Eingabefeld den Fokus
  const summary = (item) => { const text = describe[item.type](item); return text && item.hours ? `${text} · ${describe.time(item.hours)}` : text; };
  const summarise = (item, node) => { node.textContent = summary(item) || t("incomplete"); node.classList.toggle("vz-todo", !describe[item.type](item)); };

  // Vorschau im offenen Schritt; folgt dem Ereignis und dem Gerät
  let paintSaid = () => {};
  const said = (s, changed) => {
    const part = contentPart(ctx, s, () => ({ type: s.type, event: draft.event, minutes: draft.minutes, device: devices.find((d) => d.id === draft.device_id) }), changed);
    paintSaid = part.paint;
    return part.el;
  };
  const targets = (s, changed) => section(t("recipients"), picker(t, { label: t("recipients"), multi: true, items: phones, value: s.targets, onChange: (v) => { s.targets = v; changed(); } }));
  const sensors = (label, value, onChange) => sensorField(ctx, { label: t(label), items: choices.visits, value, own: () => devices.find((d) => d.id === draft.device_id)?.area, onChange });
  const lasting = (s, label, changed) => section(t(label), minuteStepper(t, { label: t(label), value: s.minutes, onChange: (v) => { s.minutes = v; changed(); } }));
  const count = (s, key, label, min, max, step, unit, changed) => section(t(label), stepper(t, { label: t(label), value: s[key], min, max, step, unit, onChange: (v) => { s[key] = v; changed(); } }));
  const times = (c, changed) => h("div", { class: "vz-times" }, ["from", "to"].map((key, i) => [i ? h("span", {}, "–") : null, h("input", {
    type: "time", class: "vz-input", value: c[key], "aria-label": t(key), onchange: (e) => { if (e.target.value) c[key] = e.target.value.slice(0, 5); else e.target.value = c[key]; changed(); },
  })]));
  // Zeit nur für diesen Schritt; beim Ausschalten merkt sich das Formular die Zeiten
  const hoursPart = (s, changed) => {
    const hours = s.hours || { from: "07:00", to: "21:00" };
    return toggleRow({ iconName: "clock", color: "#6366f1", title: t("hoursTitle"), text: t(s.type === "remind" ? "hoursRemind" : "hoursText"), value: !!s.hours, key: "hours", extra: times(hours, changed), onChange: (on) => { s.hours = on ? hours : null; changed(); } });
  };
  const tone = tonePlayer(ctx);
  const volume = (s, changed) => {
    const set = (value, from) => {
      s.volume = Math.min(100, Math.max(1, Math.round(Number(value)) || 1));
      for (const input of [slider, number]) if (input !== from) input.value = s.volume;
      changed();
    };
    const slider = h("input", { type: "range", min: 1, max: 100, value: s.volume, "aria-label": t("volume"), oninput: () => set(slider.value, slider) });
    const number = h("input", { type: "number", inputmode: "numeric", min: 1, max: 100, value: s.volume, "aria-label": t("volumePercent"), oninput: () => { if (number.value) set(number.value, number); }, onchange: () => set(number.value || s.volume) });
    return section(t("volume"), h("div", { class: "vz-volume" }, slider, number, h("span", { class: "vz-sub" }, "%")));
  };
  const forms = {
    push: (s, changed) => [targets(s, changed), said(s, changed)],
    sound: (s, changed) => (tone.prepare(s.sound), [
      section(t("players"), picker(t, { label: t("players"), multi: true, items: choices.players.map((p) => ({ ...p, iconName: "speaker" })), value: s.players, onChange: (v) => { s.players = v; changed(); } })),
      section(t("sound"), h("div", { class: "vz-tone" }, chips({ label: t("sound"), value: s.sound, items: choices.sounds.map((id) => ({ id, label: t(`sound_${id}`) })), onChange: (v) => { s.sound = v; tone.prepare(v); changed(); } }), tone.button(() => s.sound))),
      volume(s, changed),
      count(s, "repeat", "repeat", 1, 5, 1, "×", changed),
    ]),
    action: (s, changed) => {
      const items = Object.entries(choices.actions).flatMap(([domain, group]) => group.entities.map((e) => ({ ...e, group: t(`domain_${domain}`), name: `${e.name} · ${t(`domain_${domain}`)}` })));
      // Nach Beschriftung: zwei Bereiche von Home Assistant heissen beide "Taste"
      const groups = [...new Set(items.map((i) => i.group))].map((id) => ({ id, label: id }));
      const services = h("div");
      const drawServices = () => {
        const allowed = choices.actions[s.entity_id.split(".")[0]]?.services || [];
        if (!allowed.includes(s.service)) s.service = allowed[0] || "";
        services.replaceChildren(...(allowed.length ? [section(t("whatToDo"), chips({ label: t("whatToDo"), value: s.service, items: allowed.map((id) => ({ id, label: t(`service_${id}`) })), onChange: (v) => { s.service = v; changed(); } }))] : []));
      };
      drawServices();
      return [section(t("target"), picker(t, { label: t("target"), items, groups, value: s.entity_id, onChange: (v) => { s.entity_id = v; drawServices(); changed(); } })), services];
    },
    wait: (s, changed) => [lasting(s, "duration", changed)],
    remind: (s, changed) => [targets(s, changed), said(s, changed), lasting(s, "every", changed), count(s, "times", "atMost", 1, 100, 1, "×", changed), section(t("unless"), h("p", { class: "vz-sub vz-why" }, t("unlessText")), sensors("unless", s.unless, (v) => { s.unless = v; changed(); }))],
    time: (c, changed) => [times(c, changed)],
    home: () => [h("p", { class: "vz-sub" }, t("homeText"))],
    after: (c, changed) => [lasting(c, `after_${sinceWhat()}`, changed), h("p", { class: "vz-sub" }, t("afterText"))],
    quiet: (c, changed) => {
      const length = minuteStepper(t, { label: t("quiet_for"), value: c.minutes || 30, onChange: (v) => { c.minutes = v; changed(); } });
      length.hidden = !c.minutes;
      return [
        sensors("cond_quiet", c.entities, (v) => { c.entities = v; changed(); }),
        section(t("quietSince"), chips({ label: t("quietSince"), value: c.minutes ? "for" : "since", items: [{ id: "since", label: t(`quiet_${sinceWhat()}`) }, { id: "for", label: t("quiet_for") }],
          onChange: (v) => { length.hidden = v !== "for"; c.minutes = v === "for" ? Number(length.querySelector("input").value) : 0; changed(); } })), length,
      ];
    },
    state: (c, changed) => {
      const length = minuteStepper(t, { label: t("quiet_for"), value: c.minutes || 30, onChange: (v) => { c.minutes = v; changed(); } });
      const how = c.since ? "since" : c.minutes ? "for" : "now";
      const note = h("p", { class: "vz-sub" }, t("stateSinceText"));
      const show = (id) => { length.hidden = id !== "for"; note.hidden = id === "now"; };
      show(how);
      const value = h("input", { class: "vz-input", maxlength: 100, value: c.state, oninput: (e) => { c.state = e.target.value.trim(); changed(); } });
      return [section(t("entity"), picker(t, { label: t("entity"), groups: Object.entries(FILTERS).map(([id, iconName]) => ({ id, iconName, label: t(`filter_${id}`) })), items: Object.entries(states()).map(([id, { attributes }]) => { const group = filterOf(id, attributes); return { id, name: nameOf(id), group, iconName: FILTERS[group] }; }).sort((a, b) => a.name.localeCompare(b.name)), value: c.entity_id, onChange: (id) => {
        c.entity_id = id;
        c.state = value.value = states()[id]?.state ?? "";
        changed();
      } })), field(t("mustBe"), value), section(t("quietSince"), chips({
        label: t("quietSince"), value: how, items: ["now", "since", "for"].map((id) => ({ id, label: t(id === "since" ? `quiet_${sinceWhat()}` : id === "now" ? "stateNow" : "quiet_for") })),
        onChange: (v) => { show(v); c.since = v === "since"; c.minutes = v === "for" ? Number(length.querySelector("input").value) : 0; changed(); },
      })), length, note];
    },
  };
  const form = (item, changed, key, after = null) => h("div", { class: "vz-form" }, forms[item.type](item, changed), item.type in STEPS && item.type !== "wait" && hoursPart(item, changed), h("div", { class: "vz-actions vz-atend" }, button(t("ready"), { iconName: "check", onclick: () => go(after, key) })));

  const pick = (types, label, add, cancelKey, after = null) => h("div", { class: "vz-pick" }, types.map(([type, iconName, color]) => h("button", { type: "button", "data-type": type, onclick: () => add(type) }, badge(iconName, color),
    h("span", {}, h("b", {}, t(`${label}_${type}`)), h("span", { class: "vz-sub" }, t(type === "after" ? `after_${sinceWhat()}` : `${label}_${type}_text`))))), button(t("cancel"), { onclick: () => go(after, cancelKey) }));

  // Jedes Plus ist auch eine Stelle, an die sich ein Schritt ziehen lässt
  const plus = (list, index) => {
    const path = pathOf(list, index);
    const slot = { "data-slot": list, "data-at": index };
    const types = Object.entries(STEPS).filter(([type]) => !list || !NOT_IN_GROUP.includes(type));
    return isOpen("add", path)
      ? h("div", { class: "vz-gap", ...slot }, pick(types.map(([type, look]) => [type, ...look]), "step", (type) => { stepsOf(list).splice(index, 0, newStep(type, choices)); go({ kind: "step", index: path }, `step${path}`); }, `plus${path}`))
      : h("div", { class: "vz-plus", ...slot }, h("button", { type: "button", "aria-label": t("addStep"), "data-key": `plus${path}`, onclick: () => go({ kind: "add", index: path }) }, h("span", {}, icon("plus", 18))));
  };

  const place = (slot) => [slot.dataset.slot, Number(slot.dataset.at)];
  const slotsFor = (path) => [...flow.querySelectorAll("[data-slot]")].filter((el) => !el.dataset.slot || !NOT_IN_GROUP.includes(stepAt(path).type));
  // Die Stellen direkt über und unter dem Schritt ändern nichts
  const stays = (path, slot) => { const [[from, index], [list, at]] = [split(path), place(slot)]; return from === list && (at === index || at === index + 1); };
  const move = (path, slot) => {
    if (!slot || stays(path, slot)) return draw(`grip${path}`);
    const [[from, index], [list, at]] = [split(path), place(slot)];
    // Zuerst beide Listen holen: entfernt man vor einer Gruppe etwas, rückt diese nach oben
    const [source, target, group] = [stepsOf(from), stepsOf(list), list ? draft.steps[Number(list)] : null];
    target.splice(source === target && at > index ? at - 1 : at, 0, ...source.splice(index, 1));
    go(null, `grip${pathOf(group ? draft.steps.indexOf(group) : "", source === target && at > index ? at - 1 : at)}`);
  };
  const moveByKey = (path, down) => {
    const slots = slotsFor(path);
    const own = slots.map((slot, i) => (stays(path, slot) ? i : -1)).filter((i) => i >= 0);
    move(path, slots[down ? own.at(-1) + 1 : own[0] - 1]);
  };
  // Ziehen am Griff: der Schritt folgt dem Finger, die nächste Stelle leuchtet; erst beim Loslassen wird umsortiert. Mit der Tastatur: Pfeiltasten.
  const drag = (event, path) => {
    if (event.button) return;
    const scroller = dialog.content;
    const [grip, card, startY, startScroll] = [event.currentTarget, event.currentTarget.closest("[data-step]"), event.clientY, scroller.scrollTop];
    const slots = slotsFor(path);
    let target = null;
    let y = startY;
    grip.setPointerCapture(event.pointerId);
    card.classList.add("vz-drag");
    const follow = () => {
      card.style.transform = `translateY(${y - startY + scroller.scrollTop - startScroll}px) scale(.82)`;
      const away = (slot) => { const box = slot.getBoundingClientRect(); return Math.abs(box.top + box.height / 2 - y); };
      const nearest = slots.reduce((best, slot) => (away(slot) < away(best) ? slot : best));
      target = y === startY || stays(path, nearest) ? null : nearest;
      slots.forEach((slot) => slot.classList.toggle("vz-drop", slot === target));
    };
    // Nahe am Rand rollt der Dialog mit, je näher, desto schneller
    const roll = setInterval(() => {
      if (!card.isConnected) return stop(); // Fenster beim Ziehen geschlossen: dann kommt kein pointerup mehr
      const area = scroller.getBoundingClientRect();
      const by = Math.round(Math.min(10, Math.max(-10, Math.min(0, (y - area.top - 50) / 5) + Math.max(0, (y - area.bottom + 50) / 5))));
      if (by) { scroller.scrollTop += by; follow(); }
    }, 16);
    const onMove = (e) => { y = e.clientY; follow(); };
    const stop = () => {
      clearInterval(roll);
      grip.removeEventListener("pointermove", onMove);
      grip.removeEventListener("pointerup", end);
      grip.removeEventListener("pointercancel", end);
    };
    const end = (e) => {
      stop();
      if (e.type === "pointerup") move(path, target);
      else draw();
    };
    grip.addEventListener("pointermove", onMove);
    grip.addEventListener("pointerup", end);
    grip.addEventListener("pointercancel", end);
  };

  const gripOf = (path, title) => h("button", { type: "button", class: "vz-grip", "aria-label": t("moveOf", { name: title }), "data-key": `grip${path}`, onpointerdown: (e) => drag(e, path), onkeydown: (e) => {
    if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); moveByKey(path, e.key === "ArrowDown"); }
  } }, icon("drag", 22));
  const stepCard = (s, path) => {
    if (s.type === "group") return groupCard(s, path);
    const [iconName, color] = STEPS[s.type];
    const title = t(`step_${s.type}`);
    const [list, index] = split(path);
    const sub = h("span", { class: "vz-sub" });
    const changed = () => summarise(s, sub);
    changed();
    const test = iconButton("play", t("testOf", { name: title }), () => {
      if (!describe[s.type](s)) return toast(root, t("incomplete"), true);
      if (!draft.device_id) return toast(root, t("needDevice"), true);
      return ctx.busy(test, async () => { await ctx.call("test_step", { device_id: draft.device_id, step: s, event: draft.event }); toast(root, t("testDone")); });
    });
    return h("div", { class: `vz-step${isOpen("step", path) ? " vz-openstep" : ""}`, "data-step": path, style: `--z:${color}` },
      gripOf(path, title), badge(iconName, color), h("div", { class: "vz-tx" }, h("b", {}, title), sub),
      h("div", { class: "vz-acts" }, s.type === "wait" ? null : test,
        iconButton("pen", t("editOf", { name: title }), () => go(isOpen("step", path) ? null : { kind: "step", index: path }, `step${path}`), { "data-key": `step${path}`, "aria-expanded": String(isOpen("step", path)) }),
        iconButton("trash", t("deleteOf", { name: title }), () => { stepsOf(list).splice(index, 1); go(null, `plus${path}`); }, { danger: true })),
      isOpen("step", path) && form(s, changed, `step${path}`));
  };

  // Gruppe: oben Abstand, Anzahl und Bedingungen, darin ihre Schritte
  const groupCard = (s, path) => {
    const [iconName, color] = STEPS.group;
    const title = t("step_group");
    const sub = h("span", { class: "vz-sub" });
    const back = h("span");
    const changed = () => { summarise(s, sub); back.textContent = t("groupBack", { count: s.minutes }); };
    changed();
    // Offen bleibt sie auch, während eine ihrer Bedingungen bearbeitet wird
    const opened = isOpen("step", path) || isOpen("addCond", path) || (open?.kind === "cond" && open.index.startsWith(`${path}:`));
    const remove = async () => {
      if (s.steps.length && !(await confirm(root, t, { title: t("groupDeleteTitle"), text: t("groupDeleteText"), ok: t("delete") }))) return;
      draft.steps.splice(draft.steps.indexOf(s), 1);
      go(null, `plus${path}`);
    };
    return h("div", { class: "vz-group", "data-step": path, style: `--z:${color}` },
      h("div", { class: "vz-step" }, gripOf(path, title), badge(iconName, color), h("div", { class: "vz-tx" }, h("b", {}, title), sub),
        h("div", { class: "vz-acts" }, iconButton("pen", t("editOf", { name: title }), () => go(opened ? null : { kind: "step", index: path }, `step${path}`), { "data-key": `step${path}`, "aria-expanded": String(opened) }),
          iconButton("trash", t("deleteOf", { name: title }), remove, { danger: true })),
        opened && h("div", { class: "vz-form" }, h("div", { class: "vz-pair" }, lasting(s, "every", changed), count(s, "times", "atMost", 1, 100, 1, "×", changed)),
          section(t("onlyWhile"), h("p", { class: "vz-sub vz-why" }, t("onlyWhileText")), ...conditionPart(path, changed)),
          h("div", { class: "vz-actions vz-atend" }, button(t("ready"), { iconName: "check", onclick: () => go(null, `step${path}`) })))),
      h("div", { class: "vz-in" }, plus(path, 0), s.steps.flatMap((inner, i) => [stepCard(inner, pathOf(path, i)), plus(path, i + 1)])),
      h("div", { class: "vz-again" }, icon("repeat", 18), back));
  };

  // Bedingungen der Routine oder, mit scope, einer Gruppe
  const conditionPart = (scope, onChange = () => {}) => {
    const items = conditionsOf(scope);
    const adder = `addCond${scope}`;
    const label = (c) => { const el = h("span"); summarise(c, el); return el; };
    const labels = items.map(label);
    const box = h("div", { class: "vz-chips" }, items.map((c, index) => {
      const key = conditionKey(scope, index);
      return h("span", { class: "vz-chip vz-cond" }, h("button", { type: "button", "data-key": `cond${key}`, onclick: () => go(isOpen("cond", key) ? back() : { kind: "cond", index: key }, `cond${key}`) }, icon(CONDITIONS[c.type], 18), labels[index]),
        h("button", { type: "button", "aria-label": t("deleteOf", { name: t(`cond_${c.type}`) }), onclick: () => { items.splice(index, 1); go(back(), adder); } }, icon("close", 18)));
    }), h("button", { type: "button", class: "vz-chip", "data-key": adder, onclick: () => go({ kind: "addCond", index: scope }, adder) }, icon("plus", 18), h("span", {}, t("addCondition"))));
    // Gleich beim Ende ist "seit dem Programmende" fast immer erfüllt: ohne "Nach X Minuten" bringt es nichts
    const hint = h("p", { class: "vz-notice vz-hint" }, icon("alert", 18), h("span", {}, t("sinceHint")));
    const paintHint = () => { hint.hidden = !!scope || draft.event !== "done" || items.some((c) => c.type === "after") || !items.some((c) => (c.type === "quiet" && !c.minutes) || (c.type === "state" && c.since)); };
    paintHint();
    // Danach bleibt die Gruppe offen
    const back = () => (scope ? { kind: "step", index: scope } : null);
    if (isOpen("addCond", scope)) return [box, hint, h("div", { class: "vz-gap" }, pick(Object.entries(CONDITIONS).filter(([type]) => type !== "after" || (!scope && !items.some((c) => c.type === type))), "cond", (type) => { items.push(newCondition(type)); const key = conditionKey(scope, items.length - 1); go(type === "home" ? back() : { kind: "cond", index: key }, `cond${key}`); }, adder, back()))];
    const index = items.findIndex((_, i) => isOpen("cond", conditionKey(scope, i)));
    if (index < 0) return [box, hint];
    return [box, hint, h("div", { class: "vz-step vz-openstep" }, form(items[index], () => { summarise(items[index], labels[index]); paintHint(); onChange(); }, `cond${conditionKey(scope, index)}`, back()))];
  };

  const minutes = section(t("howLongBefore"), minuteStepper(t, { label: t("howLongBefore"), value: draft.minutes, onChange: (v) => { draft.minutes = v; } }));
  const head = h("div", {}, field(t("name"), h("input", { class: "vz-input", maxlength: 60, value: draft.name, placeholder: t("namePlaceholder"), oninput: (e) => { draft.name = e.target.value; } })),
    h("div", { class: "vz-lab" }, t("when")),
    h("div", { class: "vz-step vz-openstep" }, h("div", { class: "vz-form" },
      !deviceId && picker(t, { label: t("machine"), items: devices.map((d) => ({ id: d.id, name: d.name, iconName: d.kind })), value: draft.device_id, onChange: (v) => { draft.device_id = v; dialog.paintLook(look()); paintSaid(); } }),
      chips({ label: t("when"), value: draft.event, items: Object.entries(EVENTS).map(([id, iconName]) => ({ id, iconName, label: t(`event_${id}`) })), onChange: (v) => {
        const before = sinceWhat();
        draft.event = v;
        minutes.hidden = v !== "soon";
        if (sinceWhat() !== before || draft.conditions.length) draw();
        else paintSaid();
      } }), minutes)));
  minutes.hidden = draft.event !== "soon";

  function draw(focus) {
    tone.stop();
    paintSaid = () => {};
    flow.replaceChildren(head, h("div", { class: "vz-lab" }, t(draft.conditions.length > 1 ? "onlyIfAll" : "onlyIf")), ...conditionPart(""), h("div", { class: "vz-lab" }, t("then")), plus("", 0), ...draft.steps.flatMap((s, i) => [stepCard(s, `${i}`), plus("", i + 1)]), h("p", { class: "vz-sub vz-end" }, t("end")));
    if (focus) flow.querySelector(`[data-key="${focus}"]`)?.focus({ preventScroll: true });
    flow.querySelector(".vz-pick, [data-step] .vz-step .vz-form, [data-step] .vz-form")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  // Was noch fehlt, als Schlüssel; öffnet die unfertige Stelle
  const problem = () => {
    if (!draft.name.trim()) return "needName";
    if (!draft.device_id) return "needDevice";
    if (!draft.steps.length) return "needStep";
    // Bedingungen und Schritte der Routine, dann je Gruppe dasselbe
    const parts = [["cond", "", draft.conditions], ["step", "", draft.steps], ...draft.steps.flatMap((s, i) => (s.type === "group" ? [["cond", `${i}`, s.conditions], ["step", `${i}`, s.steps]] : []))];
    for (const [kind, where, items] of parts) {
      const index = items.findIndex((item) => !describe[item.type](item));
      if (index < 0) continue;
      const key = kind === "cond" ? conditionKey(where, index) : pathOf(where, index);
      // Eine leere Gruppe zeigt gleich die Auswahl für ihren ersten Schritt
      go(items[index].type === "group" ? { kind: "add", index: pathOf(key, 0) } : { kind, index: key }, items[index].type === "group" ? undefined : `${kind}${key}`);
      return "incomplete";
    }
    return null;
  };
  const run = (el, action) => {
    const missing = problem();
    if (missing) return toast(root, t(missing), true);
    return ctx.busy(el, action);
  };
  const test = button(t("testFlow"), { iconName: "play", extra: "vz-left", title: t("testFlowText"), onclick: () => run(test, async () => { await ctx.call("test_routine", { routine: draft }); toast(root, t("testRunning")); }) });
  const save = button(t("save"), { iconName: "check", primary: true, onclick: () => run(save, async () => {
    try {
      await ctx.call("save_routine", { routine: draft, rev });
    } catch (err) {
      if (err?.code !== "conflict") throw err;
      // Der Entwurf bleibt offen; nochmals Speichern überschreibt dann bewusst
      rev = ctx.data().rev;
      return toast(root, t("err_conflict"), true);
    }
    dialog.close();
    toast(root, t("saved"));
  }) });
  draw();
  const dialog = openDialog(root, t, {
    title: routine ? routine.name : t("newRoutine"), look: look(), body: flow, onClose: tone.close,
    footer: [test, button(t("cancel"), { iconName: "close", onclick: () => dialog.ask() }), save],
    canClose: async () => JSON.stringify(draft) === original || confirm(root, t, { title: t("discardTitle"), text: t("discardText"), ok: t("discard") }),
  });
}
