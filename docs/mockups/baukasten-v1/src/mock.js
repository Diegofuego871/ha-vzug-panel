// Der Schritt "Pushmeldung" einer Routine mit den echten Bausteinen des Panels, dazu das neue Popup "Inhalt der Meldung" in drei Varianten
const [{ STYLES }, { ICONS }, ui, tiles, { sorter }] = await Promise.all(["styles", "icons", "ui", "tiles", "order"].map((n) => __mod(n)));
ICONS.enter = "M19,7V11H5.83L9.41,7.41L8,6L2,12L8,18L9.41,16.58L5.83,13H21V7H19Z"; ICONS.text = "M18.5,4L19.66,8.35L18.7,8.61C18.25,7.74 17.79,6.87 17.26,6.43C16.73,6 16.11,6 15.5,6H13V16.5C13,17 13,17.5 13.33,17.75C13.67,18 14.33,18 15,18V19H9V18C9.67,18 10.33,18 10.67,17.75C11,17.5 11,17 11,16.5V6H8.5C7.89,6 7.27,6 6.74,6.43C6.21,6.87 5.75,7.74 5.3,8.61L4.34,8.35L5.5,4H18.5Z";
const { h, icon, button, iconButton, badge, toggle, toggleRow, chips, picker, section, tabs, openDialog } = ui;
const q = new URLSearchParams(location.search + location.hash.replace("#", "&"));
const dark = q.has("dark") || (!q.has("light") && matchMedia("(prefers-color-scheme: dark)").matches);
document.documentElement.classList.toggle("dark", dark);
customElements.define("vz-mock", class extends HTMLElement {});
const root = document.body.appendChild(document.createElement("vz-mock")).attachShadow({ mode: "open" });
const css = document.createElement("style");
css.textContent = `${STYLES}
.b-top { padding: 0 22px 10px; } .b-top .vz-note { max-width: none; margin: 0; background: color-mix(in srgb, var(--vz-text) 9%, var(--vz-card)); } .b-top .vz-tx { flex: 1; min-width: 0; } .b-top .vz-tx > span { white-space: pre-line; line-height: 1.4; } .b-top small { color: var(--vz-muted); font-size: 12.5px; flex: none; }
.b-card .vz-note { max-width: none; margin: 0 0 10px; } .b-card .vz-tx > span { white-space: pre-line; line-height: 1.4; }
.b-edit { min-height: 116px; padding: 12px 14px; border: 1px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 14px; background: var(--vz-card); font-size: 16px; line-height: 2.05; white-space: pre-wrap; overflow-wrap: anywhere; outline: none; -webkit-user-select: text; user-select: text; }
.b-edit:focus { border-color: var(--vz-accent); box-shadow: 0 0 0 1px var(--vz-accent); }
.b-tok { display: inline-flex; align-items: center; gap: 5px; margin: 0 1px; padding: 0 10px 0 8px; height: 30px; line-height: 30px; vertical-align: middle; border-radius: 10px; background: color-mix(in srgb, var(--k) 20%, var(--vz-card)); color: color-mix(in srgb, var(--k) 62%, var(--vz-text)); font-weight: 600; font-size: 14.5px; cursor: pointer; white-space: nowrap; -webkit-user-select: none; user-select: none; }
.b-tok.b-on { box-shadow: 0 0 0 2px var(--k); } .b-tok.b-gone { opacity: .55; text-decoration: line-through; }
.b-pal { display: grid; gap: 12px; } .b-pal > div > small { display: block; margin: 0 0 6px 2px; color: var(--vz-muted); font-size: 13px; }
.b-pal .vz-chip { border-color: color-mix(in srgb, var(--k) 40%, var(--vz-line)); } .b-pal .vz-chip svg { color: color-mix(in srgb, var(--k) 75%, var(--vz-text)); }
.b-opt { margin-top: 10px; padding: 12px; border-radius: 14px; background: color-mix(in srgb, var(--k) 10%, var(--vz-card)); } .b-opt > div:first-child { display: flex; align-items: center; gap: 10px; } .b-opt > div:first-child > .vz-tx { flex: 1; } .b-opt .vz-chips { margin-top: 10px; }
.b-row { flex-wrap: wrap; } .b-row > .vz-input { flex: 1; min-width: 0; width: auto; } .b-row > .vz-chips { flex-basis: 100%; padding: 2px 0 6px 38px; } .b-row .vz-badge { width: 36px; height: 36px; }
.b-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 0 22px 10px; padding: 8px 12px; border: 1px dashed var(--vz-muted); border-radius: 14px; font-size: 13px; color: var(--vz-muted); } .b-bar .vz-chip { min-height: 44px; font-size: 14px; }
.b-sec { margin-top: 20px; } .b-sec:first-child { margin-top: 4px; } .b-sec > .vz-sub { margin: 0 0 8px; }
@media (max-width: 760px) { .b-top { padding: 0 16px 10px; } .b-bar { margin: 0 14px 10px; } .b-row > .vz-chips { padding-left: 0; } }`;
root.append(css);
const local = tiles.localContext(() => ({ language: "de-CH", locale: { language: "de", time_format: "24" } }));
const t = local.t;
const LOOK = { color: "#0d9488", symbol: "wash" };

// Erfundene Werte
const OTHERS = [{ id: "t", name: "Tumbler", line: "Tumbler: noch 0:23 Std. (20:35)" }, { id: "g", name: "Geschirrspüler", line: "Geschirrspüler: noch 1:05 Std. (21:17)" }];
const B = {
  done: ["Fertig-Satz", "check", "#0d9488", "Die Wäsche ist fertig."], name: ["Gerät", "wash", "#0d9488", "Waschmaschine"], program: ["Programm", "tune", "#0d9488", "40°C Buntwäsche"],
  duration: ["Dauer", "timer", "#6366f1", "1:52 Std."], time: ["Uhrzeit des Endes", "clock", "#6366f1", "20:12 Uhr"], since: ["Fertig seit", "history", "#6366f1", "15 Min."],
  energy: ["Strom", "bolt", "#d97706", "0,6 kWh"], water: ["Wasser", "water", "#2563eb", "89 l"], others: ["Restlaufzeit anderer Geräte", "sync", "#a855f7", null],
};
const GROUPS = [["Gerät", ["done", "name", "program"]], ["Zeit", ["duration", "time", "since"]], ["Verbrauch", ["energy", "water"]], ["Andere Geräte", ["others"]]];
const k = (key, x = {}) => ({ key, ...x }), all = () => ["*"];
const AUTO = () => [k("done"), " ", k("program"), ", ", k("energy"), ", ", k("water"), ".\n", k("others", { devices: all() })];
let parts = q.has("demo") ? ["Bitte ausräumen! ", k("program"), " lief ", k("duration"), " und brauchte ", k("energy"), ".\n", k("others", { devices: all() })] : AUTO();
let own = q.has("demo"), missing = false, variant = q.get("v") || "a";
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const value = (p) => (p.key === "others" ? (missing ? "" : OTHERS.filter((o) => p.devices.includes("*") || p.devices.includes(o.id)).map((o) => o.line).join("\n")) : missing && ["program", "duration", "since"].includes(p.key) ? "" : B[p.key][3]);
// Was fehlt, fällt weg, samt übrigem Komma, doppeltem Abstand und leerer Zeile
const say = (list) => list.map((p) => (typeof p === "string" ? p : value(p) || "\0")).join("").split("\n").map((line) => line.replace(/\0\s*[,;]\s*/g, "\0").replace(/[,;]\s*\0/g, "").replace(/\0/g, "").replace(/[ \u00a0]+/g, " ").replace(/ +([.,;:!?])/g, "$1").replace(/([.!?])\.(?!\.)/g, "$1").trim()).filter((line) => /[^\s.,;:]/.test(line)).join("\n");
const note = (small) => {
  const said = h("span");
  const el = h("div", { class: "vz-note", role: "status", "aria-label": "Vorschau" }, h("span", { class: "vz-noteicon", style: `--c:${LOOK.color}` }, icon("wash", 22)), h("div", { class: "vz-tx" }, h("b", {}, "Waschmaschine"), said), small && h("small", {}, "jetzt"));
  return { el, show: (list) => { said.textContent = say(list) || "Ohne Inhalt: es gilt die Automatik"; } };
};
const badgeOf = (key) => badge(B[key][1], B[key][2]);
const devicesPart = (p, changed) => chips({ label: "Welche Geräte", multi: true, value: p.devices.includes("*") ? OTHERS.map((o) => o.id) : p.devices, items: OTHERS.map((o) => ({ id: o.id, label: o.name })), onChange: (v) => { p.devices = v.length === OTHERS.length ? all() : v; changed(); } });

function openContent(done) {
  let draft = structuredClone(parts), dialog;
  const preview = note(true);
  const body = h("div");
  const reset = button("Automatik", { iconName: "sync", extra: "vz-left", onclick: () => { draft = AUTO(); draw(); } });
  const changed = () => { preview.show(draft); reset.disabled = same(draft, AUTO()); };
  const palette = (add, extra = []) => h("div", { class: "b-pal" }, GROUPS.map(([name, keys]) => h("div", {}, h("small", {}, name), h("div", { class: "vz-chips" }, keys.map((key) => h("button", { type: "button", class: "vz-chip", "data-add": key, style: `--k:${B[key][2]}`, onpointerdown: (e) => e.preventDefault(), onmousedown: (e) => e.preventDefault(), onclick: () => add(key) }, icon("plus", 16), h("span", {}, B[key][0])))))), extra);

  const VARIANTS = {
    // A: ein Textfeld, Bausteine stehen mitten im Text
    a: () => {
      const options = h("div");
      const token = (p) => h("span", { class: "b-tok", contenteditable: "false", "data-k": p.key, "data-d": p.devices?.join() || "", style: `--k:${B[p.key][2]}` }, icon(B[p.key][1], 16), h("span", {}, B[p.key][0]));
      const field = h("div", { class: "b-edit", contenteditable: "true", role: "textbox", "aria-multiline": "true", "aria-label": "Text der Meldung", spellcheck: "true" });
      const read = () => {
        const out = []; const put = (s) => { if (typeof out.at(-1) === "string") out[out.length - 1] += s; else out.push(s); };
        const walk = (node) => { for (const n of node.childNodes) {
          if (n.nodeType === 3) put(n.data.replace(/\u00a0/g, " ")); else if (n.nodeName === "BR") { if (n.nextSibling || n.parentNode !== field) put("\n"); }
          else if (n.dataset?.k) out.push(k(n.dataset.k, n.dataset.d ? { devices: n.dataset.d.split(",") } : {})); else { if (n.nodeName === "DIV" && out.length) put("\n"); walk(n); }
        } };
        walk(field); return out.filter((p) => p !== "");
      };
      const store = () => { draft = read(); changed(); };
      const choose = (el) => {
        field.querySelectorAll(".b-on").forEach((x) => x.classList.remove("b-on")); options.replaceChildren(); if (!el) return;
        el.classList.add("b-on"); const key = el.dataset.k, p = { devices: el.dataset.d.split(",") };
        options.append(h("div", { class: "b-opt", style: `--k:${B[key][2]}` }, h("div", {}, badgeOf(key), h("div", { class: "vz-tx" }, h("b", {}, B[key][0]), h("span", { class: "vz-sub" }, key === "others" ? "Läuft keines, fällt die Zeile weg" : `Zum Beispiel ${B[key][3]}`)), iconButton("trash", "Baustein entfernen", () => { el.remove(); choose(null); store(); }, { danger: true })), key === "others" && devicesPart(p, () => { el.dataset.d = p.devices.join(); store(); })));
      };
      field.append(...draft.map((p) => (typeof p === "string" ? document.createTextNode(p) : token(p))));
      field.addEventListener("input", () => { choose(null); store(); });
      field.addEventListener("click", (e) => choose(e.target.closest?.(".b-tok")));
            field.addEventListener("paste", (e) => { e.preventDefault(); document.execCommand("insertText", false, e.clipboardData.getData("text/plain")); });
      // Wo der Cursor zuletzt stand: im Shadow DOM kennt ihn Safari nur über getComposedRanges. Der Baustein landet dort, sonst am Ende
      const spot = () => {
        const sel = root.getSelection?.() || getSelection(); let r = null;
        try { r = sel.getComposedRanges ? sel.getComposedRanges({ shadowRoots: [root] })[0] : null; } catch { try { [r] = sel.getComposedRanges(root); } catch { /* älterer Browser */ } }
        r ||= sel.rangeCount ? sel.getRangeAt(0) : null;
        return r && field.contains(r.startContainer) ? [r.startContainer, r.startOffset] : null;
      };
      let last = null;
      const keep = () => { last = spot() || last; };
      for (const type of ["keyup", "pointerup", "input", "click"]) field.addEventListener(type, () => { keep(); setTimeout(keep); });
      const add = (key) => {
        const at = (root.activeElement === field && spot()) || last; const el = token(k(key, key === "others" ? { devices: all() } : {}));
        const range = document.createRange();
        if (at && field.contains(at[0])) range.setStart(...at); else { range.selectNodeContents(field); range.collapse(false); }
        const gap = document.createTextNode(" "); range.insertNode(gap); range.insertNode(el);
        const before = el.previousSibling; if (before && !/[\s(]$/.test(before.data ?? (before.nodeName === "BR" ? " " : "x"))) el.before(" ");
        const sel = root.getSelection?.() || getSelection(); last = [gap, 1];
        if (root.activeElement === field) sel.setBaseAndExtent(gap, 1, gap, 1);
        choose(null); store();
      };
      return [h("div", { class: "b-sec" }, h("div", { class: "vz-label" }, "Text der Meldung"), h("p", { class: "vz-sub" }, "Frei schreiben. Ein Baustein landet am Cursor, antippen zeigt seine Optionen."), field, options), h("div", { class: "b-sec" }, h("div", { class: "vz-label" }, "Bausteine"), palette(add))];
    },
    // B: eine Liste, jeder Text und jeder Baustein ist eine Zeile
    b: () => {
      const list = h("div", { class: "vz-details" });
      const items = new Map();
      const store = () => { draft = [...list.children].map((el) => items.get(el)).filter(Boolean).flatMap((p, i) => [i ? (p.key === "others" ? "\n" : " ") : "", p.text ?? p]).filter((p) => p !== ""); changed(); };
      let sort; const sorting = () => (sort ??= sorter(dialog.content, store));
      const line = (p) => {
        const isText = p.text !== undefined; const name = isText ? "Eigener Text" : B[p.key][0];
        const el = h("div", { class: "vz-detail b-row", "data-id": p.key || "text" }, h("button", { type: "button", class: "vz-grip", "aria-label": `${name} verschieben`, onpointerdown: (e) => sorting().grab(e, el), onkeydown: (e) => sorting().key(e, el) }, icon("drag", 22)),
          isText ? h("input", { class: "vz-input", value: p.text, "aria-label": name, placeholder: "Eigener Text", oninput: (e) => { p.text = e.target.value; store(); } }) : [badgeOf(p.key), h("div", { class: "vz-tx" }, h("b", {}, name), h("span", { class: "vz-sub" }, p.key === "others" ? "Läuft keines, fällt die Zeile weg" : B[p.key][3]))],
          iconButton("trash", `${name} entfernen`, () => { el.remove(); store(); }, { danger: true }), p.key === "others" && devicesPart(p, store));
        items.set(el, p); return el;
      };
      list.append(...draft.map((p) => (typeof p === "string" ? (/[^\s,.]/.test(p) ? line({ text: p.trim() }) : null) : line(p))).filter(Boolean));
      const add = (p) => { const el = line(p); list.append(el); store(); el.scrollIntoView({ block: "nearest", behavior: "smooth" }); if (p.text !== undefined) el.querySelector("input").focus(); };
      return [h("div", { class: "b-sec" }, h("div", { class: "vz-label" }, "Inhalt"), h("p", { class: "vz-sub" }, "Von oben nach unten gelesen. Ziehen ändert die Reihenfolge."), list), h("div", { class: "b-sec" }, h("div", { class: "vz-label" }, "Hinzufügen"), palette((key) => add(k(key, key === "others" ? { devices: all() } : {})), h("div", {}, h("div", { class: "vz-chips" }, button("Eigener Text", { iconName: "text", onclick: () => add({ text: "" }) })))))];
    },
    // C: wie heute im Reiter "Meldungen", dazu ein eigener Satz am Anfang
    c: () => {
      const keys = ["program", "duration", "time", "energy", "water"]; const used = draft.filter((p) => p.key).map((p) => p.key);
      const lead = h("input", { class: "vz-input", placeholder: "Automatisch: Die Wäsche ist fertig.", value: used.includes("done") ? "" : (typeof draft[0] === "string" ? draft[0].trim() : ""), oninput: () => store() });
      const other = { devices: draft.find((p) => p.key === "others")?.devices || all() }; let with_ = used.includes("others");
      const list = h("div", { class: "vz-details" });
      const store = () => {
        const on = [...list.children].filter((el) => !el.classList.contains("vz-off")).map((el) => k(el.dataset.id));
        draft = [lead.value ? lead.value : k("done"), on.length ? " " : "", ...on.flatMap((p, i) => (i ? [", ", p] : [p])), on.length ? "." : "", ...(with_ ? ["\n", k("others", other)] : [])].filter((p) => p !== ""); changed();
      };
      let sort; const sorting = () => (sort ??= sorter(dialog.content, store));
      list.append(...[...new Set([...used.filter((x) => keys.includes(x)), ...keys])].map((id) => { const on = used.includes(id); const el = h("div", { class: `vz-detail${on ? "" : " vz-off"}`, "data-id": id }, h("button", { type: "button", class: "vz-grip", "aria-label": `${B[id][0]} verschieben`, onpointerdown: (e) => sorting().grab(e, el), onkeydown: (e) => sorting().key(e, el) }, icon("drag", 22)), h("div", { class: "vz-tx" }, h("b", {}, B[id][0]), h("span", { class: "vz-sub" }, B[id][3])), toggle(B[id][0], on, (v) => { el.classList.toggle("vz-off", !v); store(); })); return el; }));
      queueMicrotask(store);
      return [h("div", { class: "b-sec" }, h("div", { class: "vz-label" }, "Eigener Text am Anfang"), lead), h("div", { class: "b-sec" }, h("div", { class: "vz-label" }, "Danach"), list), h("div", { class: "b-sec" }, toggleRow({ iconName: "sync", color: "#a855f7", title: "Restlaufzeit anderer Geräte", text: "Läuft keines, fällt die Zeile weg", value: with_, key: "others", onChange: (v) => { with_ = v; store(); }, extra: devicesPart(other, () => store()) }))];
    },
  };
  const draw = () => { body.replaceChildren(...VARIANTS[variant]()); changed(); };
  const bar = q.has("shot") ? null : h("div", { class: "b-bar" }, h("span", {}, "Nur im Mockup:"), chips({ label: "Variante", value: variant, items: ["a", "b", "c"].map((id) => ({ id, label: id.toUpperCase() })), onChange: (v) => { variant = v; draw(); } }), chips({ label: "Werte", multi: true, value: missing ? ["x"] : [], items: [{ id: "x", label: "Ohne Werte" }], onChange: (v) => { missing = v.length > 0; changed(); } }));
  draw();
  dialog = openDialog(root, t, {
    title: "Inhalt der Meldung", look: { ...LOOK, where: "Pushmeldung · Waschmaschine Ende" }, bar: h("div", {}, bar, h("div", { class: "b-top" }, preview.el)), body,
    footer: [reset, button("Abbrechen", { iconName: "close", onclick: () => dialog.close() }), button("Übernehmen", { iconName: "check", primary: true, onclick: () => { own = !same(draft, AUTO()) && !!say(draft); parts = own ? draft : AUTO(); dialog.close(); done(); } })],
  });
  window.__say = () => say(draft);
}

const now = note();
const how = h("p", { class: "vz-sub", style: "margin:0 0 8px" });
const paint = () => { now.show(parts); how.textContent = own ? "Eigener Inhalt, nur für diesen Schritt" : "Automatisch, wie im Reiter \"Meldungen\" eingestellt"; };
paint();
const phones = [{ id: "g", name: "Familie", iconName: "bell" }, { id: "b", name: "Ben", iconName: "phone" }, { id: "a", name: "Anna", iconName: "phone" }];
const step = h("div", { class: "vz-step vz-open", style: "border-color:#2563eb" },
  h("div", { style: "display:flex;align-items:center;gap:12px;width:100%" }, icon("drag", 22), badge("bell", "#2563eb"), h("div", { class: "vz-tx" }, h("b", {}, "Pushmeldung"), h("span", { class: "vz-sub" }, "Familie"))),
  h("div", { class: "vz-form", style: "width:100%" }, section("Empfänger", picker(t, { label: "Empfänger", multi: true, items: phones, value: ["g"], onChange: () => {} })),
    h("div", { class: "b-sec b-card" }, h("div", { class: "vz-label" }, "Inhalt"), how, now.el, button("Inhalt bearbeiten", { iconName: "pen", "data-key": "content", onclick: () => openContent(paint) })),
    toggleRow({ iconName: "clock", color: "#6366f1", title: t("hoursTitle"), text: t("hoursText"), value: false, onChange: () => {} }),
    h("div", { class: "vz-actions" }, button("Fertig", { iconName: "check" }))));
step.style.flexWrap = "wrap";
openDialog(root, t, { title: "Waschmaschine Ende", look: { ...LOOK, where: "Routine · Waschmaschine" }, body: h("div", { class: "vz-flow" }, step), footer: [button("Ablauf testen", { iconName: "play", extra: "vz-left" }), button("Abbrechen", { iconName: "close" }), button("Speichern", { iconName: "check", primary: true })], canClose: async () => false });
root.activeElement?.blur();
if (q.has("open")) { openContent(paint); root.activeElement?.blur(); }
window.__root = root; document.body.dataset.ready = "1";
