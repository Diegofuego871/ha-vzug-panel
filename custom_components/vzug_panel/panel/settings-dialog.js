// Einstellungen einer Maschine: vier Reiter, die Vorschau nur unter "Anzeige" und dort zuunterst (Wunsch des Nutzers).
const V = new URL(import.meta.url).search;
const [{ h, icon, button, toggleRow, chips, picker, stepper, minuteStepper, section, tabs, openDialog, confirm, toast, phoneItems, toggle, iconButton }, { createTile, lookOf, symbolOf }, { routineList }, { openFlowAll }, { silenced }, { samples }, { sorter }, { livePreview }, { sensorField }] = await Promise.all(["ui", "tiles", "routines", "flow-all", "flow", "content", "order", "live", "sensors"].map((name) => import(`./${name}.js${V}`)));

const COLORS = ["#0d9488", "#2563eb", "#9333ea", "#db2777", "#d97706", "#64748b"];
// Dieselben wie SYMBOLS in settings.py (Test)
export const SYMBOLS = [
  "washing-machine", "tumble-dryer", "dishwasher", "stove", "microwave", "toaster-oven", "pot-steam", "fridge", "coffee-maker", "fan",
  "tshirt-crew", "hanger", "basket", "iron", "shoe-sneaker", "water", "spray-bottle", "silverware-fork-knife", "glass-wine", "snowflake",
];
// Dieselben wie DETAILS in settings.py (Test)
export const DETAILS = ["program", "duration", "time", "energy", "water"];
const KINDS = ["wash", "dry", "dish", "other"];

export async function openSettings(ctx, deviceId) {
  const { t, root } = ctx;
  const device = () => ctx.data().devices.find((d) => d.id === deviceId);
  let choices;
  try {
    choices = await ctx.call("choices");
  } catch (err) {
    return toast(root, ctx.errorText(err), true);
  }
  const draft = structuredClone(device().options);
  const original = JSON.stringify(draft);
  let base = structuredClone(draft);
  const phones = phoneItems(choices.notify);
  const preview = createTile(ctx, { preview: true });
  const kind = () => (draft.kind === "auto" ? device().guess : draft.kind);

  const shownName = () => draft.name || device()?.ha_name || "";

  // Vorschau: im Ruhezustand ein erfundener Lauf, sonst sähe man von Animation, Farbe und Ende nichts
  const demo = () => {
    const live = device();
    if (!live || live.phase !== "idle") return live && { ...live, name: shownName() };
    const at = (minutes) => new Date(Date.now() + minutes * 60000).toISOString();
    return { ...live, name: shownName(), reachable: true, phase: "running", program: t("demoProgram"), start: at(-75), end: at(42), energy: live.energy || "0.5", water: live.water || "46", status: null };
  };
  const paint = () => {
    const shown = demo();
    if (shown) preview.update(shown, draft, kind());
    dialog?.paintLook(lookOf(device(), t("settings"), draft, kind()));
  };
  const set = (key) => (value) => { draft[key] = value; paint(); paintRules(); };
  const row = (key, iconName, extra, color) => toggleRow({ iconName, color, extra, title: t(`${key}Title`), text: t(`${key}Text`), value: draft[key], onChange: set(key), key });
  const time = (key) => h("input", { type: "time", class: "vz-input", required: true, "aria-label": t(key), value: draft[key], onchange: (e) => { if (e.target.value) set(key)(e.target.value.slice(0, 5)); else e.target.value = draft[key]; } });

  let redraw = () => {};
  // Hinweis im Reiter "Meldungen", welche aktiven Routinen die Standardmeldung ersetzen
  let paintRules = () => {};
  // Symbol: nur das gewählte, die Auswahl liegt hinter der Taste (Entscheid "Symbol B")
  const symbolPart = () => {
    const now = h("span", { class: "vz-sym vz-symbig" });
    const name = h("span", { class: "vz-sub" });
    const auto = button(t("automatic"), { iconName: "sync", "data-key": "symbolAuto", onclick: () => choose("auto") });
    const change = button(t("change"), { iconName: "pen", "data-key": "symbol", onclick: () => {
      const picked = symbolOf(draft, kind());
      const picker = openDialog(root, t, {
        title: t("chooseSymbol"), small: true,
        body: h("div", { class: "vz-syms", role: "radiogroup", "aria-label": t("symbol"), style: `--c:${draft.color}` }, SYMBOLS.map((id) => h("button", {
          type: "button", role: "radio", "data-id": id, "aria-checked": String(id === picked), "aria-label": t(`symbol_${id}`), title: t(`symbol_${id}`), onclick: () => { choose(id); picker.close(); },
        }, icon(id, 26)))),
      });
    } });
    const choose = (id) => {
      draft.symbol = id;
      redraw();
      paint();
      if (id === "auto") change.focus();
    };
    redraw = () => {
      now.style.setProperty("--c", draft.color);
      now.replaceChildren(icon(symbolOf(draft, kind()), 28));
      auto.hidden = draft.symbol === "auto";
      name.textContent = t(draft.symbol === "auto" ? "symbolAutoText" : "symbolText");
    };
    redraw();
    return section(t("symbol"), h("div", { class: "vz-symnow" }, now, change, auto), name);
  };

  // Was in der Fertig-Meldung steht und in welcher Reihenfolge, mit Vorschau. Gilt auch für Routinen, darum neben dem Schalter der Pushmeldung statt darin
  const detailsPart = () => {
    const now = device();
    const sample = samples(ctx, now, kind());
    const said = h("span");
    const look = h("span", { class: "vz-noteicon", style: `--c:${draft.color}` }, icon(symbolOf(draft, kind()), 22));
    const show = () => {
      const details = draft.push_details.map((id) => sample[id]).filter(Boolean).join(", ").replace(/\.$/, "");
      said.textContent = [t(`done_${kind()}`), details && `${details}.`].filter(Boolean).join(" ");
    };
    const list = h("div", { class: "vz-details" });
    const store = () => { draft.push_details = [...list.children].filter((el) => !el.classList.contains("vz-off")).map((el) => el.dataset.id); show(); };
    let sort;
    const sorting = () => (sort ??= sorter(dialog.content, store));
    list.append(...[...draft.push_details, ...DETAILS.filter((id) => !draft.push_details.includes(id))].map((id) => {
      const name = t(`detail_${id}`);
      const el = h("div", { class: `vz-detail${draft.push_details.includes(id) ? "" : " vz-off"}`, "data-id": id },
        h("button", { type: "button", class: "vz-grip", "aria-label": t("moveOf", { name }), "data-key": `detail:${id}`, onpointerdown: (e) => sorting().grab(e, el), onkeydown: (e) => sorting().key(e, el) }, icon("drag", 22)),
        h("div", { class: "vz-tx" }, h("b", {}, name), h("span", { class: "vz-sub" }, sample[id] || t("detailMissing"))),
        toggle(name, draft.push_details.includes(id), (on) => { el.classList.toggle("vz-off", !on); store(); }, { "data-key": `show:${id}` }));
      return el;
    }));
    show();
    return section(t("details"), h("p", { class: "vz-sub vz-why" }, t("detailsText")), list,
      h("div", { class: "vz-note", role: "status", "aria-label": t("preview") }, look, h("div", { class: "vz-tx" }, h("b", {}, shownName()), said)));
  };

  // Restlaufzeit anderer Geräte: alle, sonst ein Schalter je Gerät. Mit nur einem Gerät gibt es nichts einzustellen.
  const othersPart = () => {
    const others = ctx.data().devices.filter((d) => d.id !== deviceId);
    if (!others.length) return null;
    const line = (key, title, text, value, onChange) => h("div", { class: "vz-dev" }, toggle(title, value, onChange, { "data-key": key }), h("div", { class: "vz-tx" }, h("b", {}, title), text && h("span", { class: "vz-sub" }, text)));
    const each = h("div", { hidden: draft.others_all }, others.map((d) => line(`others:${d.id}`, d.name, d.area, draft.others_devices.includes(d.id), (on) => {
      draft.others_devices = on ? [...draft.others_devices, d.id] : draft.others_devices.filter((id) => id !== d.id);
    })));
    return row("others", "clock", h("div", {}, line("others_all", t("allDevices"), t("allDevicesText"), draft.others_all, (on) => { draft.others_all = on; each.hidden = on; }), each), "#0d9488");
  };

  const sensors = (label, key, warn) => sensorField(ctx, { label: t(label), items: choices.visits, value: draft[key], own: () => device()?.area, warn, onChange: set(key) });

  // Ausräumen erkennen: die Zeichen der Maschine füllen das Protokoll, ein gewählter Sensor zählt wie der Tipp auf "Ausgeräumt"
  const detectPart = () => {
    const step = (number, ...content) => h("li", { class: "vz-stage" }, h("span", { class: "vz-stagenumber", "aria-hidden": "true" }, number), h("div", {}, content));
    return row("detect", "door", h("ol", { class: "vz-stages" },
      step(1, h("b", {}, t("detectAuto")), h("p", { class: "vz-sub" }, t("detectAutoText"))),
      step(2, h("b", {}, t("detectSensors")), h("p", { class: "vz-sub" }, t("detectSensorsText")), sensors("detectSensors", "unloaded_by", true))));
  };

  const panes = {
    look: () => [
      row("animation", "sync"), row("show_end", "clock"), row("show_usage", "leaf", null, "#2e9e4f"),
      section(t("color"), h("div", { class: "vz-chips", role: "radiogroup", "aria-label": t("color") }, [...new Set([...COLORS, draft.color])].map((color, i) => h("button", {
        type: "button", role: "radio", class: "vz-swatch", style: `--s:${color}`, "aria-checked": String(color === draft.color), "aria-label": `${t("color")} ${i + 1}`, "data-id": color,
        onclick: (e) => { e.currentTarget.parentNode.querySelectorAll("button").forEach((el) => el.setAttribute("aria-checked", String(el === e.currentTarget))); set("color")(color); redraw(); },
      })))),
      symbolPart(),
      section(t("kind"), chips({ label: t("kind"), value: draft.kind, onChange: (value) => { set("kind")(value); redraw(); }, items: [{ id: "auto", label: t("kindAuto", { kind: t(`kind_${device().guess}`) }) }, ...KINDS.map((id) => ({ id, label: t(`kind_${id}`), iconName: id }))] })),
      section(t("preview"), h("div", { class: "vz-prev" }, preview.el)),
    ],
    // Routinen speichern sofort und unabhängig vom Entwurf
    routines: () => {
      const list = routineList(ctx, deviceId);
      leave = list.stop;
      return [h("p", { class: "vz-sub vz-lead" }, t("routinesLead")), list.el, h("div", { class: "vz-actions" }, button(t("newRoutine"), { iconName: "plus", onclick: list.add }))];
    },
    push: () => {
      const test = button(t("testPush"), { iconName: "play", onclick: () => (draft.recipients.length ? ctx.busy(test, async () => { await ctx.call("test_push", { device_id: deviceId, options: draft }); toast(root, t("testSent")); }) : toast(root, t("needRecipient"), true)) });
      const rules = h("div", { class: "vz-rules" });
      paintRules = () => {
        const active = ctx.data().routines.filter((r) => r.device_id === deviceId && r.enabled).map((r) => ({ name: `"${r.name}"`, ...silenced(r, draft) }));
        const names = (ids) => ids.map((id) => phones.find((p) => p.id === id)?.name || id).join(", ");
        const line = (iconName, text) => h("div", { class: "vz-check" }, icon(iconName, 18), h("span", {}, text));
        const none = active.filter((r) => !r.push.length && !r.remind.length);
        rules.replaceChildren(...[...active.flatMap((r) => [r.push.length > 0 && line("flow", t("ruleReplaces", { name: r.name, names: names(r.push) })), !r.push.length && r.remind.length > 0 && line("flow", t("ruleReminds", { name: r.name, names: names(r.remind) }))]),
          none.length > 0 && line("check", t("ruleNone", { names: none.map((r) => r.name).join(", ") }))].filter(Boolean));
      };
      paintRules();
      leave = ctx.onData(paintRules);
      const targets = h("div", {}, rules, section(t("recipients"), picker(t, { label: t("recipients"), multi: true, items: phones, value: draft.recipients, onChange: set("recipients") })),
        h("div", { class: "vz-actions" }, test),
        row("remind", "repeat", h("div", {}, h("div", { class: "vz-pair" },
          section(t("every"), minuteStepper(t, { label: t("every"), value: draft.remind_minutes, onChange: set("remind_minutes") })),
          section(t("atMost"), stepper(t, { label: t("atMost"), value: draft.remind_times, min: 1, max: 100, unit: "×", onChange: set("remind_times") }))),
          section(t("unless"), h("p", { class: "vz-sub vz-why" }, t("unlessText")), sensors("unless", "remind_unless"))), "#d97706"),
        row("quiet", "moon", h("div", { class: "vz-times" }, time("quiet_from"), h("span", {}, "–"), time("quiet_to")), "#6366f1"));
      return [row("push", "bell", targets, "#2563eb"), detailsPart(), othersPart(), detectPart()].filter(Boolean);
    },
    live: () => {
      const test = button(t("testLive"), { iconName: "play", onclick: () => (draft.live_recipients.length
        ? ctx.busy(test, async () => { await ctx.call("test_live", { device_id: deviceId, options: draft }); toast(root, t("testLiveSent")); }) : toast(root, t("needRecipient"), true)) });
      const keep = minuteStepper(t, { label: t("keep_for"), value: draft.live_minutes, onChange: set("live_minutes") });
      keep.hidden = draft.live_keep !== "for";
      const shown = livePreview(ctx, draft, { kind, name: shownName, set });
      return [row("live", "cell", h("div", {}, shown.el,
      section(t("phones"), picker(t, { label: t("phones"), multi: true, items: [...phones].sort((a, b) => (b.iconName === "phone") - (a.iconName === "phone")), value: draft.live_recipients, onChange: set("live_recipients") }), phones.some((p) => p.iconName !== "phone") && h("p", { class: "vz-sub vz-lead" }, t("liveGroups"))),
      section(t("liveKeep"), chips({ label: t("liveKeep"), value: draft.live_keep, onChange: (v) => { set("live_keep")(v); keep.hidden = v !== "for"; shown.draw(); }, items: ["0", "for", "ack"].map((id) => ({ id, label: t(`keep_${id}`) })) })), keep,
      h("div", { class: "vz-actions" }, test), h("p", { class: "vz-sub" }, t("testLiveText")),
      h("p", { class: "vz-sub vz-lead" }, t("liveNeeds"))))];
    },
  };

  const pane = h("div", { class: "vz-pane" });
  let leave = () => {};
  const show = (id) => { redraw = paintRules = () => {}; leave(); leave = () => {}; pane.replaceChildren(...panes[id]()); if (dialog) dialog.content.scrollTop = 0; };
  let dialog;
  show("look");
  const pause = button("", { iconName: "pause", extra: "vz-left", onclick: () => { draft.paused = !draft.paused; paintPause(); paint(); } });
  const paintPause = () => {
    pause.setAttribute("aria-pressed", String(draft.paused));
    pause.replaceChildren(icon(draft.paused ? "play" : "pause", 18), h("span", {}, t(draft.paused ? "resume" : "pause")));
    pause.title = t("pauseText");
  };
  const save = button(t("save"), {
    iconName: "check", primary: true,
    onclick: () => ctx.busy(save, async () => {
      // Eingeschaltet, aber niemand gewählt: das wäre eine Meldung, die nie ankommt
      for (const [on, list, tab] of [["push", "recipients", "push"], ["live", "live_recipients", "live"]]) {
        if (draft[on] && !draft[list].length) {
          dialog.el.querySelector(`[data-tab="${tab}"]`).click();
          return toast(root, t("needRecipient"), true);
        }
      }
      if (draft.others && !draft.others_all && !ctx.data().devices.some((d) => d.id !== deviceId && draft.others_devices.includes(d.id)) && ctx.data().devices.length > 1) {
        dialog.el.querySelector('[data-tab="push"]').click();
        return toast(root, t("needOther"), true);
      }
      try {
        await ctx.call("save_device", { device_id: deviceId, options: draft, base });
      } catch (err) {
        if (err?.code !== "conflict") throw err;
        // Der Entwurf bleibt offen; nochmals Speichern überschreibt dann bewusst
        base = structuredClone(device().options);
        return toast(root, t("err_device_conflict"), true);
      }
      dialog.close();
      toast(root, t("saved"));
    }),
  });
  const clock = setInterval(paint, 10000);
  dialog = openDialog(root, t, {
    title: shownName(),
    look: lookOf(device(), t("settings"), draft, kind()),
    // Auf allen Reitern: der Ablauf aller Routinen und Meldungen zusammen, auch mit dem ungespeicherten Entwurf
    tools: iconButton("eyes", t("flowAll"), () => openFlowAll(ctx, deviceId, { options: () => draft, kind, name: shownName, dirty: () => JSON.stringify(draft) !== original }), { extra: "vz-eyes" }),
    bar: h("div", { class: "vz-tabs" }, tabs([["look", "palette"], ["routines", "flow"], ["push", "bell"], ["live", "cell"]].map(([id, iconName]) => ({ id, iconName, label: t(`tab_${id}`) })), "look", show)),
    body: pane,
    footer: [pause, button(t("cancel"), { iconName: "close", onclick: () => dialog.ask() }), save],
    canClose: async () => JSON.stringify(draft) === original || confirm(root, t, { title: t("discardTitle"), text: t("discardText"), ok: t("discard") }),
    onClose: () => { clearInterval(clock); leave(); },
  });
  // Stift neben dem Titel: Anzeigename nur für Panel und Meldungen. Leer gilt wieder der Name aus Home Assistant.
  const title = h("div", { class: "vz-name" });
  dialog.heading.replaceWith(title);
  const pen = iconButton("pen", t("displayName"), () => {
    const input = h("input", { class: "vz-input", maxlength: 60, value: shownName(), placeholder: device()?.ha_name || "", "aria-label": t("displayName"), autocomplete: "off", onblur: () => finish(true), onkeydown: (e) => {
      if (!["Enter", "Escape"].includes(e.key) || e.isComposing) return;
      // Escape verwirft nur die Eingabe, nicht das ganze Fenster
      e.preventDefault();
      e.stopPropagation();
      finish(e.key === "Enter");
      pen.focus();
    } });
    let open = true;
    const finish = (keep) => {
      if (!open) return;
      open = false;
      const name = input.value.trim();
      if (keep) draft.name = name === device()?.ha_name ? "" : name;
      paintTitle();
      paint();
    };
    title.replaceChildren(h("div", { class: "vz-tx" }, input, h("span", { class: "vz-sub" }, t("displayNameText"))));
    input.focus();
    input.select();
  });
  const paintTitle = () => {
    dialog.heading.textContent = shownName();
    dialog.el.setAttribute("aria-label", shownName());
    title.replaceChildren(dialog.heading, pen);
  };
  paintTitle();
  paintPause();
  paint();
}
