// Einstellungen einer Maschine: links Vorschau, rechts vier Reiter (Entscheid "Einstellungen A").
const V = new URL(import.meta.url).search;
const [{ h, icon, button, toggleRow, chips, picker, stepper, section, tabs, openDialog, confirm, toast, phoneItems, visitPicker }, { createTile }, { routineList }] = await Promise.all(["ui", "tiles", "routines"].map((name) => import(`./${name}.js${V}`)));

const COLORS = ["#0d9488", "#2563eb", "#9333ea", "#db2777", "#d97706", "#64748b"];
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
  const phones = phoneItems(choices.notify);
  const preview = createTile(ctx, { preview: true });
  const kind = () => (draft.kind === "auto" ? device().guess : draft.kind);

  // Vorschau: im Ruhezustand ein erfundener Lauf, sonst sähe man von Animation, Farbe und Ende nichts
  const demo = () => {
    const live = device();
    if (!live || live.phase !== "idle") return live;
    const at = (minutes) => new Date(Date.now() + minutes * 60000).toISOString();
    return { ...live, tracked: true, reachable: true, phase: "running", program: t("demoProgram"), start: at(-75), end: at(42), energy: live.energy || "0.5", water: live.water || "46", status: null };
  };
  const paint = () => {
    const shown = demo();
    if (shown) preview.update(shown, draft, kind());
  };
  const set = (key) => (value) => { draft[key] = value; paint(); };
  const row = (key, iconName, extra, color) => toggleRow({ iconName, color, extra, title: t(`${key}Title`), text: t(`${key}Text`), value: draft[key], onChange: set(key), key });
  const time = (key) => h("input", { type: "time", class: "vz-input", required: true, "aria-label": t(key), value: draft[key], onchange: (e) => { if (e.target.value) set(key)(e.target.value.slice(0, 5)); else e.target.value = draft[key]; } });

  const panes = {
    look: () => [
      row("animation", "sync"), row("show_end", "clock"), row("show_usage", "leaf", null, "#2e9e4f"),
      section(t("color"), h("div", { class: "vz-chips", role: "radiogroup", "aria-label": t("color") }, [...new Set([...COLORS, draft.color])].map((color, i) => h("button", {
        type: "button", role: "radio", class: "vz-swatch", style: `--s:${color}`, "aria-checked": String(color === draft.color), "aria-label": `${t("color")} ${i + 1}`, "data-id": color,
        onclick: (e) => { e.currentTarget.parentNode.querySelectorAll("button").forEach((el) => el.setAttribute("aria-checked", String(el === e.currentTarget))); set("color")(color); },
      })))),
      section(t("kind"), chips({ label: t("kind"), value: draft.kind, onChange: set("kind"), items: [{ id: "auto", label: t("kindAuto", { kind: t(`kind_${device().guess}`) }) }, ...KINDS.map((id) => ({ id, label: t(`kind_${id}`), iconName: id }))] })),
    ],
    // Routinen speichern sofort und unabhängig vom Entwurf
    routines: () => {
      const list = routineList(ctx, deviceId);
      leave = list.stop;
      return [h("p", { class: "vz-sub vz-lead" }, t("routinesLead")), list.el, h("div", { class: "vz-actions" }, button(t("newRoutine"), { iconName: "plus", onclick: list.add }))];
    },
    push: () => {
      const test = button(t("testPush"), { iconName: "play", onclick: () => ctx.busy(test, async () => { await ctx.call("test_push", { device_id: deviceId, options: draft }); toast(root, t("testSent")); }) });
      // Für diese Telefone entscheidet eine Routine (gleiche Regel wie in routines.py)
      const decided = [...new Set(ctx.data().routines.filter((r) => r.device_id === deviceId && r.enabled && r.event === "done").flatMap((r) => r.steps.filter((s) => s.type === "push").flatMap((s) => s.targets)))];
      const targets = h("div", {}, section(t("recipients"), picker(t, { label: t("recipients"), multi: true, items: phones, value: draft.recipients, onChange: set("recipients") })), decided.length ? h("p", { class: "vz-sub vz-lead" }, t("routineDecides", { names: decided.map((id) => phones.find((p) => p.id === id)?.name || id).join(", ") })) : null,
        h("div", { class: "vz-actions" }, test),
        row("remind", "repeat", h("div", {}, stepper(t, { label: t("remindTitle"), value: draft.remind_minutes, min: 5, max: 240, step: 5, unit: t("minutes"), onChange: set("remind_minutes") }),
          visitPicker(t, choices.visits, draft.remind_unless, set("remind_unless"))), "#d97706"),
        row("quiet", "moon", h("div", { class: "vz-times" }, time("quiet_from"), h("span", {}, "–"), time("quiet_to")), "#6366f1"));
      return [row("push", "bell", targets, "#2563eb")];
    },
    live: () => [row("live", "cell", h("div", {},
      section(t("phones"), picker(t, { label: t("phones"), multi: true, items: phones.filter((p) => p.iconName === "phone"), value: draft.live_recipients, onChange: set("live_recipients") })),
      section(t("liveStyle"), chips({ label: t("liveStyle"), value: draft.live_style, onChange: set("live_style"), items: ["bar", "time"].map((id) => ({ id, label: t(`live_${id}`) })) })),
      section(t("liveKeep"), chips({ label: t("liveKeep"), value: draft.live_keep, onChange: set("live_keep"), items: ["0", "10", "ack"].map((id) => ({ id, label: t(`keep_${id}`) })) })),
      h("p", { class: "vz-sub vz-lead" }, t("liveNeeds"))))],
  };

  const pane = h("div", { class: "vz-pane" });
  let leave = () => {};
  const show = (id) => { leave(); leave = () => {}; pane.replaceChildren(...panes[id]()); dialog && (dialog.content.scrollTop = 0); };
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
      await ctx.call("save_device", { device_id: deviceId, options: draft });
      dialog.close();
      toast(root, t("saved"));
    }),
  });
  const clock = setInterval(paint, 10000);
  dialog = openDialog(root, t, {
    title: device().name,
    body: h("div", { class: "vz-two" }, h("div", { class: "vz-prev" }, preview.el, h("p", { class: "vz-sub" }, t("preview"))),
      h("div", { class: "vz-tx" }, tabs([["look", "palette"], ["routines", "flow"], ["push", "bell"], ["live", "cell"]].map(([id, iconName]) => ({ id, iconName, label: t(`tab_${id}`) })), "look", show), pane)),
    footer: [pause, button(t("cancel"), { iconName: "close", onclick: () => dialog.ask() }), save],
    canClose: async () => JSON.stringify(draft) === original || confirm(root, t, { title: t("discardTitle"), text: t("discardText"), ok: t("discard") }),
    onClose: () => { clearInterval(clock); leave(); },
  });
  paintPause();
  paint();
}
