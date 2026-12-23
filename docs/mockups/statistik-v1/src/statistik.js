// Mockup der Statistik: a = Balken, b = Verlauf gegen den Zeitraum davor, c = nach Programm. Bausteine und Farben aus dem echten Panel.
const DAY = 864e5, HOUR = 36e5;
const NS = "http://www.w3.org/2000/svg";
const PERIODS = [["1", "1 Tag", 1], ["7", "7 Tage", 7], ["30", "30 Tage", 30], ["90", "3 Monate", 91], ["180", "6 Monate", 182], ["365", "1 Jahr", 365]];
const METRICS = [["runs", "Läufe", "sync"], ["energy", "Strom", "bolt"], ["water", "Wasser", "drop"], ["duration", "Dauer", "timer"]];
const PROGRAM = ["light-dark(#257de0,#338ced)", "light-dark(#f47230,#e76624)", "light-dark(#00b894,#00a888)", "light-dark(#8b929c,#7b828c)"];
export const CSS = `
.s-top { display: grid; gap: 10px; } .s-top .vz-seg { max-width: none; width: 100%; box-sizing: border-box; }
.s-top .vz-seg:last-child button { min-height: 44px; font-size: 14px; flex-direction: row; white-space: nowrap; padding: 0 2px; }
.s-hero { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; margin: 18px 2px 8px; min-height: 74px; }
.s-hero b { display: block; font-size: 40px; line-height: 1.1; letter-spacing: -.02em; font-weight: 650; } .s-hero b small { font-size: 20px; letter-spacing: 0; font-weight: 600; }
.s-hero span { color: var(--vz-muted); font-size: 14.5px; } .s-delta { text-align: right; flex: none; max-width: 48%; } .s-delta strong { display: block; color: var(--vz-text); font-size: 16px; font-weight: 600; }
.s-plot { position: relative; touch-action: pan-y; cursor: crosshair; user-select: none; -webkit-user-select: none; } .s-plot svg { display: block; width: 100%; overflow: visible; }
.s-plot text { fill: var(--vz-muted); font-size: 12.5px; font-variant-numeric: tabular-nums; } .s-grid line { stroke: var(--vz-line); } .s-base { stroke: color-mix(in srgb, var(--vz-text) 30%, transparent) !important; }
.s-avg { stroke: var(--vz-muted); stroke-width: 1.5; stroke-dasharray: 6 4; } .s-bars g { transition: opacity .18s; } .s-bars.s-on g:not(.s-hit) { opacity: .38; }
.s-facts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-top: 18px; } .s-facts div { padding: 10px 12px; border: 1px solid var(--vz-line); border-radius: 16px; min-width: 0; } .s-facts b { display: block; font-size: 17px; } .s-facts span { display: block; color: var(--vz-muted); font-size: 13px; line-height: 1.3; }
.s-key { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 0 2px 10px; font-size: 13.5px; color: var(--vz-muted); } .s-key i { display: inline-block; vertical-align: middle; width: 18px; border-top: 3px solid var(--s); margin-right: 7px; }
.s-list { display: grid; gap: 14px; margin-top: 20px; } .s-list > div { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 5px 12px; } .s-list b { font-weight: 600; } .s-list i { display: inline-block; width: 12px; height: 12px; border-radius: 4px; background: var(--s); margin-right: 9px; vertical-align: -1px; } .s-list small { color: var(--vz-muted); font-size: 13.5px; font-weight: 400; } .s-list em { grid-column: 1 / -1; height: 8px; border-radius: 4px; background: color-mix(in srgb, var(--s) 18%, var(--vz-card)); overflow: hidden; } .s-list em::before { content: ""; display: block; height: 100%; width: calc(var(--w) * 1%); border-radius: 4px; background: var(--s); transition: width .5s cubic-bezier(.2, .9, .3, 1); }
.s-note { margin: 16px 2px 0; color: var(--vz-muted); font-size: 13.5px; }
.s-variant { display: flex; align-items: center; gap: 8px; margin-right: auto; color: var(--vz-muted); font-size: 13.5px; } .s-variant .vz-seg { width: 150px; } .s-variant .vz-seg button { min-height: 38px; font-size: 15px; }
.vz-sums > button { min-width: 0; padding: 10px 14px; border: 1px solid var(--vz-line); border-radius: 16px; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; position: relative; transition: transform .1s ease-out, background .15s; } .vz-sums > button:active, .vz-sums > button.s-press { transform: scale(.97); background: color-mix(in srgb, var(--vz-text) 8%, transparent); }
.vz-sums > button::after { content: "›"; position: absolute; right: 14px; top: 50%; translate: 0 -54%; font-size: 24px; color: var(--vz-muted); }
@media (max-width: 600px) { .vz-df:has(.s-variant) { flex-wrap: nowrap; } .s-variant + .vz-btn { flex: none !important; width: auto !important; } .s-top .vz-seg:last-child button { font-size: 12.5px; letter-spacing: -.01em; } .s-top .vz-seg:last-child { gap: 0; grid-auto-columns: auto; } .s-top .vz-seg:last-child button { padding: 0 6px; } }`;

const svg = (tag, props = {}, ...kids) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(props)) el.setAttribute(k, v); el.append(...kids); return el; };
const num = (v, d = 0) => v.toLocaleString("de", { minimumFractionDigits: d, maximumFractionDigits: d });
const clock = (m) => `${Math.floor(m / 60)}:${String(Math.round(m) % 60).padStart(2, "0")}`;
const VALUE = { runs: () => 1, energy: (e) => e.kwh, water: (e) => e.litres, duration: (e) => e.minutes };
const total = (metric, list) => { const known = list.map(VALUE[metric]).filter((v) => v !== null); const sum = known.reduce((a, b) => a + b, 0); return metric === "duration" ? (known.length ? sum / known.length : 0) : sum; };
const show = (metric, v) => ({ runs: [num(v), v === 1 ? "Lauf" : "Läufe"], energy: [num(v, 1), "kWh"], water: [num(v), "l"], duration: [clock(v), "Std."] })[metric];
const nice = (max, metric) => { const steps = metric === "duration" ? [15, 30, 60, 120] : [.1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000]; const step = steps.find((s) => max / s <= 4 && (metric !== "runs" || s >= 1)) || 5000; return { step, top: Math.max(step, Math.ceil(max / step - 1e-9) * step) }; };
const at = (d, options) => new Date(d).toLocaleDateString("de-CH", options);

function bins(period, now) {
  const start = new Date(now); start.setHours(0, 0, 0, 0);
  const day = (n) => { const d = new Date(start); d.setDate(d.getDate() + n); return +d; };
  if (period === "1") { const first = Math.floor(now / HOUR) * HOUR - 23 * HOUR; return Array.from({ length: 24 }, (_, i) => { const from = first + i * HOUR; const hour = new Date(from).getHours(); return { from, to: from + HOUR, tick: hour % 6 === 0 ? `${hour} Uhr` : "", name: `${at(from, { weekday: "long" })}, ${hour} bis ${hour + 1} Uhr` }; }); }
  if (period === "365") return Array.from({ length: 12 }, (_, i) => { const m = new Date(start.getFullYear(), start.getMonth() - 11 + i, 1); return { from: +m, to: +new Date(m.getFullYear(), m.getMonth() + 1, 1), tick: at(m, { month: "narrow" }), name: at(m, { month: "long", year: "numeric" }) }; });
  const days = { 7: 7, 30: 30, 90: 91, 180: 182 }[period], size = days > 30 ? 7 : 1, count = days / size;
  let month = -1;
  return Array.from({ length: count }, (_, i) => {
    const from = day(1 - days + i * size), to = day(1 - days + (i + 1) * size), d = new Date(from);
    const fresh = d.getMonth() !== month && d.getDate() <= 7; if (fresh) month = d.getMonth();
    const tick = days === 7 ? at(d, { weekday: "short" }) : days === 30 ? ((count - 1 - i) % 7 === 0 ? at(d, { day: "numeric", month: "numeric" }) : "") : fresh ? at(d, { month: "short" }) : "";
    return { from, to, tick, name: size === 1 ? at(d, { weekday: "long", day: "numeric", month: "long" }) : `${at(from, { day: "numeric", month: "short" })} bis ${at(to - 1, { day: "numeric", month: "short" })}` };
  });
}

// Bewegung vom gerade sichtbaren Wert aus, jederzeit umlenkbar, ohne Nachschwingen
function glide(draw) {
  let from = [], goal = [], began = 0, frame = 0, now = [];
  const step = (time) => { const x = Math.max(0, time - began) / 1000 * 11; const p = x > 9 ? 1 : 1 - (1 + x) * Math.exp(-x); now = goal.map((g, i) => (from[i] ?? 0) + (g - (from[i] ?? 0)) * p); draw(now); frame = p < 1 ? requestAnimationFrame(step) : 0; };
  return { to(next, start) { from = start || now; goal = next; began = performance.now(); cancelAnimationFrame(frame); if (matchMedia("(prefers-reduced-motion: reduce)").matches) { now = next; draw(now); } else step(began); } };
}

export function openStats({ ui, root, t, look, title, entries, now, metric: first, period: chosen = "30", variant: kind = "a", demo }) {
  const { h, tabs, button, openDialog } = ui;
  let metric = first, period = chosen, variant = kind, hit = null, pointing = false;
  const names = [...entries.reduce((m, e) => m.set(e.program, (m.get(e.program) || 0) + 1), new Map())].sort((a, b) => b[1] - a[1]).map(([n]) => n);
  const slot = (name) => Math.min(3, names.indexOf(name));
  const hero = h("div", { class: "s-hero", role: "status" }), key = h("div", { class: "s-key" }), plot = h("div", { class: "s-plot" }), rest = h("div"), note = h("p", { class: "s-note" });
  let chart = null;
  const inside = (from, to) => entries.filter((e) => e.at >= from && e.at < to);

  function head(value, text, extra) {
    const [n, unit] = show(metric, value);
    hero.replaceChildren(h("div", {}, h("b", {}, n, h("small", {}, ` ${unit}`)), h("span", {}, text)), extra || "");
  }
  function facts(list, spans) {
    const known = list.filter((e) => VALUE[metric](e) !== null);
    const values = spans.map((b) => total(metric, inside(b.from, b.to))), best = values.indexOf(Math.max(...values));
    const weeks = (spans.at(-1).to - spans[0].from) / DAY / 7;
    const top = known.length ? known.reduce((a, b) => (VALUE[metric](b) > VALUE[metric](a) ? b : a)) : null;
    const tile = (v, label) => h("div", {}, h("b", {}, v), h("span", {}, label));
    const per = metric === "duration" ? null : total(metric, list) / Math.max(1, list.length);
    const text = (v) => show(metric, v).join(" ");
    if (!known.length) return "";
    const often = names.map((n) => [n, list.filter((e) => e.program === n).length]).sort((a, b) => b[1] - a[1])[0];
    if (metric === "runs") return h("div", { class: "s-facts" }, tile(num(list.length / Math.max(1, weeks), 1), "Läufe je Woche"), tile(text(values[best]), `am meisten: ${spans[best].name}`), tile(`${often[1]}×`, often[0]));
    return h("div", { class: "s-facts" }, tile(per === null ? text(Math.min(...known.map(VALUE.duration))) : text(per), per === null ? "kürzester Lauf" : "je Lauf"), tile(text(VALUE[metric](top)), `${metric === "duration" ? "längster" : "höchster"} Lauf`), tile(String(list.length), "Läufe"));
  }
  function draw(fresh) {
    hit = null;
    const spans = bins(period, now), from = spans[0].from, list = inside(from, spans.at(-1).to), sum = total(metric, list);
    const label = PERIODS.find(([id]) => id === period)[1];
    const span = spans.at(-1).to - from, before = inside(from - span, from), old = total(metric, before);
    const base = { runs: "im Zeitraum", energy: "Strom", water: "Wasser", duration: "Dauer im Schnitt" }[metric];
    const change = period !== "365" && before.length && old ? Math.round((sum / old - 1) * 100) : null;
    const rested = () => head(sum, `${base}, ${period === "1" ? "letzte 24 Stunden" : period === "365" ? "letzte 12 Monate" : `letzte ${label}`}`, change !== null && h("div", { class: "s-delta" }, h("strong", {}, change === 0 ? "gleich viel" : `${Math.abs(change)} % ${change > 0 ? (metric === "duration" ? "länger" : "mehr") : (metric === "duration" ? "kürzer" : "weniger")}`), h("span", {}, "als davor")));
    rested();
    const unknown = metric === "duration" ? list.filter((e) => e.minutes === null).length : 0;
    note.textContent = unknown ? `Dauer bekannt bei ${list.length - unknown} von ${list.length} Läufen.` : ""; note.hidden = !unknown;

    const width = plot.clientWidth || 340, big = width > 600, left = 4, right = 44, height = big ? 330 : variant === "c" ? 200 : 250, top = 14, floor = height - 26, W = width - left - right;
    const line = variant === "b";
    const edge = Math.min(now, spans.at(-1).to);
    // b: aufgelaufener Wert, bei der Dauer der Durchschnitt bis dahin
    const N = 90, course = (items, begin, end) => Array.from({ length: N + 1 }, (_, i) => { const until = begin + (span * i) / N; return until > end + span / N ? null : total(metric, items.filter((e) => e.at <= until && e.at >= begin)); }).map((v, i, all) => (metric === "duration" && v === 0 ? all.find((x) => x) ?? 0 : v));
    const mine = line && course(list, from, edge), theirs = line && change !== null && course(before, from - span, from);
    const heights = spans.map((b) => inside(b.from, b.to));
    const values = line ? [...mine.filter((v) => v !== null), ...(theirs || [])] : heights.map((x) => total(metric, x));
    const { step, top: max } = nice(Math.max(...values, metric === "duration" ? 60 : metric === "runs" ? 2 : 0.4), metric), y = (v) => floor - (v / max) * (floor - top);
    const sameShape = !fresh && chart && chart.period === period && chart.variant === variant;
    const s = svg("svg", { height, viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": `${METRICS.find(([id]) => id === metric)[1]}, ${label}` });
    const grid = svg("g", { class: "s-grid" });
    for (let v = 0; v <= max + 1e-9; v += step) { grid.append(svg("line", { x1: left, x2: left + W, y1: Math.round(y(v)) + .5, y2: Math.round(y(v)) + .5, class: v ? "" : "s-base" }), Object.assign(svg("text", { x: width, y: y(v) + 4, "text-anchor": "end" }), { textContent: metric === "duration" ? clock(v) : num(v, step < 1 ? 1 : 0) })); }
    const slotW = W / spans.length, x = (i) => left + slotW * i;
    spans.forEach((b, i) => b.tick && grid.append(Object.assign(svg("text", { x: x(i) + slotW / 2, y: height - 6, "text-anchor": "middle" }), { textContent: b.tick })));
    s.append(grid);
    const fade = (el) => { if (sameShape || chart) el.animate?.([{ opacity: 0 }, { opacity: 1 }], { duration: 260, easing: "ease-out" }); };
    fade(grid);
    let select;
    if (!line) {
      const w = Math.min(24, Math.max(3, slotW - Math.max(2, slotW * .28))), bars = svg("g", { class: "s-bars" });
      const stacked = variant === "c" && metric !== "duration", parts = stacked ? 4 : 1;
      const values = heights.flatMap((items) => (stacked ? [0, 1, 2, 3].map((n) => total(metric, items.filter((e) => slot(e.program) === n))) : [total(metric, items)]));
      const goal = values.map((v) => (v / max) * (floor - top));
      const groups = spans.map((b, i) => { const g = svg("g"); for (let n = 0; n < parts; n += 1) g.append(svg("path", { fill: "none", style: `fill:${stacked ? PROGRAM[n] : variant === "c" ? PROGRAM[3] : "var(--c)"}` })); bars.append(g); return g; });
      const paint = (now) => groups.forEach((g, i) => {
        let bottom = floor; const last = [...Array(parts).keys()].filter((n) => now[i * parts + n] > .6).at(-1);
        for (let n = 0; n < parts; n += 1) {
          const tall = Math.max(0, now[i * parts + n]); if (tall < .6) { g.children[n].setAttribute("d", ""); continue; }
          const lift = bottom === floor ? 0 : 2, a = x(i) + (slotW - w) / 2, yb = bottom - lift, yt = Math.min(yb - 1, bottom - tall), r = n === last ? Math.min(4, w / 2, yb - yt) : 0;
          g.children[n].setAttribute("d", `M${a},${yb}V${yt + r}Q${a},${yt} ${a + r},${yt}H${a + w - r}Q${a + w},${yt} ${a + w},${yt + r}V${yb}Z`); bottom -= tall;
        }
      });
      const motion = sameShape && chart.motion && chart.parts === parts ? chart.motion : null;
      s.append(bars);
      const filled = heights.filter((x) => x.length && (metric !== "duration" || total(metric, x))).length;
      if (variant === "a" && metric === "duration" && filled > 1) { const v = Math.round(y(sum)) + .5; const a = svg("line", { class: "s-avg", x1: left, x2: left + W, y1: v, y2: v }); s.append(a); fade(a); }
      const live = motion || { painter: null, tween: null };
      if (!motion) live.tween = glide((now) => live.painter(now));
      live.painter = paint; live.tween.to(goal, motion ? undefined : goal.map(() => 0));
      select = (px) => { const i = Math.max(0, Math.min(spans.length - 1, Math.floor((px - left) / slotW))); if (i === hit) return; hit = i; bars.classList.add("s-on"); groups.forEach((g, n) => g.classList.toggle("s-hit", n === i)); const items = heights[i]; head(total(metric, items), spans[i].name, items.length ? h("div", { class: "s-delta" }, h("strong", {}, items.length === 1 ? "1 Lauf" : `${items.length} Läufe`), h("span", {}, [...new Set(items.map((e) => e.program))].slice(0, 2).join(", "))) : h("div", { class: "s-delta" }, h("span", {}, "kein Lauf"))); };
      chart = { period, variant, parts, motion: live, off: () => { bars.classList.remove("s-on"); hit = null; rested(); } };
    } else {
      const past = svg("path", { fill: "none", "stroke-width": 2, "stroke-linejoin": "round", style: "stroke:color-mix(in srgb, var(--vz-muted) 75%, transparent)" }), area = svg("path", { style: "fill:color-mix(in srgb, var(--c) 12%, transparent)" }), own = svg("path", { fill: "none", "stroke-width": 2.5, "stroke-linejoin": "round", "stroke-linecap": "round", style: "stroke:var(--c)" });
      const cross = svg("line", { y1: top, y2: floor, style: "stroke:var(--vz-muted)", visibility: "hidden" }), dot = svg("circle", { r: 5.5, style: "fill:var(--c);stroke:var(--vz-card);stroke-width:2" }), dot2 = svg("circle", { r: 4.5, style: "fill:var(--vz-muted);stroke:var(--vz-card);stroke-width:2", visibility: "hidden" });
      s.append(area, past, own, cross, dot2, dot);
      const end = mine.findLastIndex((v) => v !== null), px = (i) => left + (W * i) / N;
      const goal = [...mine.map((v) => y(v ?? mine[end])), ...(theirs || mine.map(() => 0)).map((v) => y(v))];
      const paint = (now) => { const go = (off, n) => Array.from({ length: n + 1 }, (_, i) => `${i ? "L" : "M"}${px(i)},${now[off + i]}`).join(""); own.setAttribute("d", go(0, end)); area.setAttribute("d", `${go(0, end)}L${px(end)},${floor}L${left},${floor}Z`); past.setAttribute("d", theirs ? go(N + 1, N) : ""); if (hit === null) { dot.setAttribute("cx", px(end)); dot.setAttribute("cy", now[end]); } };
      const motion = chart?.variant === "b" ? chart.motion : { tween: null }; if (!motion.tween) motion.tween = glide((now) => motion.painter(now)); const start = chart?.variant === "b" ? undefined : goal.map(() => floor); motion.painter = paint; motion.tween.to(goal, start);
      select = (where) => { const i = Math.max(0, Math.min(end, Math.round(((where - left) / W) * N))); if (i === hit) return; hit = i; for (const [el, v] of [[dot, mine[i]], [dot2, theirs?.[i]]]) { if (v === undefined) continue; el.setAttribute("visibility", "visible"); el.setAttribute("cx", px(i)); el.setAttribute("cy", y(v)); } cross.setAttribute("visibility", "visible"); cross.setAttribute("x1", px(i)); cross.setAttribute("x2", px(i)); head(mine[i], `bis ${at(from + (span * i) / N, { weekday: "short", day: "numeric", month: "long" })}`, theirs && h("div", { class: "s-delta" }, h("strong", {}, show(metric, theirs[i]).join(" ")), h("span", {}, "davor, gleich weit"))); };
      chart = { period, variant, motion, off: () => { cross.setAttribute("visibility", "hidden"); dot2.setAttribute("visibility", "hidden"); hit = null; dot.setAttribute("cx", px(end)); dot.setAttribute("cy", y(mine[end])); rested(); } };
    }
    chart.select = select;
    plot.replaceChildren(s);
    key.hidden = !line;
    if (line) key.replaceChildren(h("span", {}, h("i", { style: "--s:var(--c)" }), period === "1" ? "Letzte 24 Stunden" : period === "365" ? "Letzte 12 Monate" : `Letzte ${label}`), theirs ? h("span", {}, h("i", { style: "--s:color-mix(in srgb, var(--vz-muted) 75%, transparent)" }), "gleich lange davor") : h("span", {}, "ohne Vergleich: das Protokoll reicht ein Jahr zurück"));
    if (variant === "c") {
      const rows = [0, 1, 2, 3].map((n) => ({ n, name: n < 3 ? names[n] : "Übrige", items: list.filter((e) => slot(e.program) === n) })).filter((r) => r.items.length).map((r) => ({ ...r, v: total(metric, r.items) })).sort((a, b) => b.v - a.v);
      const most = Math.max(...rows.map((r) => r.v), .001);
      if (!sameShape || rest.firstChild?.childElementCount !== rows.length) rest.replaceChildren(h("div", { class: "s-list" }, rows.map(() => h("div", { style: "--w:0" }, h("span"), h("b"), h("em")))));
      const shown = (r) => (metric === "duration" && !r.v ? "–" : show(metric, r.v).join(" "));
      const fill = () => rows.forEach((r, i) => { const el = rest.firstChild.children[i]; el.style.cssText = `--s:${metric === "duration" ? "var(--c)" : PROGRAM[r.n]};--w:${(r.v / most) * 100}`; el.children[0].replaceChildren(metric === "duration" ? "" : h("i"), h("b", {}, r.name), h("small", {}, ` · ${r.items.length === 1 ? "1 Lauf" : `${r.items.length} Läufe`}`)); el.children[1].textContent = shown(r); });
      if (sameShape) fill(); else { rows.forEach((r, i) => rest.firstChild.children[i].children[1].append(shown(r))); requestAnimationFrame(() => requestAnimationFrame(() => rest.firstChild?.children.length === rows.length && fill())); }
    } else rest.replaceChildren(facts(list, spans));
  }
  const point = (e) => chart.select(e.clientX - plot.getBoundingClientRect().left);
  plot.addEventListener("pointerdown", (e) => { pointing = true; plot.setPointerCapture?.(e.pointerId); point(e); });
  plot.addEventListener("pointermove", (e) => { if (pointing || e.pointerType === "mouse") point(e); });
  for (const type of ["pointerup", "pointercancel", "pointerleave"]) plot.addEventListener(type, () => { pointing = false; if (hit !== null) chart.off(); });
  const big = tabs(METRICS.map(([id, label, iconName]) => ({ id, label, icon: iconName, iconName })), metric, (id) => { metric = id; draw(); });
  const small = tabs(PERIODS.map(([id, label]) => ({ id, label })), period, (id) => { period = id; draw(); });
  const pick = h("div", { class: "s-variant" }, "Variante", tabs(["a", "b", "c"].map((id) => ({ id, label: id.toUpperCase() })), variant, (id) => { variant = id; chart = null; draw(true); }));
  // Die Reiter des Panels haben immer ein Symbol; hier genügt der Text
  for (const el of [small, pick]) el.querySelectorAll("svg").forEach((x) => x.remove());
  const dialog = openDialog(root, t, { title, look, body: h("div", {}, h("div", { class: "s-top" }, big, small), hero, key, plot, rest, note), footer: [!demo && pick, button("Zurück", { onclick: () => dialog.ask() })].filter(Boolean) });
  draw(true);
  return dialog;
}
