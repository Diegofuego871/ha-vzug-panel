// Einstieg des eigenen Panels (Vorbild: Alarmageddon 2.0.0). Home Assistant legt ein iframe an, lädt dieses Modul darin und erzeugt danach
// <vzug-panel>; hass, narrow, route und panel setzt es als Eigenschaften, bei jeder Änderung neu.
// Setzt es sie, bevor das Element definiert ist, holt connectedCallback das nach.
const V = new URL(import.meta.url).search;
const { preload, watchTheme } = await import(`./frame.js${V}`);

// Das Dokument scrollt nie selbst, nur .vz-content im Panel
const style = document.createElement("style");
style.textContent = `
  html, body { height: 100%; margin: 0; overflow: hidden; background: var(--primary-background-color, #fff); }
  vzug-panel { height: 100%; }
`;
document.head.appendChild(style);
watchTheme(window);
preload(document, import.meta.url, V);
await import(`./vzug-panel.js${V}`);
