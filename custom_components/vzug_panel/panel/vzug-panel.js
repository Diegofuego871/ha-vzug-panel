// Panel: Kopf, Kacheln und die Verbindung zum Server. Der Server schickt bei jeder Änderung den ganzen Stand.
const V = new URL(import.meta.url).search;
const [{ translate, STRINGS }, { STYLES }, { h, icon, button, iconButton, toast }, { createTile }, { openSettings }, { openRoutines }] = await Promise.all(
  ["strings", "styles", "ui", "tiles", "settings-dialog", "routines"].map((name) => import(`./${name}.js${V}`)));

const RETRY = 5000;
// Hinzufügen geschieht im Dialog von Home Assistant: Zugangsdaten kommen so nie ins Panel
const ADD_URL = "/config/integrations/dashboard/add?domain=vzug_panel";

class VZugPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tiles = new Map();
    this._listeners = new Set();
    this._menu = iconButton("menu", "", () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })), { extra: "vz-menu", hidden: true });
    this._routines = iconButton("flow", "", () => openRoutines(this._ctx), { extra: "vz-routines", hidden: true });
    this._add = h("a", { class: "vz-ib vz-add", href: ADD_URL, target: "_top", hidden: true }, icon("plus"));
    this._title = h("h1");
    this._content = h("main", { class: "vz-content" });
    const style = document.createElement("style");
    style.textContent = STYLES;
    this.shadowRoot.append(style, h("header", { class: "vz-head" }, this._menu, this._title, h("span", { class: "vz-headacts" }, this._add, this._routines)), this._content);
    const t = (key, values) => translate(this._language, key, values);
    this._ctx = {
      t,
      root: this.shadowRoot,
      hass: () => this._hass,
      data: () => this._data,
      call: (type, values = {}) => this._hass.callWS({ type: `vzug_panel/${type}`, ...values }),
      errorText: (err) => t(`err_${err?.code}` in STRINGS.en ? `err_${err.code}` : "err_unknown"),
      onData: (listener) => { this._listeners.add(listener); return () => this._listeners.delete(listener); },
      number: (value) => value.replace(".", (1.5).toLocaleString(this._language).charAt(1)),
      format: () => {
        const l = this._hass.locale || {};
        // Format und Zeitzone aus dem Profil des Benutzers in Home Assistant
        return { locale: { tag: this._language, hour12: l.time_format === "12" ? true : l.time_format === "24" ? false : undefined }, timeZone: l.time_zone === "server" ? this._hass.config?.time_zone : undefined };
      },
      // Knopf während eines Aufrufs sperren (kein doppeltes Speichern), Fehler anzeigen; true bei Erfolg
      busy: async (el, action) => {
        if (el?.disabled) return false;
        if (el) el.disabled = true;
        try {
          await action();
          return true;
        } catch (err) {
          toast(this.shadowRoot, this._ctx.errorText(err), true);
          return false;
        } finally {
          if (el) el.disabled = false;
        }
      },
    };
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
    this._clock = setInterval(() => this._data && this._patch(), 10000);
    if (this._hass) this._subscribe();
  }

  disconnectedCallback() {
    clearInterval(this._clock);
    clearTimeout(this._retry);
    this._unsubscribe?.();
    this._unsubscribe = null;
  }

  set hass(hass) {
    const language = hass.locale?.language || hass.language;
    const changed = this._language && language !== this._language;
    this._hass = hass;
    this._language = language;
    this._drawHead();
    if (this.isConnected) this._subscribe();
    if (changed) {
      this._tiles.clear();
      this._draw();
    }
  }

  get hass() {
    return this._hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this._drawHead();
  }

  _drawHead() {
    const hass = this._hass;
    if (!hass) return;
    const { t } = this._ctx;
    this._title.textContent = t("title");
    for (const [el, key] of [[this._menu, "menu"], [this._add, "connect"], [this._routines, "routines"]]) {
      el.setAttribute("aria-label", t(key));
      el.title = t(key);
    }
    // Wie der Menüknopf von Home Assistant: nur wenn die Seitenleiste nicht ohnehin sichtbar ist
    this._menu.hidden = !(!hass.kioskMode && hass.auth?.external?.config?.hasSidebar !== true && (this._narrow || hass.dockedSidebar === "always_hidden"));
  }

  // Einmal abonnieren; nach einem Verbindungsabbruch erneuert Home Assistant das Abonnement selbst
  async _subscribe() {
    if (this._unsubscribe || this._subscribing) return;
    this._subscribing = true;
    clearTimeout(this._retry);
    try {
      const stop = await this._hass.connection.subscribeMessage((data) => {
        this._data = data;
        this._error = null;
        this._draw();
      }, { type: "vzug_panel/subscribe" });
      if (this.isConnected) this._unsubscribe = stop;
      else stop();
    } catch (err) {
      this._error = err;
      this._draw();
      if (this.isConnected) this._retry = setTimeout(() => this._subscribe(), RETRY);
    }
    this._subscribing = false;
  }

  _draw() {
    const { t } = this._ctx;
    this._add.hidden = this._routines.hidden = !!this._error || !this._data?.devices.length;
    if (this._error) return void this._empty("errorTitle", this._ctx.errorText(this._error), button(t("retry"), { primary: true, onclick: () => this._subscribe() }));
    if (!this._data) return;
    if (!this._data.devices.length) return void this._empty("noDevicesTitle", t("noDevicesText"), h("a", { class: "vz-btn vz-primary", href: ADD_URL, target: "_top" }, t("connect")));
    this._patch();
    for (const listener of this._listeners) listener();
  }

  _patch() {
    if (this._error || !this._data.devices.length) return;
    if (!this._grid?.isConnected) this._content.replaceChildren(this._grid = h("div", { class: "vz-grid" }));
    const ids = this._data.devices.map((d) => d.id);
    for (const [id, tile] of this._tiles) if (!ids.includes(id)) { tile.el.remove(); this._tiles.delete(id); }
    for (const device of this._data.devices) {
      if (!this._tiles.has(device.id)) {
        this._tiles.set(device.id, createTile(this._ctx, {
          onSettings: () => openSettings(this._ctx, device.id),
          onAcknowledge: (el) => this._ctx.busy(el, () => this._ctx.call("acknowledge", { device_id: device.id })),
        }));
      }
      this._tiles.get(device.id).update(device);
    }
    // Nur bei geänderter Reihenfolge umhängen: Umhängen startet Animationen neu
    const wanted = ids.map((id) => this._tiles.get(id).el);
    if (wanted.length !== this._grid.children.length || wanted.some((el, i) => this._grid.children[i] !== el)) this._grid.replaceChildren(...wanted);
  }

  _empty(titleKey, text, action) {
    this._content.replaceChildren(h("section", { class: "vz-empty" }, h("h2", {}, this._ctx.t(titleKey)), h("p", {}, text), action));
  }
}

if (!customElements.get("vzug-panel")) customElements.define("vzug-panel", VZugPanel);
