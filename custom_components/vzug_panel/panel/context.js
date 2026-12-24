// Was jedes Fenster braucht: Texte, Stand, Befehle, Fehler. Gleich im Panel und über einer Dashboard-Karte (window.js).
const V = new URL(import.meta.url).search;
const [{ STRINGS }, { toast }, { localContext }] = await Promise.all(["strings", "ui", "tiles"].map((name) => import(`./${name}.js${V}`)));

// hass und data sind Funktionen: beide sind bei jeder Änderung neu
export function panelContext({ root, hass, data }) {
  const local = localContext(hass);
  const { t } = local;
  const [listeners, watchers] = [new Set(), new Set()];
  const join = (set) => (listener) => { set.add(listener); return () => set.delete(listener); };
  const ctx = {
    ...local, root, hass, data,
    call: (type, values = {}) => hass().callWS({ type: `vzug_panel/${type}`, ...values }),
    // Eigene Fehler einer Entität kommen als "home_assistant_error" mit ihrem Schlüssel
    errorText: (err) => {
      const key = `err_${err?.translation_domain === "vzug_panel" ? err.translation_key : err?.code}`;
      return t(key in STRINGS.en ? key : "err_unknown", err?.translation_placeholders || {});
    },
    onData: join(listeners),
    onHass: join(watchers),
    changed: () => { for (const listener of listeners) listener(); },
    hassChanged: () => { for (const listener of watchers) listener(); },
    // Knopf während eines Aufrufs sperren (kein doppeltes Speichern), Fehler anzeigen; true bei Erfolg
    busy: async (el, action) => {
      if (el?.disabled) return false;
      if (el) el.disabled = true;
      try {
        await action();
        return true;
      } catch (err) {
        toast(root, ctx.errorText(err), true);
        return false;
      } finally {
        if (el) el.disabled = false;
      }
    },
  };
  return ctx;
}
