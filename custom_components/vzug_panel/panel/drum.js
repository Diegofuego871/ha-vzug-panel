// Grafik einer Maschine als SVG. Enthält nur feste Werte, nie Text des Nutzers. Bewegt wird sie allein über Klassen (styles.js).
let count = 0;

const HOLES = [[66, 18], [50, 14], [33, 9]].flatMap(([r, n]) =>
  Array.from({ length: n }, (_x, i) => {
    const a = (i / n) * 2 * Math.PI;
    return `<circle cx="${(100 + r * Math.cos(a)).toFixed(1)}" cy="${(100 + r * Math.sin(a)).toFixed(1)}" r="2.6"/>`;
  })).join("");
const CLOTHES = [
  ["#f97362", 92, 150, "M-20 0C-22-14-6-19 4-14 16-18 25-6 19 5 14 17-14 15-20 0Z", 0],
  ["#60a5fa", 116, 146, "M-17-3C-13-17 8-18 15-8 24 1 12 15-1 13-14 15-21 8-17-3Z", -0.27],
  ["#fde68a", 102, 158, "M-19 2C-17-11 1-13 10-9 22-6 20 9 8 11-5 14-20 13-19 2Z", -0.52],
  ["#c4b5fd", 84, 144, "M-14-2C-9-14 11-13 14-2 15 11-6 15-14-2Z", -0.77],
].map(([color, x, y, path, phase]) =>
  `<g class="vz-cloth" style="transform-origin:${x}px ${y}px;--p:${phase}"><path d="${path}" transform="translate(${x} ${y})" fill="${color}"/>` +
  `<path d="M-9-4q8 5 17-1" transform="translate(${x} ${y})" fill="none" stroke="rgba(0,0,0,.2)" stroke-width="2" stroke-linecap="round"/></g>`).join("");
const WATER = '<g class="vz-water"><path d="M0 128q20-9 40 0t40 0 40 0 40 0 40 0 40 0 40 0V210H0Z" fill="#38bdf8" opacity=".42"/></g>' +
  [[70, 160], [100, 170], [128, 162]].map(([x, y], i) => `<circle class="vz-bubble" cx="${x}" cy="${y}" r="${3 + i}" fill="#fff" opacity="0" style="animation-delay:${i * 0.8}s"/>`).join("");
const RACK = (off) => `<g stroke="#cbd5e1" stroke-width="5" stroke-linecap="round" opacity="${off ? 0.35 : 0.9}">${[56, 74, 92, 110, 128, 146].map((x) => `<path d="M${x} 56V92"/>`).join("")}<path d="M44 100H156" stroke-width="3"/></g>` +
  '<g class="vz-spin" style="transform-origin:100px 130px"><path d="M56 130H144" stroke="#94a3b8" stroke-width="9" stroke-linecap="round"/><circle cx="100" cy="130" r="9" fill="#e2e8f0"/></g>';
const FAN = (off) => `<g class="vz-spin">${[0, 60, 120, 180, 240, 300].map((a) => `<path d="M100 100C92 80 98 62 114 56 118 74 114 90 100 100Z" fill="#dbe4ea" opacity="${off ? 0.3 : 0.7}" transform="rotate(${a} 100 100)"/>`).join("")}<circle cx="100" cy="100" r="9" fill="#e2e8f0"/></g>`;

// kind: wash | dry | dish | other, off: ausgeschaltet (dunkel und leer)
export function drum(kind, off) {
  const id = `vz${(count += 1)}`;
  const square = kind === "dish" || kind === "other";
  const warm = kind === "dry" || kind === "other";
  const [light, dark] = off ? ["#3b484f", "#1b252a"] : warm ? ["#8a6a4c", "#3e2c1d"] : ["#6f8894", "#263840"];
  const defs = `<defs><radialGradient id="${id}b"><stop offset="0" stop-color="${light}"/><stop offset="1" stop-color="${dark}"/></radialGradient>` +
    `<linearGradient id="${id}r" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f8fafc"/><stop offset=".5" stop-color="#aeb9c1"/><stop offset="1" stop-color="#e8edf0"/></linearGradient>` +
    `<clipPath id="${id}c"><circle cx="100" cy="100" r="78"/></clipPath></defs>`;
  const body = square
    ? `<rect x="22" y="22" width="156" height="156" rx="34" fill="url(#${id}r)"/><rect x="31" y="31" width="138" height="138" rx="27" fill="#16242b"/><rect x="36" y="36" width="128" height="128" rx="23" fill="url(#${id}b)"/>${kind === "dish" ? RACK(off) : FAN(off)}`
    : `<circle cx="100" cy="100" r="97" fill="url(#${id}r)"/><circle cx="100" cy="100" r="82" fill="#16242b"/><g clip-path="url(#${id}c)">` +
      `<g class="vz-spin"><circle cx="100" cy="100" r="78" fill="url(#${id}b)"/><g fill="#0b1417" opacity=".55">${HOLES}</g>${[0, 120, 240].map((a) => `<path d="M94 26h12l-3 24h-6Z" fill="#dbe4ea" opacity=".75" transform="rotate(${a} 100 100)"/>`).join("")}</g>` +
      `${off ? "" : CLOTHES}${kind === "wash" && !off ? WATER : ""}</g><path d="M48 66A62 62 0 0 1 92 38" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" opacity=".4"/>`;
  return `<svg viewBox="0 0 200 200" aria-hidden="true">${defs}${body}</svg>`;
}
