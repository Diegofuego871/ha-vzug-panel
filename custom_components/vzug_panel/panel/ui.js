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
  h("button", { type: "button", class: `vz-ib${danger ? " vz-danger" : ""}${extra ? ` ${extra}` : ""}`, "aria-label": label, title: label, onclick, ...rest }, icon(name));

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

// Auswahl aus vielen Einträgen: mit Suchfeld ab neun, Gewähltes zuoberst, höchstens 60 sichtbar
export function picker(t, { label, items, value, multi, onChange }) {
  const chosen = () => (multi ? value : value ? [value] : []);
  const all = [...chosen().filter((id) => !items.some((i) => i.id === id)).map((id) => ({ id, name: id, missing: true })), ...items];
  const first = new Set(chosen());
  all.sort((a, b) => first.has(b.id) - first.has(a.id));
  const list = h("div");
  const draw = (query = "") => {
    const words = query.toLocaleLowerCase().split(/\s+/).filter(Boolean);
    const hits = all.filter((i) => words.every((w) => `${i.name} ${i.id}`.toLocaleLowerCase().includes(w)));
    list.replaceChildren(hits.length
      ? chips({
        label, multi, value: multi ? value : value ?? "",
        items: hits.slice(0, 60).map((i) => ({ id: i.id, label: i.missing ? t("missing", { name: i.name }) : i.name, iconName: i.missing ? "alert" : i.iconName, missing: i.missing })),
        onChange: (next) => { value = next; onChange(next); },
      })
      : h("p", { class: "vz-sub" }, t(items.length ? "noHits" : "nothingToChoose")));
    if (hits.length > 60) list.append(h("p", { class: "vz-sub" }, t("moreHits", { count: hits.length - 60 })));
  };
  draw();
  if (all.length < 9) return list;
  return h("div", { class: "vz-picker" }, h("label", { class: "vz-search" }, icon("search", 18),
    h("input", { type: "search", placeholder: t("search"), "aria-label": `${label}: ${t("search")}`, oninput: (e) => draw(e.target.value) })), h("div", { class: "vz-hits" }, list));
}

export function stepper(t, { label, value, min, max, step = 1, unit, onChange, key }) {
  const input = h("input", { type: "number", inputmode: "numeric", min, max, value, "aria-label": label, "data-key": key });
  const set = (next) => {
    value = Math.min(max, Math.max(min, Math.round(Number(next)) || min));
    input.value = value;
    onChange(value);
  };
  input.addEventListener("change", () => set(input.value));
  return h("div", { class: "vz-stepper" },
    iconButton("minus", `${label}: ${t("less")}`, () => set(value - step)), input, h("span", { class: "vz-sub" }, unit), iconButton("plus", `${label}: ${t("more")}`, () => set(value + step)));
}

export const phoneItems = (services) => services.map((id) => {
  const name = id.replace(/^notify\.(mobile_app_)?/, "").replaceAll("_", " ");
  return { id, name: name.charAt(0).toUpperCase() + name.slice(1), iconName: id.startsWith("notify.mobile_app_") ? "phone" : "bell" };
});

export const field = (label, control) => h("label", { class: "vz-field" }, h("span", { class: "vz-ch" }, label), control);
export const section = (title, ...content) => h("div", { class: "vz-section" }, h("div", { class: "vz-ch" }, title), ...content);

// Türkontakte und Bewegungsmelder, nach denen eine Erinnerung entfällt
export const visitPicker = (t, items, value, onChange) => section(t("unless"), h("p", { class: "vz-sub vz-why" }, t("unlessText")),
  picker(t, { label: t("unless"), multi: true, items: items.map((i) => ({ ...i, iconName: i.kind })), value, onChange }));

// Reiter mit gleitender Marke
export function tabs(items, value, onChange) {
  const pill = h("span", { class: "vz-pill" });
  const box = h("div", { class: "vz-seg", role: "tablist" }, pill);
  const place = () => {
    const on = box.querySelector('[aria-selected="true"]');
    if (!on?.offsetWidth) return;
    pill.style.width = `${on.offsetWidth}px`;
    pill.style.transform = `translateX(${on.offsetLeft}px)`;
  };
  for (const item of items) {
    box.append(h("button", {
      type: "button", role: "tab", "data-tab": item.id, "aria-selected": String(item.id === value),
      onclick: (e) => {
        box.querySelectorAll("[role=tab]").forEach((el) => el.setAttribute("aria-selected", String(el === e.currentTarget)));
        place();
        onChange(item.id);
      },
      onkeydown: (e) => {
        const next = { ArrowRight: e.currentTarget.nextElementSibling, ArrowLeft: e.currentTarget.previousElementSibling }[e.key];
        if (next?.dataset.tab) { next.focus(); next.click(); }
      },
    }, icon(item.iconName, 18), h("span", {}, item.label)));
  }
  new ResizeObserver(place).observe(box);
  return box;
}

// Dialog auf Basis von <dialog>: Fokus, Escape und Hintergrund regelt der Browser. canClose fragt vor dem Schliessen (ungespeicherte Änderungen).
export function openDialog(root, t, { title, body, footer = [], small, canClose = async () => true, onClose = () => {} }) {
  const heading = h("h2", {}, title);
  const content = h("div", { class: "vz-db" }, body);
  const el = h("dialog", { class: `vz-dlg${small ? " vz-small" : ""}`, "aria-label": title });
  let asking = false;
  const api = {
    el, content, heading,
    close: () => { el.close(); el.remove(); onClose(); },
    ask: async () => {
      if (asking) return;
      asking = true;
      const ok = await canClose();
      asking = false;
      if (ok && el.isConnected) api.close();
    },
  };
  el.append(h("header", { class: "vz-dh" }, heading, iconButton("close", t("close"), api.ask)), content, h("footer", { class: "vz-df" }, footer));
  if (!footer.length) el.lastChild.remove();
  el.addEventListener("cancel", (e) => { e.preventDefault(); api.ask(); });
  // Chromium schliesst beim zweiten Escape ohne cancel: Tastendruck selbst behandeln
  el.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); api.ask(); } });
  let pressed = false;
  el.addEventListener("pointerdown", (e) => { pressed = e.target === el; });
  el.addEventListener("click", (e) => { if (e.target === el && pressed) api.ask(); });
  root.append(el);
  el.showModal();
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
