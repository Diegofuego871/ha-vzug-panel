// Panel: Kopf, Kacheln und die Verbindung zum Server. Der Server schickt bei jeder Änderung den ganzen Stand.
const V = new URL(import.meta.url).search;
const [{ STYLES }, { LOGO }, { h, icon, button, iconButton }, { createTile }, { panelContext }, { openSettings }, { openRoutines }, { openDevice }, { openLog }, { sorter }] = await Promise.all(
  ["styles", "icons", "ui", "tiles", "context", "settings-dialog", "routines", "device-dialog", "log", "order"].map((name) => import(`./${name}.js${V}`)));

const RETRY = 5000;
// Hinzufügen geschieht im Dialog von Home Assistant: Zugangsdaten kommen so nie ins Panel
const ADD_URL = "/config/integrations/dashboard/add?domain=vzug_panel";

class VZugPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tiles = new Map();
    this._frames = new Map();
    this._headed = null; // Sprache, in der der Kopf beschriftet ist
    this._menu = iconButton("menu", "", () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })), { extra: "vz-menu", hidden: true });
    this._routines = iconButton("flow", "", () => openRoutines(this._ctx), { extra: "vz-routines", hidden: true });
    this._add = h("a", { class: "vz-ib vz-add", href: ADD_URL, target: "_top", hidden: true }, icon("plus"));
    this._order = iconButton("order", "", () => this._setOrdering(true), { extra: "vz-order", hidden: true });
    this._ready = button("", { iconName: "check", primary: true, extra: "vz-ready", hidden: true, onclick: () => this._setOrdering(false) });
    this._logo = h("span", { class: "vz-logo", onclick: () => this._tapLogo() });
    this._logo.innerHTML = LOGO; // feste Grafik
    this._title = h("h1", { class: "vz-title" });
    this._taps = [];
    this._content = h("main", { class: "vz-content" });
    this._list = h("div", { class: "vz-areas" });
    this._sorter = sorter(this._content, (tiles) => this._saveOrder(tiles));
    this._areaSorter = sorter(this._content, (frames) => this._saveAreas(frames));
    const style = document.createElement("style");
    style.textContent = STYLES;
    this.shadowRoot.append(style, h("header", { class: "vz-head" }, this._menu, this._logo, this._title, h("span", { class: "vz-headacts" }, this._order, this._add, this._routines, this._ready)), this._content);
    this._ctx = panelContext({ root: this.shadowRoot, hass: () => this._hass, data: () => this._data });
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

  // Dreimal schnell auf das Icon: Easter Egg (egg.js)
  async _tapLogo() {
    const now = performance.now();
    this._taps = [...this._taps.filter((at) => now - at < 1200), now];
    if (this._taps.length < 3 || this._egg || this._ordering || !this._data) return;
    this._taps = [];
    this._egg = () => {};
    const { startEgg } = await import(`./egg.js${V}`);
    const { t } = this._ctx;
    if (this.isConnected) this._egg = startEgg({ root: this.shadowRoot, content: this._content, name: "V-ZUG Panel", version: t("version", { version: this._data.version }), onEnd: () => { this._egg = null; } });
    else this._egg = null;
  }

  disconnectedCallback() {
    this._egg?.();
    this._sorter.cancel();
    this._areaSorter.cancel();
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
    this._ctx.hassChanged();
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
    // Wie der Menüknopf von Home Assistant: nur wenn die Seitenleiste nicht ohnehin sichtbar ist
    this._menu.hidden = !(!hass.kioskMode && hass.auth?.external?.config?.hasSidebar !== true && (this._narrow || hass.dockedSidebar === "always_hidden"));
    // Home Assistant setzt hass bei jeder Änderung im ganzen Haus: Texte nur in anderer Sprache neu setzen
    if (this._headed === this._language) return;
    this._headed = this._language;
    const { t } = this._ctx;
    this._title.textContent = t("title");
    for (const [el, key] of [[this._menu, "menu"], [this._order, "order"], [this._add, "connect"], [this._routines, "routines"]]) {
      el.setAttribute("aria-label", t(key));
      el.title = t(key);
    }
    this._ready.lastChild.textContent = t("orderDone");
  }

  // Einmal abonnieren; nach einem Verbindungsabbruch erneuert Home Assistant das Abonnement selbst
  async _subscribe() {
    if (this._unsubscribe || this._subscribing) return;
    this._subscribing = true;
    clearTimeout(this._retry);
    try {
      const stop = await this._hass.connection.subscribeMessage((data) => {
        // Andere Rechte: andere Knöpfe auf den Kacheln
        if (this._data && this._data.admin !== data.admin) { this._tiles.clear(); this._sorter.cancel(); this._areaSorter.cancel(); }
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
    this._drawActions();
    if (this._error) return void this._empty("errorTitle", this._ctx.errorText(this._error), button(t("retry"), { primary: true, onclick: () => this._subscribe() }));
    if (!this._data) return;
    if (!this._data.devices.length) return void this._empty("noDevicesTitle", t(this._data.admin ? "noDevicesText" : "noDevicesReader"), this._data.admin && h("a", { class: "vz-btn vz-primary", href: ADD_URL, target: "_top" }, t("connect")));
    this._patch();
    this._ctx.changed();
  }

  // Rahmen sind die Bereiche von Home Assistant; der Server schickt die Geräte schon in der Reihenfolge der Bereiche
  _areas() {
    const areas = new Map();
    for (const device of this._data?.devices || []) {
      const id = device.area_id || "";
      if (!areas.has(id)) areas.set(id, { id, name: device.area, devices: [] });
      areas.get(id).devices.push(device);
    }
    return [...areas.values()];
  }

  _drawActions() {
    // Benutzer ohne Administratorrechte schauen nur zu; der Server lehnte jede Änderung ohnehin ab
    const none = !!this._error || !this._data?.devices.length || !this._data.admin;
    const areas = none ? [] : this._areas();
    const sortable = areas.length > 1 || areas.some((area) => area.devices.length > 1);
    if (!sortable) this._ordering = false;
    this._ready.hidden = !this._ordering;
    this._order.hidden = !sortable || !!this._ordering;
    this._add.hidden = this._routines.hidden = none || !!this._ordering;
    this._content.classList.toggle("vz-ordering", !!this._ordering);
  }

  _setOrdering(on) {
    this._ordering = on;
    this._drawActions();
    (on ? this._ready : this._order).focus();
  }

  async _saveOrder(tiles) {
    const ids = tiles.map((el) => [...this._tiles].find(([, tile]) => tile.el === el)[0]);
    const before = this._data.devices;
    const sorted = ids.map((id) => before.find((d) => d.id === id));
    // Sofort übernehmen: bis zur Antwort des Servers spränge die Kachel sonst zurück
    this._data.devices = before.map((d) => (ids.includes(d.id) ? sorted.shift() : d));
    const data = this._data;
    this._saving = (this._saving || 0) + 1;
    const ok = await this._ctx.busy(null, () => this._ctx.call("save_order", { device_ids: ids }));
    this._saving -= 1;
    if (!ok && this._data === data) data.devices = before;
    this._patch();
  }

  async _saveAreas(frames) {
    const ids = frames.map((el) => [...this._frames].find(([, frame]) => frame.el === el)[0]);
    const data = this._data;
    const before = data.devices;
    const of = (d) => d.area_id || "";
    // Ein Gerät, das inzwischen in einen neuen Bereich kam, bleibt dabei
    data.devices = [...ids.flatMap((id) => before.filter((d) => of(d) === id)), ...before.filter((d) => !ids.includes(of(d)))];
    this._saving = (this._saving || 0) + 1;
    const ok = await this._ctx.busy(null, () => this._ctx.call("save_areas", { area_ids: ids }));
    this._saving -= 1;
    if (!ok && this._data === data) data.devices = before;
    this._patch();
  }

  _patch() {
    if (this._error || !this._data.devices.length) return;
    const { t } = this._ctx;
    const ids = this._data.devices.map((d) => d.id);
    for (const [id, tile] of this._tiles) if (!ids.includes(id)) { if (this._sorter.dragging) this._sorter.cancel(); tile.el.remove(); this._tiles.delete(id); }
    for (const device of this._data.devices) {
      if (!this._tiles.has(device.id)) {
        this._tiles.set(device.id, createTile(this._ctx, {
          readonly: !this._data.admin,
          onSettings: () => openSettings(this._ctx, device.id),
          onLog: (el) => this._ctx.busy(el, () => openLog(this._ctx, device.id)),
          onDevice: () => openDevice(this._ctx, device.id),
          onAcknowledge: (el) => this._ctx.busy(el, () => this._ctx.call("acknowledge", { device_id: device.id })),
          onGrab: this._sorter.grab,
          onKey: this._sorter.key,
        }));
      }
      this._tiles.get(device.id).update(device);
    }
    // Beim Ziehen und bis alles gespeichert ist nichts umhängen: ein Zwischenstand des Servers risse sonst die Kachel aus der Hand oder dem Griff den Fokus weg
    if (this._sorter.dragging || this._areaSorter.dragging || this._saving) return;
    const focused = this.shadowRoot.activeElement;
    const areas = this._areas();
    const framed = areas.some((area) => area.id);
    for (const id of this._frames.keys()) if (!areas.some((area) => area.id === id)) this._frames.delete(id);
    // Nur bei geänderter Reihenfolge umhängen: Umhängen startet Animationen neu
    const arrange = (parent, wanted) => {
      if (wanted.length !== parent.children.length || wanted.some((el, i) => parent.children[i] !== el)) parent.replaceChildren(...wanted);
    };
    for (const area of areas) {
      if (!this._frames.has(area.id)) {
        const title = h("h2");
        const link = h("a", { class: "vz-btn", target: "_top" });
        const grid = h("div", { class: "vz-grid" });
        const grip = iconButton("drag", "", null, { extra: "vz-move", "data-key": "movearea", onpointerdown: (e) => this._areaSorter.grab(e, el, { fold: true }), onkeydown: (e) => this._areaSorter.key(e, el) });
        const el = h("section", {}, h("div", { class: "vz-fh" }, title, link, grip), grid);
        this._frames.set(area.id, { title, link, grid, grip, el });
      }
      const frame = this._frames.get(area.id);
      frame.el.className = framed ? "vz-frame" : "";
      frame.title.parentElement.hidden = !framed;
      frame.title.textContent = area.name || t("noArea");
      frame.grip.hidden = !this._data.admin || areas.length < 2;
      frame.grip.setAttribute("aria-label", t("moveOf", { name: frame.title.textContent }));
      frame.grip.title = t("moveHint");
      frame.link.hidden = !!area.id || !this._data.admin;
      frame.link.textContent = t("chooseArea");
      frame.link.href = `/config/devices/device/${area.devices[0].id}`;
      arrange(frame.grid, area.devices.map((d) => this._tiles.get(d.id).el));
    }
    arrange(this._list, areas.map((area) => this._frames.get(area.id).el));
    arrange(this._content, [this._list]);
    if (focused?.isConnected && focused !== this.shadowRoot.activeElement) focused.focus({ preventScroll: true });
  }

  _empty(titleKey, text, action) {
    this._content.replaceChildren(h("section", { class: "vz-empty" }, h("h2", {}, this._ctx.t(titleKey)), h("p", {}, text), action || null));
  }
}

if (!customElements.get("vzug-panel")) customElements.define("vzug-panel", VZugPanel);
