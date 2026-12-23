// Texte des Panels: Englisch ist Grundsprache und Rückfall, Deutsch bei "de" und "de-*". Beide Sprachen haben dieselben Schlüssel (Test).
export const STRINGS = {
  en: {
    title: "V-ZUG",
    menu: "Open menu",
    noSourceTitle: "V-ZUG integration not set up",
    noSourceText: "The panel shows the appliances of the V-ZUG integration (siku2/hass-vzug). Set it up first, then your appliances appear here.",
    noDevicesTitle: "No appliances found",
    noDevicesText: "The V-ZUG integration is set up but has no active appliances.",
    errorTitle: "Appliances could not be loaded",
    retry: "Try again",
    firmware: "Firmware {version}",
  },
  de: {
    title: "V-ZUG",
    menu: "Menü öffnen",
    noSourceTitle: "Integration V-ZUG nicht eingerichtet",
    noSourceText: "Das Panel zeigt die Geräte der Integration V-ZUG (siku2/hass-vzug). Richte zuerst diese ein, dann erscheinen deine Geräte hier.",
    noDevicesTitle: "Keine Geräte gefunden",
    noDevicesText: "Die Integration V-ZUG ist eingerichtet, hat aber keine aktiven Geräte.",
    errorTitle: "Geräte konnten nicht geladen werden",
    retry: "Erneut versuchen",
    firmware: "Firmware {version}",
  },
};

export function translate(language, key, values = {}) {
  const lang = /^de(-|$)/i.test(language || "") ? "de" : "en";
  return STRINGS[lang][key].replace(/\{(\w+)\}/g, (_match, name) => values[name] ?? "");
}
