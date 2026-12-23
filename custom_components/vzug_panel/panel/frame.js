// Vorbereitung des iframe-Dokuments, in dem das Panel läuft (Vorbild: Alarmageddon).

// Farben und Schrift, die das Panel per var(--...) nutzt. CSS-Variablen erben nicht über die Dokumentgrenze eines iframes; ohne diese Übernahme wäre
// das Panel auch im dunklen Design hell.
export const THEME_VARS = [
  "--primary-background-color",
  "--secondary-background-color",
  "--card-background-color",
  "--primary-text-color",
  "--secondary-text-color",
  "--disabled-text-color",
  "--divider-color",
  "--error-color",
  "--warning-color",
  "--primary-color",
  "--accent-color",
  "--success-color",
  "--ha-font-family-body",
  "--paper-font-body1_-_font-family",
];

// Alle Module gleichzeitig anfordern: sie importieren einander der Reihe nach, sonst holte der Browser eine Datei nach der anderen.
// Neue Datei unter panel/: hier eintragen (tests/test_panel.py prüft die Liste).
export const MODULES = ["vzug-panel", "strings", "styles", "icons", "ui", "drum", "tiles", "settings-dialog", "routines", "content", "flow", "flow-all", "device-dialog", "log", "stats", "order", "egg"];

// Gleicher Cache-Buster wie am Einstieg (?v=...), damit nach einem Update nie eine alte Datei zum neuen Einstieg geladen wird
export function preload(doc, base, search) {
  for (const name of MODULES) {
    const link = doc.createElement("link");
    link.rel = "modulepreload";
    link.href = new URL(`./${name}.js${search}`, base).href;
    doc.head.appendChild(link);
  }
}

// Werte am iframe-Element im Elternfenster lesen statt am <html>: dort sind alle Variablen aufgelöst, die Home Assistant entlang des Pfads bis zum
// Panel setzt.
export function syncTheme(win) {
  let cs;
  try {
    const source = win.frameElement || win.parent.document.documentElement;
    cs = win.parent.getComputedStyle(source);
  } catch (err) {
    return;
  }
  const style = win.document.documentElement.style;
  for (const name of THEME_VARS) {
    const value = cs.getPropertyValue(name).trim();
    if (value) style.setProperty(name, value);
    else style.removeProperty(name);
  }
  // Native Bedienelemente (Auswahllisten, Suchfeld) passend hell/dunkel.
  style.colorScheme = cs.colorScheme || "";
}

// Ein Designwechsel in Home Assistant ändert Attribute am <html> des Elternfensters: der Beobachter übernimmt ihn sofort, das Intervall fängt alles
// andere ab
export function watchTheme(win) {
  syncTheme(win);
  setInterval(() => syncTheme(win), 5000);
  try {
    const observer = new MutationObserver(() => syncTheme(win));
    observer.observe(win.parent.document.documentElement, { attributes: true, attributeFilter: ["style", "class"] });
    win.addEventListener("pagehide", () => observer.disconnect());
  } catch (err) {
    // Ohne Zugriff aufs Elternfenster bleibt es beim Intervall.
  }
}
