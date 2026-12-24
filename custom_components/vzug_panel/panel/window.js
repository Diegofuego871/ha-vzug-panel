// Das Protokoll über einem Dashboard, geöffnet von einer Karte (Wunsch des Nutzers). Dasselbe Fenster wie im Panel, für jeden Benutzer; das Zahnrad
// darin sehen nur Administratoren, und der Server prüft jeden Befehl selbst.
// Es hängt am Dokument statt an der Karte: sonst schlösse es sich, wenn Home Assistant die Karte neu zeichnet, und jeder Tipp darin träfe auch die Karte.
const V = new URL(import.meta.url).search;
const [{ STYLES }, { panelContext }, { openLog }] = await Promise.all(["styles", "context", "log"].map((name) => import(`./${name}.js${V}`)));

export async function openWindow(hass, deviceId) {
  const host = document.createElement("div");
  const root = host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = `${STYLES}\n:host { display: contents; }`;
  root.append(style);
  host.style.colorScheme = hass().themes?.darkMode ? "dark" : "light";
  document.body.append(host);

  let data;
  let stop;
  let gone = false;
  const end = () => {
    if (gone) return;
    gone = true;
    window.removeEventListener("popstate", end);
    window.removeEventListener("location-changed", end);
    stop?.();
    host.remove();
  };
  const ctx = panelContext({ root, hass, data: () => data });
  let dialog;
  await ctx.busy(null, async () => {
    // Der erste Stand kommt gleich nach dem Abonnieren
    await new Promise((ok, fail) => {
      hass().connection.subscribeMessage((next) => { data = next; ok(); ctx.changed(); }, { type: "vzug_panel/subscribe" }).then((unsubscribe) => { stop = unsubscribe; if (gone) stop(); }, fail);
    });
    dialog = await openLog(ctx, deviceId, { onClose: end });
  });
  if (!dialog) return void setTimeout(end, 8000); // so lange steht der Hinweis auf den Fehler
  // Damit das Zahnrad sofort öffnet
  if (data.admin) import(`./settings-dialog.js${V}`).catch(() => {});
  // Zurück oder eine andere Seite: das Fenster gehört zu diesem Dashboard
  window.addEventListener("popstate", end);
  window.addEventListener("location-changed", end);
}
