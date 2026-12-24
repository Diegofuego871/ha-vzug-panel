// Dashboard-Karte: eine Maschine genau so, wie sie im Panel steht. Home Assistant lädt dieses Modul in seiner eigenen Oberfläche, für jeden Benutzer.
// Sie liest nur den Sensor "Dashboard-Karte" der Maschine und drückt den Knopf "Ausgeräumt". Befehle des Panels ruft erst das Fenster, das sich beim
// Antippen öffnet (window.js). Farbe, Symbol und Anzeige kommen aus den Einstellungen im Panel, die Karte selbst kennt nur die Maschine.
const V = new URL(import.meta.url).search;
const { translate } = await import(`./strings.js${V}`);

// Home Assistant lädt dieses Modul auf jeder Seite: den Rest erst, wenn eine Karte zu sehen ist
let parts;
const load = () => (parts ||= Promise.all(["styles", "ui", "tiles"].map((name) => import(`./${name}.js${V}`))).then(([{ STYLES }, , { createTile, localContext }]) => ({ STYLES, createTile, localContext })).catch(() => { parts = null; }));
const say = (hass, key) => translate(hass?.locale?.language || hass?.language || "en", key);

const TYPE = "vzug-panel-card";
const home = () => document.querySelector("home-assistant")?.hass;
// Über das Verzeichnis statt über den Namen: umbenannte Entitäten bleiben so gefunden
const entityOf = (hass, deviceId, key = "card") => Object.values(hass.entities || {}).find((e) => e.platform === "vzug_panel" && e.translation_key === key && e.device_id === deviceId)?.entity_id;
const machines = (hass) => Object.values(hass.entities || {}).filter((e) => e.platform === "vzug_panel" && e.translation_key === "card" && e.device_id);

const CARD = `
:host { display: block; height: 100%; padding: 0; container-type: inline-size; }
.vz-tile { height: 100%; }
.vz-tile h3 { font-size: 17px; }
.vz-tl .vz-sym { width: 36px; height: 36px; }
.vz-none { padding: 20px 16px; border: 1px solid var(--vz-line); border-radius: 22px; background: var(--vz-card); color: var(--vz-muted); }
@container (max-width: 290px) { .vz-ringrow { flex-direction: column; align-items: flex-start; } }`;

class VZugCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._none = document.createElement("div");
    this._none.className = "vz-none";
    this._none.hidden = true;
    this._load();
  }

  async _load() {
    if (this._loading || this._ctx) return;
    this._loading = true;
    const found = await load();
    this._loading = false;
    if (!found) return; // ohne Verbindung: der nächste Stand von Home Assistant versucht es nochmals
    this._ctx = found.localContext(() => this._hass);
    this._create = found.createTile;
    const style = document.createElement("style");
    style.textContent = found.STYLES + CARD;
    this.shadowRoot.append(style, this._none);
    this._draw();
  }

  static getConfigForm() {
    return { schema: [{ name: "device_id", required: true, selector: { device: { integration: "vzug_panel" } } }], computeLabel: () => say(home(), "cardDevice") };
  }

  static getStubConfig(hass) {
    const [first] = machines(hass);
    return { device_id: first?.device_id || "" };
  }

  setConfig(config) {
    this._config = { ...config };
    this._seen = this._known = this._entity = null;
    if (this._hass) this._draw();
  }

  set hass(hass) {
    this._hass = hass;
    this.style.colorScheme = hass.themes?.darkMode ? "dark" : "light";
    this._draw();
  }

  get hass() {
    return this._hass;
  }

  // Home Assistant ruft das bei jeder Zustandsänderung im ganzen Haus: nur bei Änderungen dieser Maschine nachführen
  _draw(force = false) {
    const hass = this._hass;
    if (!hass || !this._config) return;
    if (!this._ctx) return void this._load();
    // Das Verzeichnis bleibt dasselbe Objekt, bis sich darin etwas ändert: nur dann neu suchen
    if (hass.entities !== this._known) {
      this._known = hass.entities;
      this._entity = entityOf(hass, this._config.device_id);
    }
    const id = this._entity;
    const state = id && hass.states[id];
    const seen = [state, hass.locale, hass.language];
    if (!force && this._seen?.every((value, i) => value === seen[i])) return;
    // Texte der Knöpfe entstehen mit der Kachel: in anderer Sprache neu bauen
    if (this._tile && this._seen && (seen[1] !== this._seen[1] || seen[2] !== this._seen[2])) this._drop();
    this._seen = seen;
    const known = !!state?.attributes.display;
    this._none.hidden = known;
    if (!known) {
      this._drop();
      this._none.textContent = this._ctx.t("cardEmpty");
      return;
    }
    if (!this._tile) {
      this._tile = this._create(this._ctx, { panel: false, onAcknowledge: (el) => this._unloaded(el), onLog: (el) => this._open(el) });
      this.shadowRoot.append(this._tile.el);
    }
    this._tile.update({ ...state.attributes, options: state.attributes.display });
  }

  _drop() {
    this._tile?.el.remove();
    this._tile = null;
  }

  async _open(el) {
    // In der Vorschau des Karteneditors nicht
    if (this.preview || el.disabled) return;
    el.disabled = true;
    try {
      const { openWindow } = await import(`./window.js${V}`);
      await openWindow(() => home() || this._hass, this._config.device_id);
    } catch (err) {
      // Ohne Verbindung: der nächste Tipp versucht es nochmals
    } finally {
      el.disabled = false;
    }
  }

  async _unloaded(el) {
    const entity_id = entityOf(this._hass, this._config.device_id, "unloaded");
    if (!entity_id || el.disabled) return;
    el.disabled = true;
    try {
      await this._hass.callService("button", "press", { entity_id });
    } catch (err) {
      // Den Grund, etwa fehlende Rechte, zeigt Home Assistant selbst
    } finally {
      el.disabled = false;
    }
  }

  connectedCallback() {
    // Restzeit und Ring laufen auch ohne neuen Zustand weiter
    clearInterval(this._clock);
    this._clock = setInterval(() => this._tile && this._draw(true), 10000);
  }

  disconnectedCallback() {
    clearInterval(this._clock);
  }

  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }
}

// In der Kartenauswahl steht jede Maschine einzeln. Jeder Eintrag braucht dort einen eigenen Typ; gespeichert wird immer "custom:vzug-panel-card" mit
// der gewählten Maschine, weil Home Assistant die Vorgabe des Eintrags über seinen Typ legt.
function offer() {
  const cards = (window.customCards ||= []);
  const hass = home();
  const found = hass ? machines(hass) : [];
  const entries = found.map(({ device_id, entity_id }) => {
    const type = `${TYPE}-${device_id}`;
    const config = { type: `custom:${TYPE}`, device_id };
    if (!customElements.get(type)) customElements.define(type, class extends VZugCard { static getStubConfig() { return config; } });
    const device = hass.devices?.[device_id];
    return {
      type, name: hass.states[entity_id]?.attributes.name || device?.name_by_user || device?.name || "V-ZUG", description: say(hass, "cardText"), preview: true,
      getEntitySuggestion: (now, id) => (now.entities?.[id]?.device_id === device_id ? { config } : null),
    };
  });
  if (!entries.length) entries.push({ type: TYPE, name: "V-ZUG", description: say(hass, "cardText"), preview: false });
  // Dieselbe Liste behalten: Home Assistant merkt sich sie beim Laden
  for (let i = cards.length - 1; i >= 0; i -= 1) if (cards[i].type.startsWith(TYPE)) cards.splice(i, 1);
  cards.push(...entries);
  return found.length > 0;
}

if (!customElements.get(TYPE)) {
  customElements.define(TYPE, VZugCard);
  // Kurz nach dem Laden stehen die Maschinen noch nicht fest; später kann eine dazukommen, darum nochmals, bevor sich ein Fenster öffnet
  let tries = 0;
  const wait = () => { if (!offer() && (tries += 1) < 60) setTimeout(wait, 1000); };
  wait();
  window.addEventListener("show-dialog", offer, true);
}
