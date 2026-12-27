// Statistik einer Maschine über dem Protokoll: Läufe, Strom, Wasser und Dauer als Balken je Stunde, Tag, Woche oder Monat (Entscheid "Statistik A").
const V = new URL(import.meta.url).search;
const [{ h, button, tabs, openDialog }] = await Promise.all(["ui"].map((name) => import(`./${name}.js${V}`)));

const MINUTE = 60000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;
const PERIODS = [1, 7, 30, 90, 180, 365];
const METRICS = { runs: "sync", energy: "bolt", water: "water", duration: "timer" };
const STEPS = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000];
const HOURS = [15, 30, 60, 120, 240, 480];
// Abgebrochene Läufe zählen, ihre Dauer sagt aber nichts
const VALUE = { runs: () => 1, energy: (e) => e.kwh, water: (e) => e.litres, duration: (e) => (e.result === "done" ? e.minutes : null) };

const svg = (tag, props = {}, ...children) => {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(props)) el.setAttribute(key, value);
  el.append(...children);
  return el;
};
const clock = (minutes) => `${Math.floor(Math.round(minutes) / 60)}:${String(Math.round(minutes) % 60).padStart(2, "0")}`;

// Die Uhr an der Wand als UTC: so bleibt ein Tag auch bei der Zeitumstellung ein Tag, und die Zeitzone des Profils gilt überall
const wallOf = (timeZone) => {
  let format = null;
  return (time) => {
    if (Number.isNaN(time)) return NaN;
    // Nur für einen Durchgang behalten: die Zeitzone des Geräts kann wechseln
    if (!format) {
      format = new Intl.DateTimeFormat("sv", { timeZone, year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric" });
      queueMicrotask(() => { format = null; });
    }
    return Date.parse(`${format.format(time).replace(" ", "T")}Z`);
  };
};

// Abschnitte eines Zeitraums, der letzte enthält jetzt
export function binsOf(period, now, tag, hour12) {
  const say = (time, options) => new Date(time).toLocaleDateString(tag, { timeZone: "UTC", ...options });
  const hour = (time) => new Date(time).toLocaleTimeString(tag, { timeZone: "UTC", hour: "numeric", hour12 });
  const today = Math.floor(now / DAY) * DAY;
  if (period === 1) {
    const first = Math.floor(now / HOUR) * HOUR - 23 * HOUR;
    return Array.from({ length: 24 }, (_, i) => {
      const from = first + i * HOUR;
      return { from, to: from + HOUR, tick: new Date(from).getUTCHours() % 6 ? "" : hour(from), name: `${say(from, { weekday: "long" })}, ${hour(from)}` };
    });
  }
  if (period === 365) {
    const [year, month] = [new Date(now).getUTCFullYear(), new Date(now).getUTCMonth()];
    return Array.from({ length: 12 }, (_, i) => {
      const from = Date.UTC(year, month - 11 + i, 1);
      return { from, to: Date.UTC(year, month - 10 + i, 1), tick: say(from, { month: "narrow" }), name: say(from, { month: "long", year: "numeric" }) };
    });
  }
  const size = period > 30 ? 7 : 1;
  const count = Math.round(period / size);
  let month = null;
  return Array.from({ length: count }, (_, i) => {
    const from = today + DAY - (count - i) * size * DAY;
    const to = from + size * DAY;
    const own = new Date(from).getUTCMonth();
    // Der Monat steht beim ersten Abschnitt, der in seiner ersten Woche beginnt
    const fresh = own !== month && new Date(from).getUTCDate() <= 7;
    if (fresh) month = own;
    const tick = period === 7 ? say(from, { weekday: "short" }) : period === 30 ? ((count - 1 - i) % 7 ? "" : say(from, { day: "numeric", month: "numeric" })) : fresh ? say(from, { month: "short" }) : "";
    const name = size === 1 ? say(from, { weekday: "long", day: "numeric", month: "long" }) : `${say(from, { day: "numeric", month: "short" })} – ${say(to - 1, { day: "numeric", month: "short" })}`;
    return { from, to, tick, name };
  });
}

// Gehört ein Zeitpunkt zum Zeitraum? Das Protokoll zählt damit dieselben Läufe wie die Statistik; ein Jahr zeigt es ganz, die Statistik ab Monatsbeginn
export function within({ locale, timeZone }, period) {
  if (period === 365) return (time) => time > Date.now() - 365 * DAY;
  const wall = wallOf(timeZone);
  const { from } = binsOf(period, wall(Date.now()), locale.tag, locale.hour12)[0];
  return (time) => wall(time) >= from;
}

// Bewegt Werte vom gerade sichtbaren Stand zum neuen, jederzeit umlenkbar und ohne Nachschwingen
function glide(draw) {
  let from = [], goal = [], now = [], began = 0, frame = 0;
  const step = (time) => {
    const x = Math.max(0, time - began) / 90;
    const part = x > 9 ? 1 : 1 - (1 + x) * Math.exp(-x);
    now = goal.map((value, i) => from[i] + (value - from[i]) * part);
    draw(now);
    if (part < 1) frame = requestAnimationFrame(step);
  };
  return (next) => {
    from = next.map((_, i) => now[i] ?? 0);
    goal = next;
    began = performance.now();
    cancelAnimationFrame(frame);
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) draw(now = next);
    else step(began);
  };
}

// entries() liefert die Läufe nach Programm, Ergebnis und Suche gefiltert, aber aus allen Zeiträumen; since ist der älteste Eintrag überhaupt
export function openStats(ctx, { title, look, entries, since, filtered, metric, period, water, onClose }) {
  const { t, root } = ctx;
  const { locale, timeZone } = ctx.format();
  const wall = wallOf(timeZone);
  const number = (value, digits = 0) => value.toLocaleString(locale.numbers, { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const show = (value) => ({ runs: () => [number(value), t(value === 1 ? "runOne" : "runMany")], energy: () => [number(value, 1), "kWh"], water: () => [number(value), "l"], duration: () => [clock(value), t("hours")] })[metric]();
  const text = (value) => show(value).join(" ");
  const runs = (count) => `${number(count)} ${t(count === 1 ? "runOne" : "runMany")}`;
  // Summe, bei der Dauer der Durchschnitt; null, wenn nichts bekannt ist
  const total = (list) => {
    const values = list.map(VALUE[metric]).filter((value) => value !== null);
    if (!values.length) return metric === "duration" ? null : 0;
    return values.reduce((sum, value) => sum + value, 0) / (metric === "duration" ? values.length : 1);
  };

  const hero = h("div", { class: "vz-hero", role: "status" });
  const plot = h("div", { class: "vz-plot", tabindex: 0, role: "group" });
  const facts = h("div", { class: "vz-facts" });
  const notes = h("div");
  let view = null; // was gerade gezeichnet ist
  let hit = null;

  const head = (list, label, strong, sub) => {
    const value = total(list);
    const [amount, unit] = value === null ? ["–", ""] : show(value);
    // Die Maschine meldet auch "<0.1": dann ist die Summe eine Obergrenze, wie im Protokoll
    const bound = metric === "energy" && list.some((e) => e.energy?.startsWith("<")) ? "≤ " : "";
    hero.replaceChildren(h("div", {}, h("b", {}, bound, amount, h("small", {}, ` ${unit}`)), h("span", {}, label)), strong || sub ? h("div", { class: "vz-delta" }, strong && h("strong", {}, strong), sub && h("span", {}, sub)) : "");
  };
  const select = (index) => {
    if (index === hit) return;
    hit = index;
    view.bars.classList.toggle("vz-on", index !== null);
    [...view.bars.children].forEach((el, i) => el.classList.toggle("vz-hit", i === index));
    if (index === null) return view.rest();
    const list = view.lists[index];
    head(list, view.bins[index].name, runs(list.length), [...new Set(list.map((e) => e.program || t("unknownProgram")))].slice(0, 2).join(", "));
  };

  // Grösse des Fensters, in dem die hohe Grafik einen Rollbalken brauchte und durch ihn zu schmal wurde
  let low = null;
  function draw(resized = false) {
    const now = wall(Date.now());
    const all = entries().map((e) => ({ ...e, wall: wall(e.at) }));
    const inside = (from, to) => all.filter((e) => e.wall >= from && e.wall < to);
    const bins = binsOf(period, now, locale.tag, locale.hour12);
    const [from, to] = [bins[0].from, bins.at(-1).to];
    const list = inside(from, to);
    const lists = bins.map((bin) => inside(bin.from, bin.to));
    const sum = total(list);
    // Ein Vergleich gilt nur, wenn das Protokoll den ganzen Zeitraum davor kennt; ein einzelner Tag sagt zu wenig
    const first = since() === null ? null : wall(since());
    const old = period !== 1 && first !== null && first <= from - (to - from) ? total(inside(from - (to - from), from)) : null;
    const change = old && sum !== null ? Math.round((sum / old - 1) * 100) : null;
    const span = t(`last_${period}`, { month: bins[0].name });
    const rest = () => head(list, `${t(metric === "duration" ? "average" : `col_${metric}`)}, ${span}`, change !== null && (change ? t(`${metric === "duration" ? "time" : "amount"}_${change > 0 ? "up" : "down"}`, { percent: number(Math.abs(change)) }) : t(metric === "duration" ? "sameTime" : "sameAmount")), change !== null && t("thanBefore"));
    rest();

    const width = plot.clientWidth || 340;
    const size = `${dialog.content.offsetWidth}/${dialog.content.offsetHeight}`;
    // Im gleich grossen Fenster bleibt sie dann niedrig: sonst verschwände der Rollbalken, sie würde wieder hoch, und so ohne Ende
    if (!resized || low !== size) low = resized && width <= 600 && view.height > 250 && view.size === size ? size : null;
    const height = width > 600 && !low ? 330 : 250;
    const [left, right, top, floor] = [4, 48, 14, height - 26];
    const slot = (width - left - right) / bins.length;
    const values = lists.map((items) => total(items) || 0);
    const highest = Math.max(...values, { runs: 2, energy: 0.4, water: 20, duration: 60 }[metric]);
    const step = (metric === "duration" ? HOURS : STEPS).find((s) => highest / s <= 4 && (metric !== "runs" || s >= 1)) || 10 ** Math.ceil(Math.log10(highest / 4));
    const max = Math.ceil(highest / step - 1e-9) * step;
    const y = (value) => floor - (value / max) * (floor - top);
    const label = (x, at, anchor, content) => { const el = svg("text", { x, y: at, "text-anchor": anchor }); el.textContent = content; return el; };
    const grid = svg("g", { class: "vz-lines" });
    for (let i = 0; i <= Math.round(max / step); i += 1) {
      const at = Math.round(y(i * step)) + 0.5;
      grid.append(svg("line", { x1: left, x2: width - right, y1: at, y2: at, class: i ? "" : "vz-floor" }), label(width, at + 4, "end", metric === "duration" ? clock(i * step) : number(i * step, step < 1 ? 1 : 0)));
    }
    // Was am linken Rand nicht sicher Platz hat, beginnt dort: wie breit die Schrift ist, weiss nur das Gerät
    bins.forEach((bin, i) => {
      const x = Math.max(left + 12, left + slot * (i + 0.5));
      if (bin.tick) grid.append(x < bin.tick.length * 6 ? label(0, height - 6, "start", bin.tick) : label(x, height - 6, "middle", bin.tick));
    });
    const thick = Math.min(24, Math.max(3, slot * 0.72));
    const bars = svg("g", { class: "vz-bars" }, ...bins.map(() => svg("path")));
    const paint = (now) => now.forEach((tall, i) => {
      const [x, up, r] = [left + slot * (i + 0.5) - thick / 2, floor - tall, Math.min(4, thick / 2, tall)];
      bars.children[i].setAttribute("d", tall < 0.5 ? "" : `M${x},${floor}V${up + r}q0,${-r} ${r},${-r}h${thick - 2 * r}q${r},0 ${r},${r}V${floor}Z`);
    });
    const middle = metric === "duration" && sum && lists.filter((items) => total(items)).length > 1 ? svg("line", { class: "vz-mean", x1: left, x2: width - right, y1: Math.round(y(sum)) + 0.5, y2: Math.round(y(sum)) + 0.5 }) : "";
    const picture = svg("svg", { height, viewBox: `0 0 ${width} ${height}`, "aria-hidden": "true" }, grid, bars, middle);
    // Gleicher Zeitraum: die Balken wachsen vom alten zum neuen Wert, sonst vom Boden
    const same = view?.period === period && view;
    const stage = same ? view.stage : { paint, go: glide((now) => stage.paint(now)) };
    stage.paint = paint;
    if (!same || view.metric !== metric) grid.animate?.([{ opacity: 0 }, { opacity: 1 }], { duration: 240, easing: "ease-out" });
    view = { period, metric, bins, lists, bars, rest, stage, left, slot, width, height, size };
    hit = null;
    stage.go(values.map((value) => (value / max) * (floor - top)));
    plot.replaceChildren(picture);
    plot.setAttribute("aria-label", `${title}: ${t(`col_${metric}`)}, ${span}. ${t("plotKeys")}`);

    const known = list.filter((e) => VALUE[metric](e) !== null);
    const best = values.indexOf(Math.max(...values));
    const ordered = known.map(VALUE[metric]).sort((a, b) => a - b);
    const fact = (value, name) => h("div", {}, h("b", {}, value), h("span", {}, name));
    const programs = Object.entries(list.reduce((count, e) => ({ ...count, [e.program || t("unknownProgram")]: (count[e.program || t("unknownProgram")] || 0) + 1 }), {})).sort((a, b) => b[1] - a[1]);
    // Pro Woche nur über die Zeit, die das Protokoll kennt
    const weeks = Math.max(1, (now - Math.max(from, first ?? from)) / DAY / 7);
    facts.replaceChildren(...(!known.length ? [] : metric === "runs"
      ? [period !== 1 && fact(number(list.length / weeks, 1), t("perWeek")), fact(runs(values[best]), t("mostIn", { name: bins[best].name })), fact(`${programs[0][1]}×`, programs[0][0])]
      : [metric === "duration" ? fact(text(ordered[0]), t("shortestRun")) : fact(text(total(list) / known.length), t("perRun")), fact(text(ordered.at(-1)), t(metric === "duration" ? "longestRun" : "highestRun")), fact(number(list.length), t(list.length === 1 ? "runOne" : "runMany"))]).filter(Boolean));
    const unknown = metric === "runs" ? 0 : list.length - known.length;
    notes.replaceChildren(...[
      !list.length && t("statsEmpty"),
      unknown && t("statsUnknown", { known: number(list.length - unknown), count: number(list.length) }),
      filtered() && t("statsFiltered"),
      first !== null && first > from && t("statsSince", { date: new Date(first).toLocaleDateString(locale.tag, { timeZone: "UTC", day: "numeric", month: "long", year: "numeric" }) }),
    ].filter(Boolean).map((line) => h("p", { class: "vz-sub" }, line)));
  }

  // Finger oder Maus zeigen auf einen Abschnitt, nicht auf den schmalen Balken; beim Loslassen steht wieder die Summe
  const at = (e) => select(Math.max(0, Math.min(view.bins.length - 1, Math.floor((e.clientX - plot.getBoundingClientRect().left - view.left) / view.slot))));
  let held = false;
  plot.addEventListener("pointerdown", (e) => { held = true; plot.setPointerCapture?.(e.pointerId); at(e); });
  plot.addEventListener("pointermove", (e) => { if (held || e.pointerType === "mouse") at(e); });
  for (const type of ["pointerup", "pointercancel", "pointerleave"]) plot.addEventListener(type, () => { held = false; select(null); });
  plot.addEventListener("blur", () => select(null));
  plot.addEventListener("keydown", (e) => {
    const way = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!way) return;
    e.preventDefault();
    select(Math.max(0, Math.min(view.bins.length - 1, hit === null ? view.bins.length - 1 : hit + way)));
  });
  const resized = new ResizeObserver(() => { if (view && plot.clientWidth && plot.clientWidth !== view.width) draw(true); });

  const dialog = openDialog(root, t, {
    title, look, label: t("statsOf", { name: title }), onClose: () => { resized.disconnect(); onClose(); },
    bar: h("div", { class: "vz-tabs vz-choose" },
      tabs(Object.keys(METRICS).filter((id) => water || id !== "water").map((id) => ({ id, label: t(id === "runs" ? "runMany" : `col_${id}`), iconName: METRICS[id] })), metric, (id) => { metric = id; draw(); }),
      tabs(PERIODS.map((id) => ({ id: String(id), label: t(`span_${id}`) })), String(period), (id) => { period = Number(id); draw(); })),
    body: h("div", {}, hero, plot, facts, notes),
    footer: [button(t("back"), { iconName: "back", onclick: () => dialog.ask() })],
  });
  draw();
  resized.observe(plot);
  return { draw };
}
