// Grundgerüst des Panels: Kopf mit Menüknopf und Liste der Geräte. Die eigentliche Oberfläche entsteht nach dem Entscheid über die Mockups.
const V = new URL(import.meta.url).search;
const [{ translate }, { STYLES }] = await Promise.all([import(`./strings.js${V}`), import(`./styles.js${V}`)]);

const MENU = '<svg viewBox="0 0 24 24" width="24" height="24" fill="currentColor" aria-hidden="true"><path d="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z"/></svg>';

const node = (tag, className, text) => {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text) el.textContent = text; // Namen kommen vom Nutzer: nie als HTML einsetzen
  return el;
};

class VZugPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML =
      `<style>${STYLES}</style><header class="vz-head"><button class="vz-menu" type="button" hidden>${MENU}</button><h1></h1></header><main class="vz-content"></main>`;
    this._menu = this.shadowRoot.querySelector(".vz-menu");
    this._content = this.shadowRoot.querySelector(".vz-content");
    this._menu.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })));
  }

  connectedCallback() {
    // Das load des Einstiegs kommt oft vor dem Ende seines await: Home Assistant setzt die Eigenschaften dann auf ein noch nicht aufgewertetes Element.
    // Sie verdecken dort die Setter der Klasse und müssen noch einmal gesetzt werden (Erfahrung aus Alarmageddon).
    for (const name of ["narrow", "hass"]) {
      if (!Object.hasOwn(this, name)) continue;
      const value = this[name];
      delete this[name];
      this[name] = value;
    }
  }

  set hass(hass) {
    const first = !this._hass;
    const language = hass.locale?.language || hass.language;
    const changed = language !== this._language;
    this._hass = hass;
    this._language = language;
    this._drawHead();
    if (first) this._load();
    else if (changed) this._draw();
  }

  get hass() {
    return this._hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this._drawHead();
  }

  _t(key, values) {
    return translate(this._language, key, values);
  }

  _drawHead() {
    const h = this._hass;
    if (!h) return;
    this.shadowRoot.querySelector("h1").textContent = this._t("title");
    this._menu.setAttribute("aria-label", this._t("menu"));
    // Wie der Menüknopf von Home Assistant: nur wenn die Seitenleiste nicht ohnehin sichtbar ist
    this._menu.hidden = !(!h.kioskMode && h.auth?.external?.config?.hasSidebar !== true && (this._narrow || h.dockedSidebar === "always_hidden"));
  }

  async _load() {
    try {
      this._data = await this._hass.callWS({ type: "vzug_panel/devices" });
      this._error = null;
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._draw();
  }

  _draw() {
    if (this._error) {
      const box = this._empty("errorTitle", this._error);
      const retry = node("button", "vz-btn", this._t("retry"));
      retry.type = "button";
      retry.addEventListener("click", () => this._load());
      box.append(retry);
      return;
    }
    if (!this._data) return;
    if (!this._data.source) return void this._empty("noSourceTitle", this._t("noSourceText"));
    if (!this._data.devices.length) return void this._empty("noDevicesTitle", this._t("noDevicesText"));
    const grid = node("div", "vz-grid");
    for (const device of this._data.devices) {
      const card = node("article", "vz-card");
      card.append(node("h2", "", device.name || device.model || "V-ZUG"));
      const place = [device.model, device.area].filter(Boolean).join(" · ");
      if (place) card.append(node("p", "", place));
      if (device.sw_version) card.append(node("p", "", this._t("firmware", { version: device.sw_version })));
      grid.append(card);
    }
    this._content.replaceChildren(grid);
  }

  _empty(titleKey, text) {
    const box = node("section", "vz-empty");
    box.append(node("h2", "", this._t(titleKey)), node("p", "", text));
    this._content.replaceChildren(box);
    return box;
  }
}

if (!customElements.get("vzug-panel")) customElements.define("vzug-panel", VZugPanel);
