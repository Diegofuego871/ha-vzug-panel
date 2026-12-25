// Bausteine der Oberfläche: Elemente, Knöpfe, Schalter, Auswahl, Dialog, Hinweis. Texte kommen immer über textContent, nie als HTML.
const V = new URL(import.meta.url).search;
const { ICONS } = await import(`./icons.js${V}`);

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "style") el.style.cssText = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "value") el.value = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

export function icon(name, size = 20) {
  const box = document.createElement("span");
  box.className = "vz-i";
  box.innerHTML = `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="currentColor" aria-hidden="true"><path d="${ICONS[name]}"/></svg>`; // nur feste Pfade
  return box;
}

export const button = (label, { iconName, primary, danger, extra, onclick, ...rest } = {}) =>
  h("button", { type: "button", class: `vz-btn${primary ? " vz-primary" : ""}${danger ? " vz-danger" : ""}${extra ? ` ${extra}` : ""}`, onclick, ...rest }, iconName && icon(iconName, 18), h("span", {}, label));

export const iconButton = (name, label, onclick, { danger, extra, ...rest } = {}) =>
  // Diese Zeichen füllen ihr Feld weiter aus als die anderen: etwas kleiner sehen alle gleich gross aus
  h("button", { type: "button", class: `vz-ib${danger ? " vz-danger" : ""}${extra ? ` ${extra}` : ""}`, "aria-label": label, title: label, onclick, ...rest }, icon(name, ["flow", "eyes", "eye"].includes(name) ? 18 : 20));

export const badge = (name, color) => h("span", { class: "vz-badge", style: color && `--z:${color}` }, icon(name));

export function toggle(label, value, onChange, props = {}) {
  const el = h("button", { type: "button", role: "switch", class: "vz-tg", "aria-label": label, "aria-checked": String(value), ...props });
  el.addEventListener("click", () => {
    const next = el.getAttribute("aria-checked") !== "true";
    el.setAttribute("aria-checked", String(next));
    onChange(next);
  });
  return el;
}

// Schalter mit Titel und Erklärung; extra erscheint nur, wenn er an ist
export function toggleRow({ iconName, color, title, text, value, onChange, extra, key }) {
  if (extra) extra.hidden = !value;
  const row = h("div", { class: "vz-row" }, badge(iconName, color),
    toggle(title, value, (next) => { if (extra) extra.hidden = !next; onChange(next); }, { "data-key": key }),
    h("div", { class: "vz-tx" }, h("b", {}, title), h("span", { class: "vz-sub" }, text)));
  return extra ? h("div", { class: "vz-block" }, row, h("div", { class: "vz-extra" }, extra)) : row;
}

// items: [{id, label, iconName, missing}]. Ein Wert, oder mit multi eine Liste
export function chips({ label, items, value, multi, onChange }) {
  let current = value;
  const box = h("div", { class: "vz-chips", role: multi ? "group" : "radiogroup", "aria-label": label });
  const isOn = (id) => (multi ? current.includes(id) : current === id);
  const paint = () => box.querySelectorAll("button").forEach((el, i) => el.setAttribute(multi ? "aria-pressed" : "aria-checked", String(isOn(items[i].id))));
  for (const item of items) {
    box.append(h("button", {
      type: "button", class: `vz-chip${item.missing ? " vz-missing" : ""}`, role: multi ? undefined : "radio", "data-id": item.id,
      onclick: () => {
        current = multi ? (isOn(item.id) ? current.filter((id) => id !== item.id) : [...current, item.id]) : item.id;
        paint();
        onChange(current);
      },
    }, item.iconName && icon(item.iconName, 18), h("span", {}, item.label)));
  }
  paint();
  return box;
}

// Auswahl aus vielen Einträgen: bis acht alle auf einmal, Gewähltes zuerst. Ab neun mit Suchfeld in einer rollenden Liste, höchstens 60 sichtbar;
// Gewähltes steigt aus ihr nach oben und bleibt dort stehen, auch beim Suchen und Rollen (Wunsch des Nutzers).
// groups ergibt Filter unter dem Suchfeld, passend zu group der Einträge; gezeigt werden nur jene, die etwas enthalten.
export function picker(t, { label, items, value, multi, groups = [], onChange }) {
  const chosen = () => (multi ? value : value ? [value] : []);
  const all = [...chosen().filter((id) => !items.some((i) => i.id === id)).map((id) => ({ id, name: id, missing: true })), ...items];
  const nothing = (key) => h("p", { class: "vz-sub" }, t(key));
  if (!all.length) return nothing("nothingToChoose");
  const box = (some, changed) => chips({
    label, multi, value: multi ? value : value ?? "",
    items: some.map((i) => ({ id: i.id, label: i.missing ? t("missing", { name: i.name }) : i.name, iconName: i.missing ? "alert" : i.iconName, missing: i.missing })),
    onChange: (next) => { const before = chosen(); value = next; onChange(next); changed?.(before); },
  });
  if (all.length < 9) return box([...all].sort((a, b) => chosen().includes(b.id) - chosen().includes(a.id)));

  const top = h("div", { class: "vz-chosen" });
  const list = h("div", { class: "vz-hits" });
  const filters = groups.filter((g) => all.some((i) => i.group === g.id));
  let group = "";
  let query = "";
  const draw = () => {
    const words = query.toLocaleLowerCase().split(/\s+/).filter(Boolean);
    const hits = all.filter((i) => (!group || i.group === group) && words.every((w) => `${i.name} ${i.id}`.toLocaleLowerCase().includes(w)));
    const rest = hits.filter((i) => !chosen().includes(i.id));
    top.hidden = !chosen().length;
    top.replaceChildren(box(chosen().map((id) => all.find((i) => i.id === id)), moved));
    list.replaceChildren(rest.length ? box(rest.slice(0, 60), moved) : hits.length ? "" : nothing("noHits"));
    if (rest.length > 60) list.append(h("p", { class: "vz-sub" }, t("moreHits", { count: rest.length - 60 })));
  };
  const spot = (id) => [...top.querySelectorAll("button"), ...list.querySelectorAll("button")].find((el) => el.dataset.id === id);
  const moved = (before) => {
    const id = chosen().find((x) => !before.includes(x)) ?? before.find((x) => !chosen().includes(x));
    if (id === undefined) return;
    const from = spot(id).getBoundingClientRect();
    draw();
    const el = spot(id);
    if (!el) return;
    el.focus({ preventScroll: true });
    if (!chosen().includes(id) || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const to = el.getBoundingClientRect();
    el.animate([{ transform: `translate(${from.left - to.left}px, ${from.top - to.top}px)` }, { transform: "none" }], { duration: 300, easing: "cubic-bezier(.2, .9, .3, 1)" });
  };
  draw();
  return h("div", { class: "vz-picker" }, h("label", { class: "vz-search" }, icon("search", 18),
    h("input", { type: "search", placeholder: t("search"), "aria-label": `${label}: ${t("search")}`, oninput: (e) => { query = e.target.value; list.scrollTop = 0; draw(); } })),
    filters.length > 1 && h("div", { class: "vz-groups" }, chips({ label: `${label}: ${t("filter")}`, value: "", items: [{ id: "", label: t("filterAll") }, ...filters], onChange: (id) => { group = id; list.scrollTop = 0; draw(); } })), top, list);
}

// Dauer in Minuten: jede ganze Zahl lässt sich eintippen, die Knöpfe gehen unter 10 in Einerschritten (gleiche Grenzen wie MINUTES in settings.py)
export const minuteStepper = (t, options) => stepper(t, { min: 1, max: 720, step: 5, unit: t("minutes"), ...options });

export function stepper(t, { label, value, min, max, step = 1, unit, onChange, key }) {
  const input = h("input", { type: "number", inputmode: "numeric", min, max, value, "aria-label": label, "data-key": key });
  const set = (next) => {
    value = Math.min(max, Math.max(min, Math.round(Number(next)) || min));
    input.value = value;
    onChange(value);
  };
  input.addEventListener("change", () => set(input.value));
  return h("div", { class: "vz-stepper" },
    iconButton("minus", `${label}: ${t("less")}`, () => set(value - (value <= 10 ? 1 : step))), input, h("span", { class: "vz-sub" }, unit), iconButton("plus", `${label}: ${t("more")}`, () => set(value + (value < 10 ? 1 : step))));
}

export const phoneItems = (services) => services.map((id) => {
  const name = id.replace(/^notify\.(mobile_app_)?/, "").replaceAll("_", " ");
  return { id, name: name.charAt(0).toUpperCase() + name.slice(1), iconName: id.startsWith("notify.mobile_app_") ? "phone" : "bell" };
});

export const field = (label, control) => h("label", { class: "vz-field" }, h("span", { class: "vz-ch" }, label), control);
export const section = (title, ...content) => h("div", { class: "vz-section" }, h("div", { class: "vz-ch" }, title), ...content);

// Melder und Türen, wie sie der Server für "jemand war da" liefert
export const visitChoice = (t, items) => ({ items: items.map((i) => ({ ...i, iconName: i.kind, group: i.kind })), groups: ["motion", "door"].map((id) => ({ id, label: t(`filter_${id}`), iconName: id })) });
export const visitPicker = (t, items, value, onChange) => section(t("unless"), h("p", { class: "vz-sub vz-why" }, t("unlessText")),
  picker(t, { label: t("unless"), multi: true, ...visitChoice(t, items), value, onChange }));

// Reiterleiste mit gleitender Kapsel, gleiche Werte und Gesten wie in Alarmageddon (seg.js): sie steht sofort beim Öffnen, gleitet mit leichtem
// Nachschwingen, und mit Finger oder Stift lässt sich der gewählte Reiter greifen und ziehen. Die Maus klickt nur.
const DRAG_MIN = 8;
export function tabs(items, value, onChange) {
  const pill = h("span", { class: "vz-pill", "aria-hidden": "true" });
  const box = h("div", { class: "vz-seg", role: "tablist" }, pill);
  const all = () => [...box.querySelectorAll("[role=tab]")];
  const selected = () => box.querySelector('[aria-selected="true"]');
  const move = (x) => { pill.style.transform = `translateX(${x}px)`; };
  const place = (glide) => {
    const on = selected();
    if (!on?.offsetWidth) return;
    pill.style.transition = glide ? "" : "none";
    pill.style.width = `${on.offsetWidth}px`;
    move(on.offsetLeft);
    if (glide) {
      pill.classList.add("vz-go");
      clearTimeout(pill.timer);
      pill.timer = setTimeout(() => pill.classList.remove("vz-go"), 320);
    } else {
      void pill.offsetWidth;
      pill.style.transition = "";
    }
  };
  for (const item of items) {
    box.append(h("button", {
      type: "button", role: "tab", "data-tab": item.id, "aria-selected": String(item.id === value),
      onclick: (e) => {
        if (e.currentTarget === selected()) return;
        all().forEach((el) => el.setAttribute("aria-selected", String(el === e.currentTarget)));
        place(true);
        onChange(item.id);
      },
      onkeydown: (e) => {
        const next = { ArrowRight: e.currentTarget.nextElementSibling, ArrowLeft: e.currentTarget.previousElementSibling }[e.key];
        if (next?.dataset.tab) { next.focus(); next.click(); }
      },
    }, item.iconName && icon(item.iconName, 18), h("span", {}, item.label)));
  }

  let drag = null;
  let quiet = 0; // der Klick nach dem Ziehen gehört noch zur Geste
  const near = () => { const at = drag.x + pill.offsetWidth / 2; const mid = (el) => Math.abs(el.offsetLeft + el.offsetWidth / 2 - at); return all().reduce((a, b) => (mid(b) < mid(a) ? b : a)); };
  const end = (e, pick) => {
    if (!drag || e.pointerId !== drag.id) return;
    const target = drag.moving && pick ? near() : null;
    if (drag.moving) quiet = Date.now() + 500;
    drag = null;
    all().forEach((el) => el.classList.remove("vz-near"));
    if (!box.classList.contains("vz-dragging")) return;
    box.classList.remove("vz-dragging");
    pill.style.transition = "";
    void pill.offsetWidth;
    if (target && target !== selected()) target.click();
    else place(true);
  };
  box.addEventListener("pointerdown", (e) => {
    quiet = 0;
    const on = selected();
    if (e.pointerType === "mouse" || drag || !on?.contains(e.target)) return;
    drag = { id: e.pointerId, sx: e.clientX, sy: e.clientY, off: e.clientX - box.getBoundingClientRect().left - on.offsetLeft, moving: false, x: on.offsetLeft };
  });
  box.addEventListener("pointermove", (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const [dx, dy] = [Math.abs(e.clientX - drag.sx), Math.abs(e.clientY - drag.sy)];
    if (!drag.moving) {
      if (dy > DRAG_MIN && dy > dx) { drag = null; return; } // senkrecht zuerst ist Rollen
      if (dx < DRAG_MIN) return;
      drag.moving = true;
      box.classList.add("vz-dragging");
      try { box.setPointerCapture(e.pointerId); } catch { /* nur Komfort */ }
    }
    const buttons = all();
    drag.x = Math.max(buttons[0].offsetLeft, Math.min(buttons.at(-1).offsetLeft, e.clientX - box.getBoundingClientRect().left - drag.off));
    pill.style.transition = "none";
    move(drag.x);
    const under = near();
    buttons.forEach((el) => el.classList.toggle("vz-near", el === under));
  });
  box.addEventListener("pointerup", (e) => end(e, true));
  box.addEventListener("pointercancel", (e) => end(e, false));
  box.addEventListener("click", (e) => { if (e.isTrusted && Date.now() < quiet) { e.preventDefault(); e.stopPropagation(); } quiet = 0; }, true);
  // Nur bei neuer Breite sofort nachstellen; eine laufende Fahrt bleibt
  let width = 0;
  new ResizeObserver(() => { if (box.offsetWidth !== width) { width = box.offsetWidth; place(false); } }).observe(box);
  return box;
}

// Dialog auf Basis von <dialog>: Fokus, Escape und Hintergrund regelt der Browser. canClose fragt vor dem Schliessen (ungespeicherte Änderungen).
// look gibt dem Fenster eines Geräts dessen Farbverlauf und Symbol und sagt, wo man ist (lookOf in tiles.js); bar steht fest über dem Inhalt.
export function openDialog(root, t, { title, label = title, look, tools = [], bar, body, footer = [], small, canClose = async () => true, onClose = () => {} }) {
  const heading = h("h2", {}, title);
  const content = h("div", { class: "vz-db" }, body);
  const el = h("dialog", { class: `vz-dlg${small ? " vz-small" : ""}`, "aria-label": label });
  const symbol = h("span", { class: "vz-sym" });
  const where = h("span", { class: "vz-where" });
  let asking = false;
  const api = {
    el, content, heading,
    paintLook: (now) => {
      el.classList.toggle("vz-hue", !!now);
      symbol.hidden = !now;
      if (now) {
        el.style.setProperty("--c", now.color);
        symbol.replaceChildren(icon(now.symbol, 22));
      }
      where.textContent = now?.where || "";
    },
    close: () => { el.close(); el.remove(); onClose(); },
    ask: async () => {
      if (asking) return;
      asking = true;
      const ok = await canClose();
      asking = false;
      if (ok && el.isConnected) api.close();
    },
  };
  // Der Fokus beginnt beim Titel: auf einem Knopf zeichnet das Telefon beim Öffnen einen Rahmen, der ihn grösser wirken lässt
  el.append(h("header", { class: "vz-dh" }, symbol, h("div", { class: "vz-headtx", tabindex: -1, autofocus: true }, heading, where), tools, iconButton("close", t("close"), api.ask)), bar || "", content, h("footer", { class: "vz-df" }, footer));
  if (!footer.length) el.lastChild.remove();
  api.paintLook(look);
  el.addEventListener("cancel", (e) => { e.preventDefault(); api.ask(); });
  // Chromium schliesst beim zweiten Escape ohne cancel: Tastendruck selbst behandeln
  el.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); api.ask(); } });
  let pressed = false;
  el.addEventListener("pointerdown", (e) => { pressed = e.target === el; });
  el.addEventListener("click", (e) => { if (e.target === el && pressed) api.ask(); });
  root.append(el);
  el.showModal();
  // Nicht jeder Browser beachtet autofocus auf einem Text
  el.querySelector(".vz-headtx").focus({ preventScroll: true });
  return api;
}

export const confirm = (root, t, { title, text, ok, danger = true }) =>
  new Promise((resolve) => {
    let answer = false;
    const dialog = openDialog(root, t, {
      title, small: true, body: h("p", {}, text), onClose: () => resolve(answer),
      footer: [button(t("cancel"), { onclick: () => dialog.close() }), button(ok, { primary: !danger, danger, onclick: () => { answer = true; dialog.close(); } })],
    });
  });

let timer;
export function toast(root, text, error = false) {
  let el = root.querySelector(".vz-toast");
  if (!el) root.append(el = h("div", { class: "vz-toast", popover: "manual", role: "status" }));
  el.replaceChildren(icon(error ? "alert" : "check"), h("span", {}, text));
  el.classList.toggle("vz-error", error);
  // Neu öffnen: nur so liegt der Hinweis über einem inzwischen geöffneten Dialog
  if (el.matches(":popover-open")) el.hidePopover();
  el.showPopover();
  clearTimeout(timer);
  timer = setTimeout(() => el.isConnected && el.hidePopover(), error ? 7000 : 3000);
}
