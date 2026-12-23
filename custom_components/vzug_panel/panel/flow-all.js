// Ablauf aller Routinen und Meldungen eines Geräts auf einem Zeitstrahl, jede Zeile mit ihrer Herkunft (Wunsch des Nutzers 2026-12-23).
// messages() rechnet die Regeln aus notifier.py nach, die Routinen kommen aus plan() in flow.js.
const V = new URL(import.meta.url).search;
const [{ h, icon, button, openDialog }, { lookOf }, { plan, words, minutesOf, inWindow, nextStart, DAY, UNLOADED_AFTER, SHOWN, STEPS }] = await Promise.all(["ui", "tiles", "flow"].map((name) => import(`./${name}.js${V}`)));

const MESSAGES = "messages";
// Farbe je Herkunft; der Name steht immer dabei
const COLORS = ["#9333ea", "#0d9488", "#d97706", "#db2777", "#64748b"];

const flat = (routine) => routine.steps.flatMap((s) => (s.type === "group" ? s.steps : [s]));
// Für welche Empfänger eine eingeschaltete Fertig-Routine entscheidet: für sie schweigt die allgemeine Meldung (decided() in routines.py)
function decided(routines, type) {
  const done = routines.filter((r) => r.enabled && r.event === "done");
  const found = done.flatMap((r) => flat(r).filter((s) => s.type === type));
  if (type === "remind") found.push(...done.flatMap((r) => r.steps.filter((s) => s.type === "group").flatMap((s) => s.steps.filter((x) => x.type === "push"))));
  return new Set(found.flatMap((s) => s.targets));
}

// Die Meldungen aus den Einstellungen des Geräts: beim Ende, nach der Ruhezeit nachgeholt, danach die Erinnerungen
export function messages(options, routines, end) {
  if (!options.push || !options.recipients.length) return [];
  const split = (type) => {
    const taken = decided(routines, type);
    return [options.recipients.filter((id) => !taken.has(id)), options.recipients.filter((id) => taken.has(id))];
  };
  const quiet = options.quiet && { from: options.quiet_from, to: options.quiet_to };
  const over = (at) => at - end > UNLOADED_AFTER;
  const out = [];
  const add = (values) => out.push({ source: MESSAGES, checks: [], targets: [], ...values });
  const [told, silent] = split("push");
  const [reminded, unreminded] = split("remind");
  const first = quiet && inWindow(end, quiet) ? nextStart(end, quiet.to) : end;
  const skipped = { silent, unreminded: options.remind ? unreminded : [] };
  if (first > end && told.length) add({ at: end, waits: first, window: quiet, ...skipped });
  if (told.length ? !over(first) : silent.length) add({ at: told.length ? first : end, targets: told, was: told.length && first > end ? end : undefined, window: quiet, ...(first === end || !told.length ? skipped : {}) });
  if (!options.remind || !reminded.length) return out;
  let at = first;
  for (let count = 1; count <= options.remind_times; count += 1) {
    const due = at += options.remind_minutes;
    while (quiet && !over(at) && inWindow(at, quiet)) at = nextStart(at, quiet.to);
    if (over(at)) {
      // Der Takt setzt vorher auf "Ausgeräumt" (tracker.py)
      out.unloaded = true;
      break;
    }
    add({ at, reminder: count, targets: reminded, was: at > due ? due : undefined, window: quiet, fold: count > SHOWN && options.remind_times > SHOWN + 1,
      checks: options.remind_unless.length ? [{ type: "quiet", entities: options.remind_unless, minutes: 0 }] : [] });
  }
  return out;
}

// Zeilen einer Routine, ohne die Pausen: wer später kommt als sein Abstand, sagt warum (was, window)
function entriesOf(routine, times) {
  const anchor = { done: times.end, soon: times.end, start: times.start, crease: times.crease }[routine.event];
  const { rows, closed, stops } = plan(routine, anchor, times);
  const out = [];
  let held = null;
  for (const row of rows) {
    if (row.wait) {
      if (row.until) held ??= { was: row.at, window: row.until };
      continue;
    }
    if (row.stop === "unloaded") out.unloaded = true;
    else if (row.stop === "never" || row.stop === "running") out.push({ source: routine.id, at: row.at, note: row.stop, checks: [], acts: [] });
    else if (row.acts?.length || (row.checks?.length && row.checks.includes(closed))) out.push({ source: routine.id, anchor, began: rows[0].at, closed, ...row, fold: !!row.fold, ...held });
    held = null;
  }
  return Object.assign(out, { stops });
}

export function openFlowAll(ctx, deviceId, { options, kind, name, dirty }) {
  const { t, root } = ctx;
  const device = () => ctx.data().devices.find((d) => d.id === deviceId);
  const routines = () => ctx.data().routines.filter((r) => r.device_id === deviceId);
  const { clock, span, names, phones, window, hour, doneText, act, actRow, checkRow, node, why } = words(ctx, kind, () => options().push_details);
  const shift = (time, hours) => `${String((minutesOf(time) / 60 + hours + 24) % 24).padStart(2, "0")}:00`;

  // Start und Knitterschutz nur, wenn eine Routine davon abhängt; beide sind Annahmen und lassen sich ändern
  const d = device();
  const end = hour(d.end || d.finished || d.last_finished || new Date().toISOString());
  const began = d.start && d.phase !== "idle" ? hour(d.start) : shift(end, -2);
  const given = { start: began === end ? shift(end, -1) : began, end, crease: shift(end, 1) };
  const inputs = Object.fromEntries(["start", "end", "crease"].map((id) => {
    const el = h("input", { type: "time", class: "vz-input", value: given[id], "aria-label": t(`flowAsk_${id === "end" ? "done" : id}`), onchange: () => { if (!el.value) el.value = given[id]; draw(); } });
    return [id, el];
  }));
  const asks = Object.fromEntries(Object.entries(inputs).map(([id, el]) => [id, h("label", { class: "vz-ask" }, icon({ start: "play", end: "timer", crease: "hanger" }[id], 22), h("span", {}, t(`flowAsk_${id === "end" ? "done" : id}`)), el)]));
  const line = h("div", { class: "vz-line" });
  const rest = h("div");
  const top = h("div");
  const unfolded = new Set();

  function draw() {
    const all = routines();
    const active = all.filter((r) => r.enabled);
    const now = options();
    asks.start.hidden = !active.some((r) => r.event === "start" || (r.event === "soon" && r.conditions.some((c) => c.type === "after")));
    asks.crease.hidden = !active.some((r) => r.event === "crease");
    const times = { end: minutesOf(inputs.end.value) };
    if (!asks.start.hidden) times.start = minutesOf(inputs.start.value) - (inputs.start.value >= inputs.end.value ? DAY : 0);
    if (!asks.crease.hidden) times.crease = minutesOf(inputs.crease.value) + (inputs.crease.value < inputs.end.value ? DAY : 0);

    const told = messages(now, all, times.end);
    const flows = new Map(active.map((r) => [r.id, entriesOf(r, times)]));
    const color = new Map(all.map((r, i) => [r.id, COLORS[i % COLORS.length]]));
    const chip = (id) => {
      const own = id === MESSAGES;
      return h("span", { class: "vz-src", style: `--s:${own ? STEPS.push[1] : color.get(id)}` }, icon(own ? "bell" : "flow", 15), h("span", {}, own ? t("tab_push") : all.find((r) => r.id === id).name));
    };
    const mark = (at) => (at === times.end ? t("end") : `${at > times.end ? "+" : "−"}${span(Math.abs(at - times.end))}`);

    // Alles auf einen Zeitstrahl; die erste zusammengefasste Wiederholung steht für die übrigen
    const entries = [];
    for (const [id, list] of [[MESSAGES, told], ...flows]) {
      const folded = unfolded.has(id) ? [] : list.filter((e) => e.fold);
      entries.push(...list.filter((e) => !folded.includes(e)));
      const rounds = folded.filter((e) => e.round || e.reminder);
      if (folded.length) entries.push({ source: id, at: folded[0].at, more: rounds.length, last: folded.at(-1).at });
    }
    const paused = now.paused;
    const events = new Map([[times.end, [t("flowEvent_done")]]]);
    const happens = (at, text) => events.set(at, [...(events.get(at) || []), text]);
    if (times.start !== undefined) happens(times.start, t("flowEvent_start"));
    if (times.crease !== undefined) happens(times.crease, t("flowEvent_crease"));
    const unloaded = told.unloaded || [...flows.values()].some((list) => list.unloaded);
    if (unloaded) happens(times.end + UNLOADED_AFTER, t("flowCounts"));

    const block = (e) => {
      const r = active.find((x) => x.id === e.source);
      const label = e.round ? t("flowRound", { count: e.round }) : e.reminder ? t("flowReminder", { count: e.reminder }) : "";
      const head = h("div", { class: "vz-from" }, chip(e.source), label && h("span", { class: "vz-sub" }, label));
      if (e.more) return h("div", { class: "vz-part" }, head, button(t("flowMore", { count: e.more, time: clock(e.last) }), { iconName: "plus", onclick: () => { unfolded.add(e.source); draw(); } }));
      if (e.note) return h("div", { class: "vz-part" }, head, h("div", { class: "vz-sub" }, t(`flowStop_${e.note}`)));
      const late = e.was !== undefined && h("div", { class: "vz-check" }, icon("moon", 18), h("span", {}, t(r ? "flowLate" : "flowLateQuiet", { time: clock(e.was), window: window(e.window) })));
      if (r) {
        return h("div", { class: "vz-part" }, head, e.early && h("div", { class: "vz-sub" }, t("flowEarly")), late, e.checks.map((c) => checkRow(r.event, c, e.anchor, e.at, e.closed)),
          e.acts.map((item) => actRow(r.event, item, e.anchor - (item.again ? e.at : e.began))));
      }
      const push = (ids, text, skip, title = "flowPush") => act(...STEPS.push, t(title, { names: phones(ids) }), text, skip);
      return h("div", { class: "vz-part" }, head, late, e.checks.map((c) => checkRow("done", c, times.end, e.at)),
        e.waits && h("div", { class: "vz-check" }, icon("moon", 18), h("span", {}, t("flowHeld", { window: window(e.window), time: clock(e.waits) }))),
        e.targets.length ? push(e.targets, e.reminder ? `"${t("flowSay_remind")}"` : doneText(true)) : null,
        e.silent?.length ? push(e.silent, t("flowTaken"), true) : null,
        e.unreminded?.length ? push(e.unreminded, t("flowTaken"), true, "flowRemindOf") : null);
    };
    const moments = [...new Set([...events.keys(), ...entries.map((e) => e.at)])].sort((a, b) => a - b);
    const nothing = !entries.length;
    line.replaceChildren(...(paused || nothing ? [] : [
      ...moments.map((at) => node(events.has(at) ? "vz-first" : "", clock(at), mark(at), events.has(at) && h("b", {}, events.get(at).join(" · ")), entries.filter((e) => e.at === at).map(block))),
      node("vz-last", "", "", h("b", {}, t("flowAllEnd")))]));
    top.replaceChildren(...[dirty() && t("flowDraft"), paused ? t("flowAllPaused") : nothing && t("flowNothing")].filter(Boolean).map((text) => h("p", { class: "vz-sub vz-lead" }, text)));

    // Was vorzeitig beendet, und für wen
    const ends = new Map([...flows].filter(([, list]) => list.stops).map(([id, list]) => [id, list.stops]));
    if (told.some((e) => e.reminder)) ends.set(MESSAGES, { how: "next", seen: now.remind_unless, over: true });
    else if (told.some((e) => e.waits)) ends.set(MESSAGES, { how: "first", seen: [], over: true });
    const seen = [...new Set([...ends.values()].flatMap((s) => s.seen))];
    const chips = (ids) => h("span", { class: "vz-srcs" }, ids.map(chip));
    const pick = (test) => [...ends].filter(([, s]) => test(s)).map(([id]) => id);
    const off = all.filter((r) => !r.enabled);
    rest.replaceChildren(...[
      !paused && ends.size && h("div", { class: "vz-stops" }, h("b", {}, t("flowAllStops")),
        pick((s) => s.over).length ? why("check", t("flowAllUnloaded"), chips(pick((s) => s.over))) : null,
        pick((s) => !s.over).length ? why("wash", t("flowAllDone"), chips(pick((s) => !s.over))) : null,
        seen.map((id) => why("motion", t("flowAllSeen", { names: names([id]) }), chips(pick((s) => s.seen.includes(id))))),
        pick((s) => s.how === "repeat").length ? h("p", { class: "vz-sub" }, t("flowLoose")) : null),
      !paused && now.quiet && told.length && active.length && h("div", { class: "vz-check" }, icon("moon", 18), h("span", {}, t("flowQuietOnly", { window: window({ from: now.quiet_from, to: now.quiet_to }) }))),
      off.length && h("p", { class: "vz-sub vz-lead" }, t("flowAllOff", { names: off.map((r) => r.name).join(", ") })),
    ].filter(Boolean));
  }
  draw();
  const stop = ctx.onData(() => (device() ? draw() : dialog.close()));
  const dialog = openDialog(root, t, {
    title: t("flowAll"), look: { ...lookOf(device(), "", options(), kind()), where: name() }, onClose: stop,
    body: h("div", { class: "vz-plan" }, h("div", { class: "vz-asks" }, Object.values(asks)), top, line, rest),
    footer: [button(t("close"), { iconName: "check", primary: true, onclick: () => dialog.ask() })],
  });
  return dialog;
}
