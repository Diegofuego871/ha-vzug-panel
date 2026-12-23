// Ablauf einer Routine zum Lesen: ein Zeitstrahl für ein angenommenes Programmende (Entscheid "Ablauf A").
// plan() rechnet dieselben Regeln wie routines.py nach; ändert sich dort etwas, muss es auch hier gelten.
const V = new URL(import.meta.url).search;
const [{ h, icon, button, badge, openDialog, phoneItems }, { lookOf }, { contentText }] = await Promise.all(["ui", "tiles", "content"].map((name) => import(`./${name}.js${V}`)));

export const STEPS = { push: ["bell", "#2563eb"], sound: ["speaker", "#9333ea"], action: ["bulb", "#0d9488"], wait: ["timer", "#64748b"], remind: ["repeat", "#d97706"], group: ["repeat", "#d97706"] };
export const CONDITIONS = { time: "clock", home: "home", after: "timer", quiet: "motion", state: "state" };

export const DAY = 1440;
// 12 Stunden nach dem Ende gilt eine Maschine als ausgeräumt (tracker.py)
export const UNLOADED_AFTER = 720;
// Bei mehr Wiederholungen stehen nur die ersten da, der Rest auf Wunsch
export const SHOWN = 3;

export const minutesOf = (clock) => Number(clock.slice(0, 2)) * 60 + Number(clock.slice(3, 5));
export const inDay = (at) => ((at % DAY) + DAY) % DAY;
export const inWindow = (at, { from, to }) => {
  const [now, start, end] = [inDay(at), minutesOf(from), minutesOf(to)];
  return start < end ? start <= now && now < end : now >= start || now < end;
};
export const nextStart = (at, clock) => at + (inDay(minutesOf(clock) - at) || DAY);

// Für diese Empfänger entscheidet eine Routine: die Standardmeldung und ihre Erinnerungen schweigen dort, auch wenn ihre Bedingungen nicht zutreffen (decided() in routines.py)
export function replaced(routine) {
  if (!routine.enabled || routine.event !== "done") return { push: [], remind: [] };
  const targets = (steps, type) => steps.filter((s) => s.type === type).flatMap((s) => s.targets);
  const groups = routine.steps.filter((s) => s.type === "group").flatMap((s) => s.steps);
  // Eine Meldung in einer Gruppe wiederholt sich und erinnert damit schon
  return { push: [...targets(routine.steps, "push"), ...targets(groups, "push")], remind: [...targets(routine.steps, "remind"), ...targets(groups, "push")] };
}

// Was davon bei diesem Gerät eingeschaltet ist, also wirklich entfällt
export function silenced(routine, options) {
  const { push, remind } = replaced(routine);
  const known = options?.push ? options.recipients : [];
  return { push: known.filter((id) => push.includes(id)), remind: options?.remind ? known.filter((id) => remind.includes(id)) : [] };
}

// Alles in Minuten; anchor ist die angenommene Uhrzeit: das Programmende, bei "startet" der Start.
// known: Start und Ende des Programms, wo die Ansicht beide kennt (flow-all.js). Ohne sie bleibt offen, was davon abhängt.
// Ergibt Zeilen { at, checks, acts } und dazwischen { wait } oder { stop }, dazu was vorzeitig beendet.
export function plan(routine, anchor, known = {}) {
  const { event } = routine;
  const over = event === "done" || event === "crease";
  const rows = [];
  const finish = over ? known.end ?? anchor : event === "soon" ? anchor : known.end ?? Infinity;
  // Ist das Programm kürzer, geschieht "bald fertig" gleich beim Start
  let at = event === "soon" ? Math.max(anchor - routine.minutes, known.start ?? -Infinity) : anchor;
  let row = null; // was gleichzeitig geschieht, steht in einer Zeile
  let fold = null;
  let early = false; // nach einer Wiederholung: endet sie vorher, geht es auch vorher weiter
  let loose = false; // Schritte, die auch nach "Ausgeräumt" noch laufen
  const add = (values = {}) => { row = { at, checks: [], acts: [], fold, early, ...values }; early = false; rows.push(row); return row; };
  const wait = (minutes, until) => { rows.push({ at, wait: minutes, until, fold }); at += minutes; row = null; };
  const act = (step, again = false) => (row || add()).acts.push({ step, again, skip: !!step.hours && !inWindow(at, step.hours) });
  // Nach 12 Stunden, oder vor dem Ende sobald das Programm fertig ist, wiederholt sich nichts mehr
  const ended = () => (over ? at - finish > UNLOADED_AFTER && "unloaded" : at >= finish && "finished") || null;

  add({ event });
  const after = Math.max(0, ...routine.conditions.filter((c) => c.type === "after").map((c) => c.minutes));
  const others = routine.conditions.filter((c) => c.type !== "after");
  const since = { done: anchor, start: anchor, soon: known.start, crease: known.end }[event];
  if (after && since !== undefined) {
    if (since + after > at) {
      row.none = true;
      wait(since + after - at);
      if (ended()) return { rows: [...rows, { at, stop: ended() }, { end: true }], closed: null, stops: null };
      add();
    }
  } else if (after) {
    // Wie lange der Start, oder beim Knitterschutz das Ende, schon her ist, weiss niemand im Voraus
    row.checks.push({ type: "after", minutes: after });
  }
  row.checks.push(...others);
  const closed = others.find((c) => c.type === "time" && !inWindow(at, c));
  if (closed) return { rows: [...rows, { end: true }], closed, stops: null };

  // Nach jedem Abstand eine Runde; ausserhalb der Zeiträume wartet sie bis zu deren Beginn
  const rounds = ({ minutes, times }, windows, round) => {
    const id = rows.length;
    for (let count = 1; count <= times; count += 1) {
      fold = count > SHOWN && times > SHOWN + 1 ? id : null;
      const before = rows.length;
      wait(minutes);
      let closed = null;
      for (let tries = 0; tries < 10 && !ended() && (closed = windows.find((w) => !inWindow(at, w))); tries += 1) wait(nextStart(at, closed.from) - at, closed);
      const reason = ended() || (closed && "never");
      if (reason) {
        rows.length = before;
        fold = null;
        rows.push({ at, stop: reason });
        break;
      }
      round(count);
    }
    fold = row = null;
    early = true;
  };
  const steps = (list, again) => {
    for (const step of list) {
      if (ended()) return;
      if (step.type === "wait") wait(step.minutes);
      else act(step, again);
    }
  };
  let later = false;
  for (const step of routine.steps) {
    if (step.type === "wait") wait(step.minutes);
    else if (step.type === "group") {
      steps(step.steps, false);
      rounds(step, step.conditions.filter((c) => c.type === "time"), (round) => { add({ round, checks: [...step.conditions] }); steps(step.steps, true); });
    } else if (step.type === "remind") {
      // Erinnert wird nur an fertige Wäsche: vor dem Ende bleibt es bei einmal Warten
      if (!over) { wait(step.minutes); rows.push({ at, stop: "running" }); }
      else rounds(step, step.hours ? [step.hours] : [], (reminder) => { add({ reminder, checks: step.unless.length ? [{ type: "quiet", entities: step.unless, minutes: 0 }] : [] }).acts.push({ step, again: true, skip: false }); });
    } else {
      act(step);
      loose ||= later;
      continue;
    }
    later = true;
  }
  rows.push({ end: true });
  // Wer "da war", beendet nur, was jede Wiederholung prüft; die erste Meldung nur, wenn die Routine es auch selbst prüft
  const quiet = (conditions) => conditions.filter((c) => c.type === "quiet" && !c.minutes).flatMap((c) => c.entities);
  const repeats = routine.steps.filter((s) => s.type === "group" || (s.type === "remind" && over)).map((s) => (s.type === "group" ? quiet(s.conditions) : s.unless));
  const own = quiet(others);
  const seen = repeats.length ? [...new Set(repeats[0])].filter((id) => repeats.every((list) => list.includes(id))) : [...new Set(own)];
  if (after && seen.some((id) => !own.includes(id))) loose = true;
  return { rows, closed: null, stops: repeats.length ? { how: loose ? "repeat" : "next", seen, over } : after ? { how: "first", seen, over } : null };
}

// Texte und Zeilen, die beide Ansichten gleich zeigen. kind und details: Art des Geräts und Inhalt der Fertig-Meldung
export function words(ctx, kind, details) {
  const { t } = ctx;
  const { locale } = ctx.format();
  const clock = (at) => new Date(2000, 0, 1, 0, inDay(at)).toLocaleTimeString(locale.tag, { hour: "2-digit", minute: "2-digit", hour12: locale.hour12 });
  const span = (minutes) => (minutes < 60 ? `${minutes} ${t("minutes")}` : `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")} ${t("hours")}`);
  const nameOf = (id) => ctx.hass().states?.[id]?.attributes.friendly_name || id;
  const names = (ids) => ids.map(nameOf).join(", ");
  const phones = (ids) => phoneItems(ids).map((p) => p.name).join(", ");
  const window = (c) => t("fromTo", { from: clock(minutesOf(c.from)), to: clock(minutesOf(c.to)) });
  // Vorgabe für die angenommene Uhrzeit: die nächstgelegene volle Stunde (Wunsch des Nutzers), in der Zeitzone von Home Assistant wie die Zeiten der Routinen
  const hour = (iso) => {
    const at = minutesOf(new Date(iso).toLocaleTimeString("sv", { hour: "2-digit", minute: "2-digit", timeZone: ctx.hass().config?.time_zone }));
    return `${String(Math.round(at / 60) % 24).padStart(2, "0")}:00`;
  };

  const checkText = (event, c, anchor) => {
    const since = event === "done" ? t("flowQuietSince", { time: clock(anchor), names: names(c.entities || []) }) : t(event === "crease" ? "flowQuietEnd" : "flowQuietStart", { names: names(c.entities || []) });
    return {
      time: () => t("flowTimeIs", { window: window(c) }),
      home: () => t("flowHome"),
      after: () => t("flowAfter", { text: t(`afterSummary_${event === "crease" ? "end" : "start"}`, { count: c.minutes }) }),
      quiet: () => (c.minutes ? t("flowQuietFor", { count: c.minutes, names: names(c.entities) }) : since),
      state: () => {
        const state = ctx.hass().states?.[c.entity_id];
        const text = `${nameOf(c.entity_id)} = ${(state && ctx.hass().formatEntityState?.(state, c.state)) || c.state}`;
        return t("flowState", { text: c.since || c.minutes ? t(`stateSummary_${c.since ? (event === "done" || event === "crease" ? "end" : "start") : "for"}`, { text, count: c.minutes }) : text });
      },
    }[c.type]();
  };
  const doneText = (withDetails) => [`"${t(`done_${kind()}`)}"`, withDetails && details().map((id) => t(`detail_${id}`)).join(", ")].filter(Boolean).join(" · ");
  const automatic = (event, { again, step }, left) => {
    if (again && (event === "done" || event === "crease")) return `"${t("flowSay_remind")}"`;
    return event === "done" ? doneText(step.type === "push") : `"${t(`flowSay_${event}`, { count: left })}"`;
  };
  const act = (symbol, color, title, text, skip) => h("div", { class: `vz-act${skip ? " vz-skip" : ""}` }, badge(symbol, color), h("div", {}, h("b", {}, title), h("small", {}, text)));
  const actRow = (event, item, left) => {
    const { step, skip } = item;
    const type = step.type === "remind" ? "push" : step.type;
    const [title, text] = {
      push: () => [t("flowPush", { names: phones(step.targets) }), step.content.length ? contentText(t, step.content, event) : automatic(event, item, left)],
      sound: () => [t("step_sound"), `${t(`sound_${step.sound}`)} · ${names(step.players)} · ${step.volume}\u00a0%${step.repeat > 1 ? ` · ${step.repeat}×` : ""}`],
      action: () => [nameOf(step.entity_id), t(`service_${step.service}`)],
    }[type]();
    return act(...STEPS[type], title, skip ? t("flowSkipped", { window: window(step.hours) }) : text, skip);
  };
  // Eine Bedingung; closed ist der Zeitraum, der nicht passt
  const checkRow = (event, c, anchor, at, closed) => h("div", { class: `vz-check${c === closed ? " vz-no" : ""}` }, icon(c === closed ? "close" : CONDITIONS[c.type], 18), h("span", {}, c === closed ? t("flowClosed", { time: clock(at), window: window(c) }) : checkText(event, c, anchor)));
  const node = (style, time, small, ...content) => h("div", { class: `vz-at${style ? ` ${style}` : ""}` }, h("div", { class: "vz-time" }, time, small && h("small", {}, small)), h("div", { class: "vz-rail" }, style !== "vz-pause" && h("span", { class: "vz-dot" })), h("div", { class: "vz-what" }, content));
  const why = (name, ...content) => h("div", {}, icon(name, 20), h("span", {}, content));
  return { clock, span, names, phones, window, hour, doneText, act, actRow, checkRow, node, why };
}

export function openFlow(ctx, routineId, onEdit) {
  const { t, root } = ctx;
  const routine = () => ctx.data().routines.find((r) => r.id === routineId);
  const device = () => ctx.data().devices.find((d) => d.id === routine()?.device_id);
  const { clock, span, names, phones, window, hour, act, actRow, checkRow, node, why } = words(ctx, () => device()?.kind || "other", () => device()?.options.push_details || []);

  const known = () => {
    const d = device();
    return hour((routine().event === "start" ? null : d?.end || d?.finished || d?.last_finished) || new Date().toISOString());
  };
  const input = h("input", { type: "time", class: "vz-input", value: known(), "aria-label": t("flowTime"), onchange: () => { if (!input.value) input.value = known(); draw(); } });
  const ask = h("span");
  const line = h("div", { class: "vz-line" });
  const rest = h("div");
  const unfolded = new Set();

  function draw() {
    const r = routine();
    if (!r) return;
    const anchor = minutesOf(input.value);
    const { rows, closed, stops } = plan(r, anchor);
    const gone = silenced(r, device()?.options);
    ask.textContent = t(`flowAsk_${r.event}`);
    let told = false;
    const mark = (at) => (at === anchor ? { done: t("end"), start: t("flowStart") }[r.event] || "" : `${at > anchor ? "+" : "−"}${span(Math.abs(at - anchor))}`);
    const titleOf = (row) => {
      const tells = row.acts.some((a) => !a.skip && ["push", "remind"].includes(a.step.type));
      const first = tells && !told;
      told ||= tells;
      if (row.event) return t(`flowEvent_${row.event}`);
      if (row.round) return t("flowRound", { count: row.round });
      if (row.reminder) return t("flowReminder", { count: row.reminder });
      return t(first ? "flowFirst" : tells ? "flowNext" : row.acts.length ? "flowSteps" : "flowCheck");
    };
    const nodes = [];
    const folded = new Map();
    // Zwei Wartezeiten hintereinander (ein Schritt "Warten", dann der Abstand) sind eine
    const joined = rows.reduce((list, row) => {
      const last = list.at(-1);
      if (row.wait && !row.until && last?.wait && !last.until && last.fold === row.fold) return [...list.slice(0, -1), { ...last, wait: last.wait + row.wait }];
      return [...list, row];
    }, []);
    joined.forEach((row) => {
      if (row.fold && !unfolded.has(row.fold)) {
        const group = folded.get(row.fold) || { count: 0, at: null, index: nodes.length };
        if (!folded.has(row.fold)) nodes.push(null);
        if (row.round || row.reminder) { group.count += 1; group.at = row.at; }
        folded.set(row.fold, group);
        return;
      }
      if (row.end) nodes.push(node("vz-last", "", "", h("b", {}, t("flowEnd"))));
      else if (row.stop) nodes.push(node("vz-pause", "", "", t(`flowStop_${row.stop}`)));
      else if (row.wait) nodes.push(node("vz-pause", "", "", row.until ? t("flowUntil", { window: window(row.until), time: clock(minutesOf(row.until.from)) }) : t("flowWait", { time: row.wait < 60 ? t("inMinutes", { count: row.wait }) : span(row.wait) })));
      else {
        nodes.push(node(row.event ? "vz-first" : "", clock(row.at), mark(row.at), h("b", {}, titleOf(row)),
          row.none && h("div", { class: "vz-sub" }, t("flowNone")), row.early && h("div", { class: "vz-sub" }, t("flowEarly")),
          row.checks.map((c) => checkRow(r.event, c, anchor, row.at, closed)),
          row.acts.map((item) => actRow(r.event, item, item.again ? anchor - row.at : r.minutes)),
          row.event && [["push", "flowStandard"], ["remind", "flowRemindOf"]].map(([type, title]) => gone[type].length > 0 && act(...STEPS.push, t(title, { names: phones(gone[type]) }), t("flowInstead"), true))));
      }
    });
    for (const [id, group] of folded) nodes[group.index] = node("vz-pause", "", "", button(t("flowMore", { count: group.count, time: clock(group.at) }), { iconName: "plus", onclick: () => { unfolded.add(id); draw(); } }));
    line.replaceChildren(...nodes);
    rest.replaceChildren(...[
      !r.enabled || device()?.options.paused ? h("p", { class: "vz-sub vz-lead" }, t(r.enabled ? "flowPaused" : "flowOff")) : null,
      stops && h("div", { class: "vz-stops" }, h("b", {}, t(`flowStops_${stops.how}`)),
        stops.seen.length ? why("motion", t("flowSeen", { names: names(stops.seen) })) : null,
        stops.over ? [why("check", t("flowUnloaded")), why("wash", t("flowNextRun"))] : why("check", t("flowDone")),
        stops.how === "repeat" ? h("p", { class: "vz-sub" }, t("flowLoose")) : null),
    ].filter(Boolean));
  }
  draw();
  const stop = ctx.onData(() => {
    if (!routine()) return dialog.close();
    dialog.heading.textContent = routine().name;
    draw();
  });
  const look = () => { const d = device(); return d && { ...lookOf(d), where: `${t("flowTitle")} · ${d.name}` }; };
  const dialog = openDialog(root, t, {
    title: routine().name, look: look(), onClose: stop,
    body: h("div", { class: "vz-plan" }, h("label", { class: "vz-ask" }, icon("timer", 22), ask, input), line, rest),
    footer: [button(t("edit"), { iconName: "pen", onclick: () => { const r = routine(); dialog.close(); onEdit(r); } }), button(t("close"), { iconName: "check", primary: true, onclick: () => dialog.ask() })],
  });
  return dialog;
}
