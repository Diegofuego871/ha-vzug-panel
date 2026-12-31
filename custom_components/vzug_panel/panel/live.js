// Vorschau der Live-Aktivität. Wer eine Stelle antippt, wählt darunter, was dort steht (Entscheid "live-v2 B").
// Gezeichnet wird, was die Apps aus `live_payload` in notifier.py machen, auch wo sie sich nicht an die Wahl halten.
const V = new URL(import.meta.url).search;
const [{ h, icon, chips, section }, { symbolOf }] = await Promise.all(["ui", "tiles"].map((name) => import(`./${name}.js${V}`)));

// Dieselben Werte wie in settings.py (Test)
export const PLACES = { side: ["end", "percent", "both"], line: ["count", "left", "program", "text"], bar: ["fill", "drain", "none"], back: ["plain", "color"], back_done: ["plain", "color"] };
// Ein erfundener Lauf, Ende zur vollen Stunde
const SHOWN = { end: "14:00", left: "42:14", percent: 64 };

// kind(): Art des Geräts für das Symbol; name(): Name, wie ihn die Meldung trägt
export function livePreview(ctx, draft, { kind, name, set }) {
  const { t } = ctx;
  let [phone, phase, spot] = ["ios", "run", "side"];
  const card = h("div", { class: "vz-wall" });
  const choice = h("div");
  const back = h("div");
  const hint = h("p", { class: "vz-sub vz-why" });
  const note = h("p", { class: "vz-sub vz-livenote", role: "status" });

  function items(place) { return PLACES[place].map((id) => ({ id, label: t(`live_${id}`) })); }
  function pick(place) { return (value) => { set(`live_${place}`)(value); draw(); }; }
  // Läuft und fertig haben je einen eigenen Hintergrund
  const ground = () => (phase === "done" ? "back_done" : "back");
  const title = (place) => t(place === "bar" ? "liveBar" : `${place === "side" ? "liveSide" : "liveLine"}_${phone}`);

  // Eine Stelle der Karte: solange das Programm läuft, antippbar
  const part = (id, label, extra, ...content) => (phase === "done" ? h("div", { class: extra }, ...content) : h("button", {
    type: "button", class: `vz-spot ${extra}`, "data-spot": id, "aria-pressed": String(spot === id), "aria-label": `${title(id)}: ${label}`,
    onclick: () => { spot = id; draw(); choose(); card.querySelector(`[data-spot="${id}"]`).focus({ preventScroll: true }); },
  }, ...content));
  const bar = (percent) => h("div", { class: "vz-livebar vz-livemark" }, percent === null ? null : h("i", { style: `width:${percent}%` }));

  function draw() {
    const { live_side: side, live_line: line, live_bar: fill } = draft;
    const running = phase === "run", ios = phone === "ios";
    const percent = running ? SHOWN.percent : 100;
    const right = running ? { end: t("about", { time: SHOWN.end }), percent: `${percent}%`, both: `${percent}% · ${SHOWN.end}` }[side] : t("finished");
    const text = [t("demoProgram"), running && side !== "end" && line === "count" && `${percent}%`, !running ? t("finished") : line === "left" ? t("liveLeft") : line !== "program" && t("doneAt", { time: SHOWN.end })].filter(Boolean).join(" · ");
    // Zum Countdown zeichnet das iPhone immer einen Balken, ohne Wahl einen, der sich leert. Android füllt ihn immer
    const forced = ios && running && fill === "none" && line === "count";
    const shown = fill === "none" && !forced ? null : ios && (forced || fill === "drain") ? 100 - percent : percent;
    const rail = shown === null && !running ? null : part("bar", t(`live_${fill}`), "vz-railspot", bar(shown));
    const symbol = h("div", { class: "vz-liveicon" }, icon(symbolOf(draft, kind()), ios ? 28 : 20));
    const count = running && line === "count";
    card.replaceChildren(ios
      ? h("div", { class: `vz-ios${draft[`live_${ground()}`] === "color" ? " vz-tinted" : ""}`, style: `--c:${draft.color}` },
        h("div", { class: "vz-iosrow" }, symbol,
          part("line", count ? SHOWN.left : text, "vz-ioslines", h("b", {}, name()), h("span", { class: `vz-livemark${count ? "" : " vz-long"}` }, count ? SHOWN.left : text)),
          part("side", right, "vz-iosside", h("span", { class: "vz-livemark" }, right))),
        rail)
      : h("div", { class: "vz-android", style: `--c:${draft.color}` }, symbol,
        h("div", {}, part("line", count ? SHOWN.left : "–", "vz-head2", h("span", { class: "vz-livemark" }, h("b", {}, name()), count ? ` · ${SHOWN.left}` : "")),
          rail, part("side", text, "vz-androidtext", h("span", { class: "vz-livemark" }, text)))));
    if (shown === null && rail) rail.classList.add("vz-livegone");
    // Nur das iPhone kennt ihn, und was gleich verschwindet, braucht keinen
    back.hidden = !ios || (!running && draft.live_keep === "0");
    hint.textContent = t(running ? "liveTap" : "liveTapDone");
    const said = !running ? draft.live_keep === "0" && "liveNoteGone" : forced ? "liveNoteBar" : line === "left" && ios ? "liveNoteLeft" : !ios && fill === "drain" ? "liveNoteDrain" : !ios && line !== "count" && !(line === "text" && side === "end") && "liveNoteChip";
    note.hidden = !said;
    note.textContent = said ? t(said) : "";
  }
  function choose() {
    choice.hidden = phase === "done";
    const place = ground();
    back.replaceChildren(section(t(`live_${place}`), chips({ label: t(`live_${place}`), value: draft[`live_${place}`], items: items(place), onChange: pick(place) })));
    choice.replaceChildren(section(title(spot), chips({ label: title(spot), value: draft[`live_${spot}`], items: items(spot), onChange: pick(spot) })));
  }
  const flip = (label, ids, value, onChange) => chips({ label, value, items: ids.map((id) => ({ id, label: t(`liveView_${id}`) })), onChange: (id) => { onChange(id); draw(); choose(); } });
  draw();
  choose();
  const el = h("div", { class: "vz-live" },
    section(t("preview"), hint, h("div", { class: "vz-liveflips" }, flip(t("livePhone"), ["ios", "android"], phone, (id) => { phone = id; }), flip(t("liveMoment"), ["run", "done"], phase, (id) => { phase = id; })), card, note),
    h("div", {}, choice, back));
  return { el, draw };
}
