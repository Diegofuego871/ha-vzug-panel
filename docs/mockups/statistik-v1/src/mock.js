// Erfundene Läufe eines Jahres, dazu das echte Protokollfenster, dessen Summen sich hier antippen lassen
const [{ STYLES }, { ICONS }, ui, tiles, { openLog }, stats] = await Promise.all(["styles", "icons", "ui", "tiles", "log", "statistik"].map((n) => __mod(n)));
ICONS.bolt = "M7,2V13H10V22L17,10H13L17,2H7Z"; ICONS.drop = "M12,20A6,6 0 0,1 6,14C6,10 12,3.25 12,3.25C12,3.25 18,10 18,14A6,6 0 0,1 12,20Z";
const q = new URLSearchParams(location.search + location.hash.replace("#", "&"));
const dark = q.has("dark") || (!q.has("light") && matchMedia("(prefers-color-scheme: dark)").matches);
document.documentElement.classList.toggle("dark", dark);
const now = +new Date(2026, 11, 23, 20, 12);
const RealDate = Date; Date.now = () => now;
let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const PROGRAMS = [["40 °C Buntwäsche", .6, 84, 84, .52], ["30 °C Sprint", .2, 34, 32, .2], ["60 °C Kochwäsche", 1.1, 92, 135, .16], ["30 °C Wolle", .3, 58, 45, .08], ["20 °C Feinwäsche", .2, 62, 52, .04]];
const log = [];
for (let day = 364; day >= 0; day -= 1) {
  const date = new Date(2026, 11, 23 - day), holiday = day > 150 && day < 166, wd = date.getDay();
  if (holiday || rnd() > (day === 0 || day === 3 ? 1 : [.55, .12, .2, .35, .12, .1, .5][wd])) continue;
  const count = day === 0 ? 3 : 1 + Math.floor(rnd() * 2.6), winter = 1 + .16 * Math.cos((day / 365) * 2 * Math.PI);
  let hour = 8.4 + rnd() * 1.5;
  for (let i = 0; i < count; i += 1) {
    let r = rnd(), p = PROGRAMS.find((x) => (r -= x[4]) < 0) || PROGRAMS[0];
    const minutes = Math.round(p[3] * (.94 + rnd() * .14)); hour += minutes / 60 + .3 + rnd();
    const end = new RealDate(+date + hour * 36e5);
    log.push({ id: end.toISOString(), start: rnd() < .12 ? null : new RealDate(+end - minutes * 6e4).toISOString(), finished: end.toISOString(), emptied: null, program: p[0], energy: String(Math.max(.1, Math.round(p[1] * winter * (.85 + rnd() * .3) * 10) / 10)), water: String(Math.round(p[2] * (.9 + rnd() * .2))), result: "done" });
  }
}
customElements.define("vz-mock", class extends HTMLElement {});
const root = document.body.appendChild(document.createElement("vz-mock")).attachShadow({ mode: "open" });
const css = document.createElement("style"); css.textContent = STYLES + stats.CSS; root.append(css);
const local = tiles.localContext(() => ({ language: "de-CH", locale: { language: "de", time_format: "24" } }));
const device = { id: "a", name: "Waschmaschine", kind: "wash", area: "Waschküche", options: { color: "#0d9488", symbol: "auto" }, phase: "idle" };
const ctx = { ...local, root, data: () => ({ devices: [device] }), call: async () => ({ entries: log }), errorText: String, onData: () => () => {} };
await openLog(ctx, "a");
const entries = log.map((e) => ({ at: Date.parse(e.finished), program: e.program, kwh: Number(e.energy), litres: Number(e.water), minutes: e.start ? Math.round((Date.parse(e.finished) - Date.parse(e.start)) / 6e4) : null }));
const sums = root.querySelector(".vz-sums");
const open = (metric) => stats.openStats({ ui, root, t: local.t, title: device.name, look: { color: "#0d9488", symbol: "wash", where: "Statistik · Waschküche" }, entries, now, metric, variant: q.get("v") || "a", demo: q.has("demo") });
// Die vier Summen des echten Fensters werden zu Knöpfen; nach jedem Filtern neu
const arm = () => { if (sums.querySelector("div")) sums.replaceChildren(...[...sums.children].map((el, i) => ui.h("button", { type: "button", "data-metric": ["runs", "energy", "water", "duration"][i], onclick: () => open(["runs", "energy", "water", "duration"][i]) }, [...el.childNodes]))); };
arm(); new MutationObserver(arm).observe(sums, { childList: true });
root.activeElement?.blur();
window.__root = root; document.body.dataset.ready = "1";
