// Inhalt einer Pushmeldung in Routinen: eigener Text und Bausteine in einem Textfeld, mit Vorschau (Entscheid "Baukasten A").
const V = new URL(import.meta.url).search;
const [{ h, icon, button, iconButton, badge, section, openDialog, confirm, toast }, { lookOf, timeText }] = await Promise.all(["ui", "tiles"].map((name) => import(`./${name}.js${V}`)));

// Dieselben in PIECES in content.py (Test)
const PIECES = ["sentence", "name", "program", "duration", "time", "since", "left", "energy", "water", "others"];
const LOOKS = {
  sentence: ["check", "#0d9488"], name: ["washing-machine", "#0d9488"], program: ["tune", "#0d9488"], duration: ["timer", "#6366f1"], time: ["clock", "#6366f1"], since: ["history", "#6366f1"], left: ["timer", "#6366f1"],
  energy: ["bolt", "#d97706"], water: ["water", "#2563eb"], others: ["sync", "#a855f7"],
};
const GROUPS = [["pieceDevice", ["sentence", "name", "program"]], ["pieceTime", ["duration", "time", "since", "left"]], ["pieceUsage", ["energy", "water"]], ["pieceOthers", ["others"]]];
const ALL = "*";
const MAX_TEXT = 500;
const running = (event) => event === "start" || event === "soon";
const labelOf = (t, key, event) => t(key === "sentence" && event !== "done" ? "detail_standard" : `detail_${key}`);

// Setzt die Werte ein. Was fehlt, fällt weg, mit seinem Komma und dem doppelten Abstand. Rechnet gleich wie compose() in content.py (Test)
const RULES = [
  [/\( *\0 *\)/g, "\0"], [/\0(?: *[,;]? *\0)+/g, "\0"], [/[,;] *\0 *([,;])/g, "$1"], [/\0 *[,;] */g, "\0"], [/[,;] *\0 *(?=[.!?]|$)/g, "\0"], [/([.!?]\x01?) *\0 *\.(?!\.)/g, "$1"],
  [/^ *\0 *| *\0 *$| *\0 *(?=[.,;:!?)])/g, ""], [/ *\0 */g, " "], [/\.\x01\.(?!\.)/g, "."], [/\x01/g, ""],
];
export function compose(content, value) {
  const raw = content.map((piece) => { if (typeof piece === "string") return piece.replace(/[\0\x01]/g, ""); const found = value(piece); return found ? `${found}\x01` : "\0"; }).join("");
  return raw.split("\n").flatMap((line) => {
    const said = RULES.reduce((text, [pattern, by]) => text.replace(pattern, by), line);
    return line.includes("\0") && !/[^\s.,;:!?]/.test(said) ? [] : [said.trimEnd()];
  }).join("\n").trim();
}

// Setzt den Baustein "moved" an die Stelle { here }, neu oder verschoben, mit line auf eine neue Zeile. Komma und Abstand gehen mit.
// Zum Rechnen ist jeder Baustein ein Zeichen: \ue0fe der gezogene, \ue0ff das Ziel, die anderen ab \ue000
export function move(items, moved) {
  const pieces = [];
  let text = items.map((item) => {
    if (typeof item === "string") return item.replace(/[\ue000-\ue0ff]/g, "");
    if (item.here) return item.line ? "\n\ue0ff" : "\ue0ff";
    return item === moved ? "\ue0fe" : String.fromCharCode(0xdfff + pieces.push(item));
  }).join("");
  if (/\ue0fe[ ,;]*\ue0ff|\ue0ff[ ,;]*\ue0fe/.test(text)) text = text.replace("\ue0ff", "");
  else {
    // Herausnehmen. Bei den ersten drei war er Teil einer Aufzählung
    const rules = [
      [/[,;] *\ue0fe *(?=[,;])/, ""], [/[,;] *\ue0fe *(?=[.!?\n]|$)/, ""], [/(^|\n|[\ue000-\ue0fd] *)\ue0fe *[,;] */, "$1"],
      [/(^|\n) *\ue0fe *[.,;:!?]* *(?=\n|$)/, ""], [/ *\ue0fe *(?=[.,;:!?)\n]|$)/, ""], [/\ue0fe */, ""],
    ];
    const rule = rules.findIndex(([pattern]) => pattern.test(text));
    const listed = rule >= 0 && rule < 3;
    if (rule >= 0) text = text.replace(...rules[rule]);
    // Einsetzen
    const [before, after] = text.split("\ue0ff").map((part, i) => (i ? part.replace(/^ +/, "") : part.replace(/ +$/, "")));
    const [left, right] = [/[\ue000-\ue0fd]$/.test(before), /^[\ue000-\ue0fd]/.test(after)];
    const between = (/[,;]$/.test(before) && right) || /^[\ue000-\ue0fd] *[,;]/.test(after) || (left && /^[,;]/.test(after));
    const comma = listed || between ? (right ? "after" : left && !["sentence", "others"].includes(pieces[before.charCodeAt(before.length - 1) - 0xe000].key) ? "before" : "") : "";
    text = `${before}${comma === "before" ? ", " : !before || /[\n(]$/.test(before) ? "" : " "}\ue0fe${comma === "after" ? ", " : !after || /^[.,;:!?)\n]/.test(after) ? "" : " "}${after}`;
  }
  return text.split(/([\ue000-\ue0fe])/).filter(Boolean).map((part) => (part === "\ue0fe" ? moved : /^[\ue000-\ue0fd]$/.test(part) ? pieces[part.charCodeAt(0) - 0xe000] : part));
}

// Kurzfassung für Zusammenfassung und Ablauf: Bausteine in Klammern statt erfundener Werte
export const contentText = (t, content, event) => `"${content.map((piece) => (typeof piece === "string" ? piece.replace(/\s+/g, " ") : `[${labelOf(t, piece.key, event)}]`)).join("").trim()}"`;

const span = (t, minutes) => (minutes < 60 ? `${minutes} ${t("minutes")}` : `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")} ${t("hours")}`);
const inMinutes = (minutes) => new Date(Date.now() + minutes * 60000).toISOString();

// Beispielwerte: was das Gerät zuletzt meldete, sonst erfunden. null heisst: liefert dieses Gerät oder dieses Ereignis nicht
export function samples(ctx, device, kind, { event = "done", minutes = 10 } = {}) {
  const { t } = ctx;
  const water = device?.water || (kind === "dry" ? null : "46");
  const left = event === "soon" ? minutes : 112;
  const runs = running(event);
  return {
    sentence: t(event === "done" ? `done_${kind}` : `flowSay_${event}`, { count: minutes }), name: device?.name || t("machine"), program: device?.last_program || device?.program || t("demoProgram"),
    duration: runs ? null : span(t, 112), time: t("clockTime", { time: timeText(ctx, inMinutes(runs ? left : 0)) }), since: runs ? null : span(t, 15), left: runs ? span(t, left) : null,
    energy: runs ? null : `${ctx.number(device?.energy || "0.5")} kWh`, water: runs || !water ? null : `${ctx.number(water)} l`,
  };
}

// Was die Meldung ohne eigenen Inhalt sagt, als Bausteine
function automatic({ event, type }, options) {
  const sentence = { key: "sentence" };
  if (event !== "done" || type === "remind") return [sentence];
  const details = options?.push_details || [];
  const devices = options?.others ? (options.others_all ? [ALL] : options.others_devices) : [];
  return [sentence, ...details.flatMap((key, i) => [i ? ", " : " ", { key }]), ...(details.length ? ["."] : []), ...(devices.length ? ["\n", { key: "others", devices }] : [])];
}

// Benachbarte Texte zusammen, ohne Leerraum am Rand: nur so ist derselbe Inhalt auch gleich
function tidy(content) {
  const out = [];
  for (const piece of content) {
    if (typeof piece === "string" && typeof out.at(-1) === "string") out[out.length - 1] += piece;
    else if (piece !== "") out.push(piece);
  }
  if (typeof out[0] === "string") out[0] = out[0].trimStart();
  if (typeof out.at(-1) === "string") out[out.length - 1] = out.at(-1).trimEnd();
  return out.filter((piece) => piece !== "");
}
const same = (a, b) => JSON.stringify(tidy(a)) === JSON.stringify(tidy(b));

// about(): { event, minutes, type, device } zum Zeitpunkt des Zeichnens
function preview(ctx, about) {
  const { t } = ctx;
  const said = h("span");
  const symbol = h("span", { class: "vz-noteicon" });
  const name = h("b");
  const valueOf = (piece) => {
    const { device, ...rest } = about();
    if (piece.key !== "others") return samples(ctx, device, device?.kind || "other", rest.type === "remind" ? { event: "done" } : rest)[piece.key];
    const known = ctx.data().devices.filter((d) => d.id !== device?.id && (piece.devices.includes(ALL) || piece.devices.includes(d.id)));
    const runs = known.filter((d) => d.phase === "running" && Date.parse(d.end) > Date.now());
    // Läuft gerade keines, zwei Beispiele
    const shown = runs.length ? runs.map((d) => [d.name, Math.max(1, Math.round((Date.parse(d.end) - Date.now()) / 60000))]) : known.slice(0, 2).map((d, i) => [d.name, [23, 65][i]]);
    return shown.sort((a, b) => a[1] - b[1]).map(([other, minutes]) => t("otherLeft", { name: other, duration: span(t, minutes), time: timeText(ctx, inMinutes(minutes)) })).join("\n");
  };
  const show = (content) => {
    const { device, type } = about();
    const look = lookOf(device);
    symbol.style.setProperty("--c", look?.color || "var(--vz-accent)");
    symbol.replaceChildren(icon(look?.symbol || "bell", 22));
    name.textContent = device?.name || t("machine");
    const auto = automatic(about(), device?.options);
    const full = type === "remind" ? (piece) => (piece.key === "sentence" ? t("flowSay_remind") : valueOf(piece)) : valueOf;
    said.textContent = compose(content.length ? content : auto, full) || full({ key: "sentence" });
  };
  return { el: h("div", { class: "vz-note", role: "status", "aria-label": t("preview") }, symbol, h("div", { class: "vz-tx" }, name, said)), show, valueOf };
}

// Teil im Formular eines Schritts: Vorschau und Knopf zum Popup
export function contentPart(ctx, step, about, changed) {
  const { t } = ctx;
  const note = preview(ctx, about);
  const how = h("p", { class: "vz-sub vz-why" });
  const paint = () => { note.show(step.content); how.textContent = t(step.content.length ? "contentOwn" : step.type === "push" && about().event === "done" ? "contentAuto" : "contentPlain"); };
  paint();
  const edit = button(t("contentEdit"), { iconName: "pen", "data-key": "content", onclick: () => openContent(ctx, step.content, about, (content) => { step.content = content; paint(); changed(); }) });
  return { el: section(t("content"), how, note.el, h("div", { class: "vz-actions" }, edit)), paint };
}

function openContent(ctx, content, about, onSave) {
  const { t, root } = ctx;
  const { event, type, device } = about();
  const auto = automatic(about(), device?.options);
  const start = content.length ? content : auto;
  const note = preview(ctx, about);
  let draft = structuredClone(start);
  const others = ctx.data().devices.filter((d) => d.id !== device?.id);
  const usable = (key) => (key === "others" ? others.length > 0 : !!note.valueOf({ key }));
  const nameOf = (key) => labelOf(t, key, type === "remind" ? "" : event);

  const options = h("div");
  const field = h("div", { class: "vz-said", contenteditable: "true", role: "textbox", "aria-multiline": "true", "aria-label": t("contentText") });
  const token = (piece) => h("span", { class: `vz-tok${usable(piece.key) ? "" : " vz-gone"}`, contenteditable: "false", "data-piece": JSON.stringify(piece), style: `--k:${LOOKS[piece.key][1]}` }, icon(LOOKS[piece.key][0], 16), h("span", {}, nameOf(piece.key)));
  const pieceOf = (el) => JSON.parse(el.dataset.piece);

  // Neue Zeilen setzen wir selbst als <br>; ein letztes <br> ist nur Platzhalter. Blöcke entstehen höchstens durch Tastaturen, die am Ereignis vorbei schreiben
  const follows = (node) => { let next = node.nextSibling; while (next?.nodeType === Node.TEXT_NODE && !next.data) next = next.nextSibling; return next; };
  const read = (moving) => {
    const out = [];
    const walk = (box) => {
      for (const node of box.childNodes) {
        if (node.nodeType === Node.TEXT_NODE) out.push(node.data.replace(/\u00a0/g, " "));
        else if (node.nodeName === "BR") { if (follows(node)) out.push("\n"); }
        else if (node === moving?.mark) out.push({ here: true, line: moving.line });
        else if (node.dataset?.piece) out.push(node === moving?.el ? moving.piece : pieceOf(node));
        else {
          if (out.length && !String(out.at(-1)).endsWith("\n")) out.push("\n");
          walk(node);
          if (node.nextSibling) out.push("\n");
        }
      }
    };
    walk(field);
    return tidy(out);
  };
  // Ob der Inhalt dem Reiter "Meldungen" folgt, steht immer da: der Unterschied zeigt sich sonst erst bei der nächsten Änderung dort
  const follow = type === "push" && event === "done";
  const statusOf = (standard) => (standard ? (follow ? "contentAuto" : "contentPlain") : follow ? "contentDetached" : "contentOwn");
  const status = h("p", { class: "vz-sub vz-status", role: "status" });
  const reset = button(t("contentReset"), { iconName: "sync", extra: "vz-left", onclick: () => fill(auto) });
  const changed = () => { draft = read(); note.show(draft); reset.disabled = same(draft, auto); status.textContent = t(statusOf(!draft.length || same(draft, auto))); };
  const fill = (pieces) => { choose(null); field.replaceChildren(...pieces.map((piece) => (typeof piece === "string" ? document.createTextNode(piece) : token(piece)))); caret(field, field.childNodes.length); changed(); };

  // Angetippter Baustein: Beispiel, bei der Restlaufzeit die Geräte, und entfernen
  const choose = (el) => {
    for (const other of field.querySelectorAll(".vz-on")) other.classList.remove("vz-on");
    options.replaceChildren();
    if (!el) return;
    el.classList.add("vz-on");
    const piece = pieceOf(el);
    const [symbol, color] = LOOKS[piece.key];
    const text = piece.key === "others" ? t("contentOthers") : !usable(piece.key) ? t(running(event) ? "contentNotYet" : "detailMissing") : piece.key === "sentence" && type !== "remind" && !running(event) ? t("contentAgain", { text: t("flowSay_remind") }) : piece.key === "since" ? t("contentSince") : t("contentExample", { text: note.valueOf(piece) });
    const devices = h("div", { class: "vz-chips", role: "group", "aria-label": t("detail_others") });
    const draw = () => devices.replaceChildren(...[{ id: ALL, name: t("allDevices") }, ...others].map((d) => h("button", { type: "button", class: "vz-chip", "data-id": d.id, "aria-pressed": String(piece.devices.includes(d.id)), onclick: () => {
      const chosen = piece.devices.filter((id) => id !== ALL && others.some((o) => o.id === id));
      const next = d.id === ALL ? [] : chosen.includes(d.id) ? chosen.filter((id) => id !== d.id) : [...chosen, d.id];
      piece.devices = next.length ? next : [ALL];
      el.dataset.piece = JSON.stringify(piece);
      draw();
      changed();
    } }, h("span", {}, d.name))));
    if (piece.key === "others") draw();
    options.append(h("div", { class: "vz-opt", style: `--k:${color}` }, h("div", { class: "vz-optrow" }, badge(symbol, color), h("div", { class: "vz-tx" }, h("b", {}, nameOf(piece.key)), h("span", { class: "vz-sub" }, text)),
      iconButton("trash", t("deleteOf", { name: nameOf(piece.key) }), () => { el.remove(); choose(null); changed(); }, { danger: true })), piece.key === "others" && devices));
  };

  // Wo der Cursor steht. Im Shadow DOM kennt ihn Safari nur über getComposedRanges
  const spot = () => {
    const selection = root.getSelection?.() || getSelection();
    let range = null;
    if (selection.getComposedRanges) {
      try { [range] = selection.getComposedRanges({ shadowRoots: [root] }); } catch { range = null; }
      if (!range || !field.contains(range.startContainer)) { try { [range] = selection.getComposedRanges(root); } catch { /* neuere Browser nehmen nur das Objekt */ } }
    }
    if (!range || !field.contains(range.startContainer)) range = selection.rangeCount ? selection.getRangeAt(0) : null;
    return range && field.contains(range.startContainer) && field.contains(range.endContainer) ? range : null;
  };
  let last = null;
  const caret = (node, offset) => {
    last = [node, offset, node, offset];
    if (root.activeElement === field) (root.getSelection?.() || getSelection()).setBaseAndExtent(node, offset, node, offset);
    // Ohne Fokus gälte sonst die alte Auswahl, und die Tastatur soll nicht aufgehen
    else if (spot()) (root.getSelection?.() || getSelection()).removeAllRanges();
  };
  const tokenOf = (content, piece) => field.querySelectorAll(".vz-tok")[content.filter((item) => typeof item !== "string").indexOf(piece)];
  const caretAfter = (el) => caret(el.parentNode, [...el.parentNode.childNodes].indexOf(el) + 1);
  const keep = () => { const range = spot(); if (range) last = [range.startContainer, range.startOffset, range.endContainer, range.endOffset]; };
  // An die Stelle des Cursors oder der Auswahl, ohne je eine Stelle am Ende. Das Feld behält Cursor und Tastatur
  const insert = (...nodes) => {
    keep();
    const range = document.createRange();
    try {
      range.setStart(last[0], last[1]);
      range.setEnd(last[2], last[3]);
    } catch { range.selectNodeContents(field); range.collapse(false); }
    if (!field.contains(range.commonAncestorContainer)) { range.selectNodeContents(field); range.collapse(false); }
    range.deleteContents();
    for (const node of nodes.toReversed()) range.insertNode(node);
    const end = nodes.at(-1);
    const at = end.nodeType === Node.TEXT_NODE ? [end, end.length] : [end.parentNode, [...end.parentNode.childNodes].indexOf(end) + 1];
    last = [...at, ...at];
    if (root.activeElement === field) (root.getSelection?.() || getSelection()).setBaseAndExtent(...at, ...at);
    choose(null);
    changed();
  };
  // Rücktaste direkt hinter einer neuen Zeile oder einem Baustein: Browser nehmen dort sonst auch den Baustein davor oder danach mit
  const eraseBefore = () => {
    const range = spot();
    if (!range || range.startContainer !== range.endContainer || range.startOffset !== range.endOffset) return false;
    let { startContainer: node, startOffset: offset } = range;
    if (node.nodeType === Node.TEXT_NODE) {
      if (offset) return false;
      node = node.previousSibling;
    } else node = node.childNodes[offset - 1];
    while (node?.nodeType === Node.TEXT_NODE && !node.data) node = node.previousSibling;
    if (node?.nodeName !== "BR" && !node?.dataset?.piece) return false;
    const at = [node.parentNode, [...node.parentNode.childNodes].indexOf(node)];
    node.remove();
    last = [...at, ...at];
    (root.getSelection?.() || getSelection()).setBaseAndExtent(...at, ...at);
    choose(null);
    changed();
    return true;
  };
  // Vor den markierten Baustein, der markiert bleibt: so lassen sich mehrere nacheinander einfügen
  const addBefore = (el, added) => {
    const [mark, piece] = [h("i"), pieceOf(el)];
    el.before(mark);
    let items = read({ el, piece, mark });
    if (added.key === "others") {
      const at = items.findIndex((item) => item.here);
      const lead = items.slice(0, at);
      if (typeof lead.at(-1) === "string") lead.push(lead.pop().replace(/ +$/, ""));
      items = [...lead, ...(lead.length && !/\n$/.test(lead.at(-1)) ? ["\n"] : []), added, "\n", ...items.slice(at + 1)];
    } else items = move(items, added);
    const content = tidy(items);
    fill(content);
    const marked = tokenOf(content, piece);
    caretAfter(tokenOf(content, added));
    choose(marked);
  };
  const add = (key) => {
    const piece = key === "others" ? { key, devices: [ALL] } : { key };
    const marked = field.querySelector(".vz-on");
    if (marked) return addBefore(marked, piece);
    const el = token(piece);
    insert(el, document.createTextNode(" "));
    let before = el.previousSibling;
    while (before?.nodeType === Node.TEXT_NODE && !before.data) before = before.previousSibling;
    if (!before || before.nodeName === "BR" || /\n$/.test(before.data || "")) return;
    // Die Restlaufzeit ergibt je Gerät eine Zeile und beginnt darum auf einer neuen
    if (key === "others") el.before(h("br"));
    else if (!/[\s(]$/.test(before.data ?? "x")) el.before(" ");
    changed();
  };

  field.addEventListener("input", () => { choose(null); changed(); });
  field.addEventListener("click", (e) => {
    const el = e.target.closest(".vz-tok");
    if (skip) return;
    if (el && clicked === "mouse") field.focus({ preventScroll: true });
    if (el) caretAfter(el);
    choose(el?.classList.contains("vz-on") ? null : el);
  });

  // Bausteine ziehen, mit Maus oder Finger. Der gezogene bleibt bis zum Loslassen an seinem Platz: umgehängt verlöre er den Finger.
  // Die Stelle rechnen wir selbst: caretPositionFromPoint kennt das Shadow DOM nicht in jedem Browser
  const line = h("span", { class: "vz-caret", hidden: true, "aria-hidden": "true" });
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let [drag, skip, clicked] = [null, false, ""];
  const kindOf = (char) => (/\s/.test(char) ? 0 : /[\p{L}\p{N}]/u.test(char) ? 1 : 2);
  // Jede Stelle zwischen zwei Wörtern, Satzzeichen oder Bausteinen, gemessen ab der Ecke des Felds
  const spots = () => {
    const [box, out, range] = [field.getBoundingClientRect(), [], document.createRange()];
    const note = (rect, x, node, offset) => rect && out.push({ x: x - box.x, y: rect.y + rect.height / 2 - box.y, node, offset });
    const walk = (parent) => {
      [...parent.childNodes].forEach((node, i) => {
        if (node.nodeType === Node.TEXT_NODE) {
          const text = node.data;
          const rectOf = (at) => { range.setStart(node, at); range.setEnd(node, at + 1); return range.getClientRects()[0]; };
          for (let at = 0; at <= text.length; at += 1) {
            if (at && at < text.length && kindOf(text[at - 1]) === kindOf(text[at]) && text[at] !== "\n" && text[at - 1] !== "\n") continue;
            const [after, before] = [at < text.length && rectOf(at), at > 0 && text[at - 1] !== "\n" && rectOf(at - 1)];
            if (after) note(after, after.left, node, at);
            if (before) note(before, before.right, node, at);
          }
        } else if (node.dataset?.piece || node.nodeName === "BR") {
          const rect = node.getBoundingClientRect();
          note(rect, rect.left, parent, i);
          if (node.nodeName !== "BR") note(rect, rect.right, parent, i + 1);
        } else walk(node);
      });
    };
    walk(field);
    // Unter der letzten Zeile beginnt eine neue
    const low = Math.max(...out.map((s) => s.y));
    if (field.lastChild?.nodeName !== "BR") out.push({ x: parseFloat(getComputedStyle(field).paddingLeft), y: low + drag.height, node: field, offset: field.childNodes.length, line: true });
    return out;
  };
  const drawDrag = () => {
    const { ghost, point, grip } = drag;
    // Er schwebt über Finger und Maus, sonst verdeckte er den Strich an der Einfügestelle
    ghost.style.transform = `translate(${point.x - grip.x}px, ${point.y - grip.y - 32}px)`;
    const box = field.getBoundingClientRect();
    const [x, y] = [point.x - box.x, point.y - box.y];
    // Zuerst die Zeile, dann die Stelle darin. Weit daneben losgelassen ändert nichts
    const row = drag.spots.reduce((a, b) => (Math.abs(b.y - y) < Math.abs(a.y - y) ? b : a)).y;
    const near = drag.spots.filter((s) => Math.abs(s.y - row) < drag.height / 2).reduce((a, b) => (Math.abs(b.x - x) < Math.abs(a.x - x) ? b : a));
    drag.to = x < -40 || y < -40 || x > box.width + 40 || y > box.height + 40 ? null : near;
    line.hidden = !drag.to;
    line.style.transform = `translate(${Math.max(4, Math.min(box.width - 4, near.x))}px, ${near.y}px)`;
  };
  // Am Rand des Fensters rollt der Inhalt mit
  const roll = () => {
    if (!drag?.ghost) return;
    const box = dialog.content.getBoundingClientRect();
    const { y } = drag.point;
    const speed = y < box.top + 50 ? y - box.top - 50 : y > box.bottom - 50 ? y - box.bottom + 50 : 0;
    const top = dialog.content.scrollTop;
    if (speed) dialog.content.scrollTop += Math.max(-12, Math.min(12, speed / 5));
    if (dialog.content.scrollTop !== top) drawDrag();
    drag.frame = requestAnimationFrame(roll);
  };
  const endDrag = (cancel) => {
    if (!drag) return;
    const { el, piece, ghost, to, frame, stop } = drag;
    drag = null;
    stop();
    if (!ghost) return;
    cancelAnimationFrame(frame);
    // Bis zum nächsten Drücken: nach Escape ist die Maus noch unten, ihr Klick kommt erst beim Loslassen
    skip = true;
    line.hidden = true;
    el.classList.remove("vz-away");
    const from = ghost.getBoundingClientRect();
    ghost.remove();
    let target = el;
    if (!cancel && to) {
      const mark = h("i");
      const range = document.createRange();
      range.setStart(to.node, to.offset);
      range.insertNode(mark);
      const content = tidy(move(read({ el, piece, mark, line: to.line }), piece));
      fill(content);
      target = tokenOf(content, piece);
      caretAfter(target);
    }
    const rect = target.getBoundingClientRect();
    if (!calm.matches) target.animate([{ transform: `translate(${from.x - rect.x}px, ${from.y - rect.y}px)` }, { transform: "none" }], { duration: 220, easing: "cubic-bezier(.2, .9, .3, 1)" });
  };
  field.addEventListener("pointerdown", (e) => {
    const el = e.target.closest(".vz-tok");
    [clicked, skip] = [e.pointerType, false];
    if (!el || e.button || drag) return;
    const rect = el.getBoundingClientRect();
    const onMove = (m) => {
      if (m.pointerId !== e.pointerId) return;
      drag.point = { x: m.clientX, y: m.clientY };
      if (!drag.ghost) {
        if (Math.hypot(m.clientX - e.clientX, m.clientY - e.clientY) < 6) return;
        choose(null);
        // In der obersten Ebene, sonst läge er unter dem Dialog
        const ghost = el.cloneNode(true);
        for (const name of ["contenteditable", "data-piece"]) ghost.removeAttribute(name);
        ghost.popover = "manual";
        ghost.classList.add("vz-ghost");
        root.append(ghost);
        ghost.showPopover();
        el.classList.add("vz-away");
        Object.assign(drag, { ghost, height: parseFloat(getComputedStyle(field).lineHeight) });
        drag.spots = spots();
        drag.frame = requestAnimationFrame(roll);
      }
      drawDrag();
    };
    const onEnd = (m) => m.pointerId === e.pointerId && endDrag(m.type === "pointercancel");
    const onTouch = (m) => { if (drag?.ghost && m.cancelable) m.preventDefault(); };
    const onKey = (k) => {
      if (k.key !== "Escape" || !drag?.ghost) return;
      k.preventDefault();
      k.stopPropagation();
      endDrag(true);
    };
    el.setPointerCapture(e.pointerId);
    const events = [[el, "pointermove", onMove], [el, "pointerup", onEnd], [el, "pointercancel", onEnd], [el, "touchmove", onTouch, { passive: false }], [window, "keydown", onKey, true]];
    for (const [on, ...args] of events) on.addEventListener(...args);
    drag = { el, piece: pieceOf(el), point: { x: e.clientX, y: e.clientY }, grip: { x: e.clientX - rect.x, y: e.clientY - rect.y }, stop: () => { for (const [on, ...args] of events) on.removeEventListener(...args); } };
  });
  // Sonst markiert der Browser beim Ziehen Text, und auf dem Telefon ginge beim Antippen die Tastatur auf
  field.addEventListener("mousedown", (e) => { if (e.target.closest(".vz-tok")) e.preventDefault(); });
  field.addEventListener("dragstart", (e) => e.preventDefault());
  // Nur Text: keine Formate, nichts hineingezogen, eingefügt ohne Aussehen
  field.addEventListener("beforeinput", (e) => {
    if (e.inputType === "insertParagraph" || e.inputType === "insertLineBreak") {
      e.preventDefault();
      const line = h("br");
      insert(line);
      // Am Ende zeigt der Browser die neue Zeile erst mit einem zweiten <br>
      if (!follows(line)) field.append(h("br"));
      changed();
    } else if (e.inputType === "deleteContentBackward" && e.cancelable) {
      if (eraseBefore()) e.preventDefault();
    } else if (e.inputType.startsWith("format") || e.inputType === "insertFromDrop") e.preventDefault();
  });
  field.addEventListener("paste", (e) => { e.preventDefault(); const text = e.clipboardData.getData("text/plain").replace(/\r/g, ""); if (text) insert(document.createTextNode(text)); });
  document.addEventListener("selectionchange", keep);

  // pointerdown und mousedown nähmen dem Feld den Cursor
  const hold = (e) => e.preventDefault();
  const palette = GROUPS.map(([label, keys]) => [label, keys.filter(usable)]).filter(([, keys]) => keys.length).map(([label, keys]) => h("div", {}, h("span", { class: "vz-sub" }, t(label)), h("div", { class: "vz-chips" }, keys.map((key) =>
    h("button", { type: "button", class: "vz-chip", "data-add": key, "aria-label": t("contentAdd", { name: nameOf(key) }), style: `--k:${LOOKS[key][1]}`, onpointerdown: hold, onmousedown: hold, onclick: () => add(key) }, icon("plus", 16), h("span", {}, nameOf(key)))))));
  const apply = button(t("apply"), { iconName: "check", primary: true, onclick: () => {
    if (draft.reduce((sum, piece) => sum + (typeof piece === "string" ? piece.length : 0), 0) > MAX_TEXT || draft.length > 60) return toast(root, t("contentTooLong", { count: MAX_TEXT }), true);
    onSave(same(draft, auto) ? [] : draft);
    dialog.close();
  } });
  fill(start);
  const dialog = openDialog(root, t, {
    title: t("content"), look: device && { ...lookOf(device), where: `${t(`step_${type}`)} · ${device.name}` }, bar: h("div", { class: "vz-top" }, note.el),
    body: [section(t("contentText"), h("p", { class: "vz-sub vz-why" }, t("contentHelp")), h("div", { class: "vz-saidbox" }, field, line), status, options), section(t("contentPieces"), h("div", { class: "vz-pal" }, palette))],
    footer: [reset, button(t("cancel"), { iconName: "close", onclick: () => dialog.ask() }), apply],
    onClose: () => { endDrag(true); document.removeEventListener("selectionchange", keep); },
    canClose: async () => same(draft, start) || confirm(root, t, { title: t("discardTitle"), text: t("discardText"), ok: t("discard") }),
  });
}

export { PIECES, automatic };
