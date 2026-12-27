// Protokoll einer Maschine: Summen des Filters, darunter die Läufe als Tabelle (Entscheid "Protokoll A"). Unbekanntes bleibt "–".
const V = new URL(import.meta.url).search;
const [{ h, icon, button, iconButton, openDialog, toast }, { lookOf, timeText }, { openStats, within }] = await Promise.all(["ui", "tiles", "stats"].map((name) => import(`./${name}.js${V}`)));

const MINUTE = 60000;
const PAGE = 100;
const COLUMNS = ["finished", "program", "duration", "energy", "water", "emptied"];
// Für das Telefon, wo es keine Spaltenköpfe gibt
const SORTS = ["finished:desc", "finished:asc", "program:asc", "duration:desc", "energy:desc", "water:desc"];

const minutes = (from, to) => (from && to ? Math.max(0, Math.round((Date.parse(to) - Date.parse(from)) / MINUTE)) : null);
// Die Maschine meldet auch "<0.1"
const amount = (value) => (value ? Number(value.replace("<", "")) : null);
const clock = (count) => (count === null ? "–" : `${Math.floor(count / 60)}:${String(count % 60).padStart(2, "0")}`);

// Nur ein Tipp ist genau. Alles andere hat die Integration erkannt (unloading.py): "ca.", und liegt die Schranke weit weg, "max."
const waited = (t, e) => {
  const exact = clock(e.waited);
  if (e.waited === null || !e.emptied_by || e.emptied_by === "tap") return exact;
  return t(["dryer", "next"].includes(e.emptied_by) && e.waited > 60 ? "atLatest" : "about", { time: exact });
};

export async function openLog(ctx, deviceId, { onClose = () => {} } = {}) {
  const { t, root } = ctx;
  const device = () => ctx.data().devices.find((d) => d.id === deviceId);
  const load = async () => (await ctx.call("log", { device_id: deviceId })).entries.map((e) => ({
    ...e, at: Date.parse(e.finished), when: timeText(ctx, e.finished, true), minutes: minutes(e.start, e.finished), waited: minutes(e.finished, e.emptied), kwh: amount(e.energy), litres: amount(e.water),
  }));
  let entries;
  try {
    entries = await load();
  } catch (err) {
    return toast(root, ctx.errorText(err), true);
  }
  const VALUE = { finished: (e) => e.at, program: (e) => e.program, duration: (e) => e.minutes, energy: (e) => e.kwh, water: (e) => e.litres, emptied: (e) => e.waited };
  const filter = { words: [], days: 30, program: "", result: "" };
  let sort = { key: "finished", desc: true };
  let shown = PAGE;

  // Am Telefon steht die Erklärung ausgeschrieben dahinter, am Desktop im Tooltip
  const unloaded = (e) => {
    const sign = e.emptied && e.emptied_by ? t(`sign_${e.emptied_by}`) : null;
    const guessed = sign && e.emptied_by !== "tap";
    return h("td", { class: "vz-c-emptied", title: guessed ? t("detected", { sign }) : sign, "data-label": e.waited === null ? null : t("unloadedAfter"), "data-sign": guessed ? sign : null }, waited(t, e));
  };

  const select = (label, options, value, onChange, extra = "") => {
    const el = h("select", { class: `vz-select ${extra}`, "aria-label": label, onchange: () => { onChange(el.value); refine(); } }, options.map(([id, text]) => h("option", { value: id }, text)));
    el.value = value;
    return el;
  };
  const search = h("label", { class: "vz-search" }, icon("search", 18), h("input", { type: "search", placeholder: t("search"), "aria-label": t("search"), oninput: (e) => {
    filter.words = e.target.value.toLocaleLowerCase().split(/\s+/).filter(Boolean);
    refine();
  } }));
  const programs = h("span", { class: "vz-programs" });
  const drawPrograms = () => {
    const names = [...new Set(entries.map((e) => e.program).filter(Boolean))].sort((a, b) => a.localeCompare(b));
    if (!names.includes(filter.program)) filter.program = "";
    programs.replaceChildren(select(t("program"), [["", t("allPrograms")], ...names.map((name) => [name, name])], filter.program, (value) => { filter.program = value; }));
  };
  const order = select(t("sort"), SORTS.map((id) => [id, t(`sort_${id.replace(":", "_")}`)]), "finished:desc", (value) => { const [key, way] = value.split(":"); sort = { key, desc: way === "desc" }; }, "vz-sort");
  // Beim Scrollen bleibt sie oben stehen: am Computer die ganze Zeile, auf dem Telefon nur die Suche (styles.js). mark sagt, ab wann
  const mark = h("i", { class: "vz-mark" });
  const bar = h("div", { class: "vz-filter" }, h("div", { class: "vz-seek" }, search), h("div", { class: "vz-selects" },
    select(t("period"), [30, 90, 365].map((days) => [days, t(`days_${days}`)]), 30, (value) => { filter.days = Number(value); }), programs,
    select(t("result"), ["", "done", "aborted"].map((id) => [id, t(`result_${id || "all"}`)]), "", (value) => { filter.result = value; }), order));

  const heads = Object.fromEntries(COLUMNS.map((key) => [key, h("th", { scope: "col", class: `vz-c-${key}` }, h("button", { type: "button", "data-sort": key, onclick: () => {
    // Beim ersten Tipp das Naheliegende: Texte von A an, Zahlen und Zeiten vom Grössten
    sort = { key, desc: sort.key === key ? !sort.desc : key !== "program" };
    draw();
  } }, t(`col_${key}`)))]));
  const sums = h("div", { class: "vz-sums", role: "status" });
  const body = h("tbody");
  const table = h("table", { class: "vz-log" }, h("thead", {}, h("tr", {}, Object.values(heads))), body);
  const none = h("div", { class: "vz-empty" }, h("h2"), h("p"));
  const more = button(t("showMore"), { onclick: () => { shown += PAGE; draw(); } });

  const number = (value, digits) => value.toLocaleString(ctx.format().locale.numbers, { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const total = (list, field, key, digits, unit) => {
    const known = list.filter((e) => e[key] !== null);
    // "<0.1" ist eine Obergrenze, also auch die Summe
    return known.length ? `${known.some((e) => e[field].startsWith("<")) ? "≤ " : ""}${number(known.reduce((sum, e) => sum + e[key], 0), digits)} ${unit}` : null;
  };

  const matches = (e) => (!filter.program || e.program === filter.program) && (!filter.result || e.result === filter.result)
    && filter.words.every((word) => `${e.program || ""} ${e.when} ${t(`result_${e.result}`)}`.toLocaleLowerCase().includes(word));
  // Jede Summe öffnet darüber die Statistik, mit demselben Zeitraum und denselben Filtern
  let stats = null;
  const openMetric = (metric) => {
    stats = openStats(ctx, {
      title: device()?.name || "", look: lookOf(device(), t("stats")), metric, period: filter.days, water: entries.some((e) => e.water),
      entries: () => entries.filter(matches), since: () => (entries.length ? Math.min(...entries.map((e) => e.at)) : null),
      filtered: () => !!(filter.program || filter.result || filter.words.length), onClose: () => { stats = null; },
    });
  };

  function draw() {
    const inside = within(ctx.format(), filter.days);
    const hits = entries.filter((e) => inside(e.at) && matches(e));
    const way = sort.desc ? -1 : 1;
    hits.sort((a, b) => {
      const [x, y] = [VALUE[sort.key](a), VALUE[sort.key](b)];
      // Unbekanntes immer zuletzt, in beiden Richtungen
      if (x === null || y === null) return (x === null) - (y === null) || b.at - a.at;
      return way * (typeof x === "string" ? x.localeCompare(y) : x - y) || b.at - a.at;
    });
    for (const [key, el] of Object.entries(heads)) {
      if (key === sort.key) el.setAttribute("aria-sort", sort.desc ? "descending" : "ascending");
      else el.removeAttribute("aria-sort");
    }
    order.value = `${sort.key}:${sort.desc ? "desc" : "asc"}`;
    // Ein Tumbler braucht kein Wasser: dann gibt es die Spalte nicht
    table.classList.toggle("vz-nowater", !entries.some((e) => e.water));
    const timed = hits.filter((e) => e.result === "done" && e.minutes !== null);
    const average = timed.length ? `${clock(Math.round(timed.reduce((sum, e) => sum + e.minutes, 0) / timed.length))} ${t("hours")}` : null;
    sums.replaceChildren(...[["runs", String(hits.length), t(hits.length === 1 ? "runOne" : "runMany")], ["energy", total(hits, "energy", "kwh", 1, "kWh"), t("col_energy")], ["water", total(hits, "water", "litres", 0, "l"), t("col_water")], ["duration", average, t("average")]]
      .filter(([, value]) => value).map(([metric, value, label]) => h("button", { type: "button", "data-metric": metric, title: t("stats"), onclick: () => openMetric(metric) }, h("b", {}, value), h("span", { class: "vz-sub" }, label))));
    body.replaceChildren(...hits.slice(0, shown).map((e) => h("tr", {},
      h("td", { class: "vz-c-finished" }, e.when),
      h("td", { class: "vz-c-program" }, e.program || t("unknownProgram"), e.result === "aborted" && h("span", { class: "vz-aborted" }, ` · ${t("result_aborted")}`)),
      h("td", { class: "vz-c-duration", "data-label": t("col_duration") }, clock(e.minutes)),
      h("td", { class: "vz-c-energy" }, e.energy ? `${ctx.number(e.energy)} kWh` : "–"),
      h("td", { class: "vz-c-water" }, e.water ? `${ctx.number(e.water)} l` : "–"),
      unloaded(e))));
    table.hidden = !hits.length;
    more.hidden = hits.length <= shown;
    none.hidden = !!hits.length;
    none.firstChild.textContent = t(entries.length ? "noHits" : "noLogTitle");
    none.lastChild.textContent = t(entries.length ? "noHitsText" : "noLogText");
    bar.hidden = sums.hidden = !entries.length;
  }

  // Wer weiter unten sucht oder filtert, sieht die Treffer gleich unter der Leiste. Auch wenige Treffer lassen sie dort stehen: sonst spränge das Feld unter dem Finger weg
  function refine() {
    const box = dialog.content;
    const held = getComputedStyle(bar).display === "contents" ? bar.firstChild : bar;
    // Gemessen, nicht an vz-stuck abgelesen: am Computer fehlt es, sobald die Treffer direkt unter der Leiste stehen, und das Feld spränge beim nächsten Buchstaben
    const stuck = held.getBoundingClientRect().top - box.getBoundingClientRect().top < 1;
    shown = PAGE;
    draw();
    page.style.minHeight = "";
    if (!stuck) return;
    const list = table.hidden ? none : table;
    const top = Math.max(0, Math.round(list.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - held.offsetHeight + 1));
    page.style.minHeight = `${top + box.clientHeight}px`;
    box.scrollTop = top;
  }

  // Endet ein Lauf, während das Fenster offen ist, kommt er dazu
  const state = () => { const d = device(); return d && `${d.phase}|${d.finished}|${d.energy}`; };
  let last = state();
  const stop = ctx.onData(async () => {
    paintHead();
    if (state() === last) return;
    last = state();
    try {
      entries = await load();
    } catch {
      return; // die bisherige Liste bleibt stehen
    }
    drawPrograms();
    draw();
    stats?.draw();
  });
  // Zu den Einstellungen dieser Maschine im Panel; sie öffnen sich über dem Protokoll
  const gear = iconButton("cog", t("settingsOf", { name: device()?.name || "" }), () => ctx.busy(gear, async () => (await import(`./settings-dialog.js${V}`)).openSettings(ctx, deviceId)), { extra: "vz-gear", title: t("settings") });
  const paintHead = () => {
    const now = device();
    gear.hidden = !now || !ctx.data().admin;
    if (!now) return;
    dialog.heading.textContent = now.name;
    dialog.paintLook(lookOf(now, t("log")));
  };
  drawPrograms();
  draw();
  const page = h("div", {}, sums, mark, bar, table, none, more, h("p", { class: "vz-sub vz-lead" }, t("logKept")));
  const dialog = openDialog(root, t, {
    title: device()?.name || "", label: t("logOf", { name: device()?.name || "" }), look: lookOf(device(), t("log")), tools: gear, onClose: () => { stop(); watcher.disconnect(); onClose(); },
    body: page,
    footer: [button(t("close"), { iconName: "close", onclick: () => dialog.ask() })],
  });
  const watcher = new IntersectionObserver((all) => {
    const seen = all.at(-1); // nach einer Pause kommen mehrere Stände auf einmal, der letzte gilt
    bar.classList.toggle("vz-stuck", !seen.isIntersecting && seen.boundingClientRect.top < seen.rootBounds.top);
  }, { root: dialog.content });
  watcher.observe(mark);
  paintHead();
  return dialog;
}
