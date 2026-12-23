// Routinen: Liste und Editor als Ablauf von oben nach unten (Entscheid "Routinen A").
const V = new URL(import.meta.url).search;
const { h, icon, button, iconButton, badge, toggle, chips, picker, stepper, field, section, toggleRow, openDialog, confirm, toast, phoneItems, visitPicker } = await import(`./ui.js${V}`);

const EVENTS = { done: "check", soon: "timer", crease: "hanger", start: "play" };
const STEPS = { push: ["bell", "#2563eb"], sound: ["speaker", "#9333ea"], action: ["bulb", "#0d9488"], wait: ["timer", "#64748b"], remind: ["repeat", "#d97706"] };
const CONDITIONS = { time: "clock", home: "home", state: "state" };

const newStep = (type, choices) => ({
  push: { type, targets: [], message: "" },
  sound: { type, players: [], sound: choices.sounds[0], volume: 35, repeat: 1 },
  action: { type, entity_id: "", service: "" },
  wait: { type, minutes: 30 },
  remind: { type, targets: [], message: "", minutes: 30, times: 3, unless: [] },
})[type];
const newCondition = (type) => ({ time: { type, from: "07:00", to: "22:00" }, home: { type }, state: { type, entity_id: "", state: "" } })[type];

// Einen Ton auf diesem Gerät anhören, nicht auf dem Medienplayer. Er kommt mit der Anmeldung von Home Assistant und wird vorausgeladen: das iPhone
// spielt nur, was direkt beim Tippen startet.
function tonePlayer({ t, root, hass }) {
  const loaded = new Map();
  let playing = null;
  let closed = false;
  let el = null;
  const load = async (id) => {
    const answer = await hass().fetchWithAuth(`/api/vzug_panel/sound/1/${id}.wav`);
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

// Liste der Routinen, mit deviceId nur die eines Geräts. Führt sich selbst nach, bis stop aufgerufen wird.
export function routineList(ctx, deviceId) {
  const { t, root } = ctx;
  const list = h("div", { class: "vz-flow" });
  const save = (el, routine, rev) => ctx.busy(el, () => ctx.call("save_routine", { routine, rev }));
  const edit = (routine) => openEditor(ctx, routine, deviceId);
  const draw = () => {
    const { devices } = ctx.data();
    const routines = ctx.data().routines.filter((r) => !deviceId || r.device_id === deviceId);
    list.replaceChildren(...(routines.length ? routines.map((r) => {
      const device = devices.find((d) => d.id === r.device_id);
      const what = !device ? t("deviceGone") : deviceId ? `${t("when")} ${t(`event_${r.event}`)}` : `${device.name} ${t(`event_${r.event}`)}`;
      return h("div", { class: "vz-step", "data-id": r.id }, badge(deviceId ? EVENTS[r.event] : device?.kind || "alert"),
        toggle(t("enabledOf", { name: r.name }), r.enabled, (enabled) => save(null, { ...r, enabled }, ctx.data().rev).then((ok) => ok || draw())),
        h("div", { class: "vz-tx" }, h("b", {}, r.name), h("span", { class: "vz-sub" }, `${what}${device?.options.paused ? ` · ${t("paused")}` : ""}`)),
        h("div", { class: "vz-acts" }, iconButton("pen", t("editOf", { name: r.name }), () => edit(r)), iconButton("trash", t("deleteOf", { name: r.name }), async () => {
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
  let { rev } = ctx.data();
  // Was gerade offen ist: ein Schritt, eine Bedingung oder eine Auswahl hinter einem Plus
  let open = null;
  const isOpen = (kind, index) => open?.kind === kind && open.index === index;

  const states = () => ctx.hass().states;
  const nameOf = (id) => states()[id]?.attributes.friendly_name || id;
  const phones = phoneItems(choices.notify);
  const phoneNames = (ids) => ids.map((id) => phones.find((p) => p.id === id)?.name || id).join(", ");
  const flow = h("div", { class: "vz-flow" });
  const go = (next, focus) => { open = next; draw(focus); };

  const describe = {
    push: (s) => s.targets.length && `${phoneNames(s.targets)}${s.message ? `: "${s.message}"` : ""}`,
    sound: (s) => s.players.length && `${s.players.map(nameOf).join(", ")} · ${t(`sound_${s.sound}`)} · ${s.volume} %${s.repeat > 1 ? ` · ${s.repeat}×` : ""}`,
    action: (s) => s.entity_id && s.service && `${nameOf(s.entity_id)}: ${t(`service_${s.service}`)}`,
    wait: (s) => t("inMinutes", { count: s.minutes }),
    remind: (s) => s.targets.length && t(s.unless.length ? "remindSummaryUnless" : "remindSummary", { names: phoneNames(s.targets), count: s.minutes, times: s.times, visits: s.unless.map(nameOf).join(", ") }),
    time: (c) => t("fromTo", { from: c.from, to: c.to }),
    home: () => t("cond_home"),
    state: (c) => c.entity_id && c.state && `${nameOf(c.entity_id)} = ${c.state}`,
  };
  // Nur die Zusammenfassung nachführen: ein Neuzeichnen nähme dem Eingabefeld den Fokus
  const summary = (item) => { const text = describe[item.type](item); return text && item.hours ? `${text} · ${describe.time(item.hours)}` : text; };
  const summarise = (item, node) => { node.textContent = summary(item) || t("incomplete"); node.classList.toggle("vz-todo", !describe[item.type](item)); };

  const message = (s, changed) => field(t("message"), h("input", { class: "vz-input", maxlength: 300, value: s.message, placeholder: t(s.type === "remind" ? "messageRemind" : "messageAuto"), oninput: (e) => { s.message = e.target.value; changed(); } }));
  const targets = (s, changed) => section(t("recipients"), picker(t, { label: t("recipients"), multi: true, items: phones, value: s.targets, onChange: (v) => { s.targets = v; changed(); } }));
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
    push: (s, changed) => [targets(s, changed), message(s, changed)],
    sound: (s, changed) => (tone.prepare(s.sound), [
      section(t("players"), picker(t, { label: t("players"), multi: true, items: choices.players.map((p) => ({ ...p, iconName: "speaker" })), value: s.players, onChange: (v) => { s.players = v; changed(); } })),
      section(t("sound"), h("div", { class: "vz-tone" }, chips({ label: t("sound"), value: s.sound, items: choices.sounds.map((id) => ({ id, label: t(`sound_${id}`) })), onChange: (v) => { s.sound = v; tone.prepare(v); changed(); } }), tone.button(() => s.sound))),
      volume(s, changed),
      count(s, "repeat", "repeat", 1, 5, 1, "×", changed),
    ]),
    action: (s, changed) => {
      const items = Object.entries(choices.actions).flatMap(([domain, group]) => group.entities.map((e) => ({ ...e, name: `${e.name} · ${t(`domain_${domain}`)}` })));
      const services = h("div");
      const drawServices = () => {
        const allowed = choices.actions[s.entity_id.split(".")[0]]?.services || [];
        if (!allowed.includes(s.service)) s.service = allowed[0] || "";
        services.replaceChildren(...(allowed.length ? [section(t("whatToDo"), chips({ label: t("whatToDo"), value: s.service, items: allowed.map((id) => ({ id, label: t(`service_${id}`) })), onChange: (v) => { s.service = v; changed(); } }))] : []));
      };
      drawServices();
      return [section(t("target"), picker(t, { label: t("target"), items, value: s.entity_id, onChange: (v) => { s.entity_id = v; drawServices(); changed(); } })), services];
    },
    wait: (s, changed) => [count(s, "minutes", "duration", 1, 240, 5, t("minutes"), changed)],
    remind: (s, changed) => [targets(s, changed), message(s, changed), count(s, "minutes", "every", 5, 240, 5, t("minutes"), changed), count(s, "times", "atMost", 1, 10, 1, "×", changed), visitPicker(t, choices.visits, s.unless, (v) => { s.unless = v; changed(); })],
    time: (c, changed) => [times(c, changed)],
    home: () => [h("p", { class: "vz-sub" }, t("homeText"))],
    state: (c, changed) => {
      const value = h("input", { class: "vz-input", maxlength: 100, value: c.state, oninput: (e) => { c.state = e.target.value.trim(); changed(); } });
      return [section(t("entity"), picker(t, { label: t("entity"), items: Object.keys(states()).map((id) => ({ id, name: nameOf(id) })).sort((a, b) => a.name.localeCompare(b.name)), value: c.entity_id, onChange: (id) => {
        c.entity_id = id;
        c.state = value.value = states()[id]?.state ?? "";
        changed();
      } })), field(t("mustBe"), value)];
    },
  };
  const form = (item, changed, key) => h("div", { class: "vz-form" }, forms[item.type](item, changed), item.type in STEPS && item.type !== "wait" && hoursPart(item, changed), h("div", { class: "vz-actions" }, button(t("ready"), { iconName: "check", onclick: () => go(null, key) })));

  const pick = (types, label, add, cancelKey) => h("div", { class: "vz-pick" }, types.map(([type, iconName, color]) => h("button", { type: "button", "data-type": type, onclick: () => add(type) }, badge(iconName, color),
    h("span", {}, h("b", {}, t(`${label}_${type}`)), h("span", { class: "vz-sub" }, t(`${label}_${type}_text`))))), button(t("cancel"), { onclick: () => go(null, cancelKey) }));

  const plus = (index) => (isOpen("add", index)
    ? h("div", { class: "vz-gap" }, pick(Object.entries(STEPS).map(([type, look]) => [type, ...look]), "step", (type) => { draft.steps.splice(index, 0, newStep(type, choices)); go({ kind: "step", index }, `step${index}`); }, `plus${index}`))
    : h("div", { class: "vz-plus" }, h("button", { type: "button", "aria-label": t("addStep"), "data-key": `plus${index}`, onclick: () => go({ kind: "add", index }) }, h("span", {}, icon("plus", 18)))));

  const move = (from, to) => {
    if (to < 0 || to >= draft.steps.length || to === from) return draw();
    draft.steps.splice(to, 0, ...draft.steps.splice(from, 1));
    go(null, `grip${to}`);
  };
  // Ziehen am Griff: der Schritt folgt dem Finger, die anderen weichen aus; erst beim Loslassen wird umsortiert. Mit der Tastatur: Pfeiltasten.
  const drag = (event, index) => {
    if (event.button) return;
    const cards = [...flow.querySelectorAll(".vz-step[data-step]")];
    const boxes = cards.map((el) => el.getBoundingClientRect());
    const scroller = dialog.content;
    const [grip, card, startY, startScroll] = [event.currentTarget, cards[index], event.clientY, scroller.scrollTop];
    let to = index;
    let y = startY;
    grip.setPointerCapture(event.pointerId);
    card.classList.add("vz-drag");
    const follow = () => {
      const dy = y - startY + scroller.scrollTop - startScroll;
      const middle = boxes[index].top + boxes[index].height / 2 + dy;
      card.style.transform = `translateY(${dy}px)`;
      to = boxes.filter((b, i) => i !== index && b.top + b.height / 2 < middle).length;
      const gap = boxes.length > 1 ? (index ? boxes[index].bottom - boxes[index - 1].bottom : boxes[1].top - boxes[0].top) : 0;
      cards.forEach((el, i) => { if (i !== index) el.style.transform = i > index && i <= to ? `translateY(${-gap}px)` : i < index && i >= to ? `translateY(${gap}px)` : ""; });
    };
    // Nahe am Rand rollt der Dialog mit
    const roll = setInterval(() => {
      const area = scroller.getBoundingClientRect();
      const by = y < area.top + 50 ? -10 : y > area.bottom - 50 ? 10 : 0;
      if (by) { scroller.scrollTop += by; follow(); }
    }, 16);
    const onMove = (e) => { y = e.clientY; follow(); };
    const end = (e) => {
      clearInterval(roll);
      grip.removeEventListener("pointermove", onMove);
      grip.removeEventListener("pointerup", end);
      grip.removeEventListener("pointercancel", end);
      if (e.type === "pointerup") move(index, to);
      else draw();
    };
    grip.addEventListener("pointermove", onMove);
    grip.addEventListener("pointerup", end);
    grip.addEventListener("pointercancel", end);
  };

  const stepCard = (s, index) => {
    const [iconName, color] = STEPS[s.type];
    const title = t(`step_${s.type}`);
    const sub = h("span", { class: "vz-sub" });
    const changed = () => summarise(s, sub);
    changed();
    const test = iconButton("play", t("testOf", { name: title }), () => {
      if (!describe[s.type](s)) return toast(root, t("incomplete"), true);
      if (!draft.device_id) return toast(root, t("needDevice"), true);
      return ctx.busy(test, async () => { await ctx.call("test_step", { device_id: draft.device_id, step: s }); toast(root, t("testDone")); });
    });
    return h("div", { class: `vz-step${isOpen("step", index) ? " vz-openstep" : ""}`, "data-step": index, style: `--z:${color}` },
      h("button", { type: "button", class: "vz-grip", "aria-label": t("moveOf", { name: title }), "data-key": `grip${index}`, onpointerdown: (e) => drag(e, index), onkeydown: (e) => {
        const by = { ArrowUp: -1, ArrowDown: 1 }[e.key];
        if (by) { e.preventDefault(); move(index, index + by); }
      } }, icon("drag", 22)),
      badge(iconName, color), h("div", { class: "vz-tx" }, h("b", {}, title), sub),
      h("div", { class: "vz-acts" }, s.type === "wait" ? null : test,
        iconButton("pen", t("editOf", { name: title }), () => go(isOpen("step", index) ? null : { kind: "step", index }, `step${index}`), { "data-key": `step${index}`, "aria-expanded": String(isOpen("step", index)) }),
        iconButton("trash", t("deleteOf", { name: title }), () => { draft.steps.splice(index, 1); go(null, `plus${index}`); }, { danger: true })),
      isOpen("step", index) && form(s, changed, `step${index}`));
  };

  const conditionPart = () => {
    const box = h("div", { class: "vz-chips" }, draft.conditions.map((c, index) => {
      const label = h("span");
      summarise(c, label);
      return h("span", { class: "vz-chip vz-cond" }, h("button", { type: "button", "data-key": `cond${index}`, onclick: () => go(isOpen("cond", index) ? null : { kind: "cond", index }, `cond${index}`) }, icon(CONDITIONS[c.type], 18), label),
        h("button", { type: "button", "aria-label": t("deleteOf", { name: t(`cond_${c.type}`) }), onclick: () => { draft.conditions.splice(index, 1); go(null, "addCond"); } }, icon("close", 18)));
    }), h("button", { type: "button", class: "vz-chip", "data-key": "addCond", onclick: () => go({ kind: "addCond" }) }, icon("plus", 18), h("span", {}, t("addCondition"))));
    if (open?.kind === "addCond") return [box, h("div", { class: "vz-gap" }, pick(Object.entries(CONDITIONS), "cond", (type) => { draft.conditions.push(newCondition(type)); const index = draft.conditions.length - 1; go(type === "home" ? null : { kind: "cond", index }, `cond${index}`); }, "addCond"))];
    if (open?.kind !== "cond") return [box];
    const c = draft.conditions[open.index];
    const label = box.children[open.index].querySelector("button > span:last-child");
    return [box, h("div", { class: "vz-step vz-openstep" }, form(c, () => summarise(c, label), `cond${open.index}`))];
  };

  const minutes = section(t("howLongBefore"), stepper(t, { label: t("howLongBefore"), value: draft.minutes, min: 1, max: 60, step: 5, unit: t("minutes"), onChange: (v) => { draft.minutes = v; } }));
  const head = h("div", {}, field(t("name"), h("input", { class: "vz-input", maxlength: 60, value: draft.name, placeholder: t("namePlaceholder"), oninput: (e) => { draft.name = e.target.value; } })),
    h("div", { class: "vz-lab" }, t("when")),
    h("div", { class: "vz-step vz-openstep" }, h("div", { class: "vz-form" },
      !deviceId && picker(t, { label: t("machine"), items: devices.map((d) => ({ id: d.id, name: d.name, iconName: d.kind })), value: draft.device_id, onChange: (v) => { draft.device_id = v; } }),
      chips({ label: t("when"), value: draft.event, items: Object.entries(EVENTS).map(([id, iconName]) => ({ id, iconName, label: t(`event_${id}`) })), onChange: (v) => { draft.event = v; minutes.hidden = v !== "soon"; } }), minutes)));
  minutes.hidden = draft.event !== "soon";

  function draw(focus) {
    tone.stop();
    flow.replaceChildren(head, h("div", { class: "vz-lab" }, t("onlyIf")), ...conditionPart(), h("div", { class: "vz-lab" }, t("then")), plus(0), ...draft.steps.flatMap((s, i) => [stepCard(s, i), plus(i + 1)]), h("p", { class: "vz-sub vz-end" }, t("end")));
    if (focus) flow.querySelector(`[data-key="${focus}"]`)?.focus({ preventScroll: true });
    flow.querySelector(".vz-pick, .vz-step[data-step] .vz-form")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  // Was noch fehlt, als Schlüssel; öffnet die unfertige Stelle
  const problem = () => {
    if (!draft.name.trim()) return "needName";
    if (!draft.device_id) return "needDevice";
    if (!draft.steps.length) return "needStep";
    for (const [kind, items] of [["cond", draft.conditions], ["step", draft.steps]]) {
      const index = items.findIndex((item) => !describe[item.type](item));
      if (index >= 0) { go({ kind, index }, `${kind}${index}`); return "incomplete"; }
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
    title: routine ? routine.name : t("newRoutine"), body: flow, onClose: tone.close,
    footer: [test, button(t("cancel"), { iconName: "close", onclick: () => dialog.ask() }), save],
    canClose: async () => JSON.stringify(draft) === original || confirm(root, t, { title: t("discardTitle"), text: t("discardText"), ok: t("discard") }),
  });
}
