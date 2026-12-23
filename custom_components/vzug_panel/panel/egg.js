// Easter Egg (Entscheid des Nutzers, "easteregg-v1", Variante C): dreimal auf den Schriftzug tippen, alle Maschinen schleudern, danach fällt eine Karte mit
// Name und Version vor Mattglas. Alles hängt an der Zeit seit dem dritten Tippen; nichts davon rührt Daten oder Maschinen an.
const V = new URL(import.meta.url).search;
const [{ h }, { drum }] = await Promise.all(["ui", "drum"].map((name) => import(`./${name}.js${V}`)));

// Sekunden: beschleunigen, bis die Karte kommt, auslaufen
const UP = 1.8, POP = 3.4, DOWN = 1.6;
// So gewählt, dass jede Trommel genau zehn Umdrehungen dazubekommt und am Ende steht, wo sie ohne das Easter Egg stünde
const TOP = 10 / (UP / 2 + (POP - UP) + DOWN / 2);
const SHAKE = 3.4;

const clamp = (x) => Math.min(1, Math.max(0, x));
const smooth = (x) => x * x * (3 - 2 * x);
const area = (x) => x ** 3 - x ** 4 / 2; // Fläche unter smooth
const speed = (t) => smooth(clamp(t / UP)) * (1 - smooth(clamp((t - POP) / DOWN)));
const turns = (t) => TOP * (UP * area(clamp(t / UP)) + Math.max(0, Math.min(t, POP) - UP) + DOWN * (clamp((t - POP) / DOWN) - area(clamp((t - POP) / DOWN))));
// Feder nach Dämpfung und Antwortzeit: 0 zu Beginn, am Ende 1
const spring = (t, damping, response) => {
  if (t <= 0) return 0;
  const w = (2 * Math.PI) / response;
  if (damping >= 1) return 1 - Math.exp(-w * t) * (1 + w * t);
  const d = w * Math.sqrt(1 - damping * damping);
  return 1 - Math.exp(-damping * w * t) * (Math.cos(d * t) + ((damping * w) / d) * Math.sin(d * t));
};

// Zusätzliche Drehung über der eigenen Animation: läuft eine Maschine schon, springt sie so nicht
const spinner = (el) => {
  const extra = el.animate([{ transform: "rotate(0deg)" }, { transform: "rotate(360deg)" }], { duration: 1000, iterations: Infinity, composite: "add" });
  extra.pause();
  return extra;
};

export function startEgg({ root, content, name, version, onEnd }) {
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tiles = calm ? [] : [...content.querySelectorAll(".vz-tile")];
  const extras = tiles.flatMap((el) => [...el.querySelectorAll(".vz-spin")]).map(spinner);
  // Wäsche, Wasser und Blasen haben eigene Animationen: sie laufen nur schneller
  const own = tiles.flatMap((el) => el.getAnimations({ subtree: true })).filter((a) => !extras.includes(a) && a.effect.target.matches(".vz-cloth, .vz-water, .vz-bubble"));
  // Ohne Maschinen gibt es nichts abzuwarten
  const begin = performance.now() - (extras.length ? 0 : POP * 1000);
  let frame = 0;
  let card = null;
  let closing = false;

  // Der Inhalt selbst wird unscharf: backdrop-filter liess auf hochauflösenden Bildschirmen den rechten und unteren Rand scharf (Chromium)
  const behind = [...root.querySelectorAll(".vz-head"), content];
  const frost = (k) => {
    scrim.style.opacity = k.toFixed(3);
    for (const el of behind) el.style.filter = k > 0.002 ? `blur(${(k * 22).toFixed(1)}px) saturate(${(1 + k * 0.6).toFixed(2)})` : "";
  };
  const scrim = h("div", { class: "vz-frost" });
  const box = h("div", { class: "vz-about" });
  const dialog = h("dialog", { class: "vz-egg", "aria-label": `${name}, ${version}`, tabindex: "-1" }, scrim, box);

  const rest = () => {
    cancelAnimationFrame(frame);
    for (const extra of extras) extra.cancel();
    for (const a of own) a.updatePlaybackRate(1);
    for (const el of tiles) el.style.translate = el.style.rotate = "";
  };
  const end = () => { rest(); for (const el of behind) el.style.filter = ""; dialog.remove(); onEnd(); };
  // Denselben Weg zurück, von dort, wo die Karte gerade ist
  const close = async () => {
    if (closing) return;
    closing = true;
    const { transform, opacity } = getComputedStyle(box);
    const how = { duration: calm ? 160 : 260, easing: "cubic-bezier(.4, 0, 1, 1)", fill: "forwards" };
    const away = box.animate([{ transform, opacity }, { transform: calm ? transform : "translateY(-60vh) rotate(-5deg)", opacity: 0 }], how);
    scrim.animate([{ opacity: getComputedStyle(scrim).opacity }, { opacity: 0 }], how);
    const clear = behind.map((el) => el.animate([{ filter: getComputedStyle(el).filter }, { filter: "blur(0) saturate(1)" }], how));
    await away.finished.catch(() => {});
    if (dialog.isConnected) end();
    for (const a of clear) a.cancel();
  };
  dialog.addEventListener("click", close);
  dialog.addEventListener("cancel", (e) => { e.preventDefault(); close(); });
  dialog.addEventListener("keydown", (e) => { if (["Escape", "Enter", " "].includes(e.key)) { e.preventDefault(); e.stopPropagation(); close(); } });

  const show = () => {
    card = h("span", { class: "vz-aboutdrum" });
    card.innerHTML = drum("wash", false); // feste Grafik ohne Text, wie auf den Kacheln
    box.append(card, h("div", {}, h("div", { class: "vz-aboutname" }, name), h("div", { class: "vz-aboutversion" }, version)));
    if (!calm) extras.push(...[...card.querySelectorAll(".vz-spin")].map(spinner));
    root.append(dialog);
    dialog.showModal();
    dialog.focus();
  };

  const draw = () => {
    const t = (performance.now() - begin) / 1000;
    const p = t - POP;
    // Wer inzwischen ein Fenster geöffnet hat oder ordnet, wird nicht gestört
    if (!card && (root.querySelector("dialog[open]") || content.classList.contains("vz-ordering"))) return end();
    if (p >= 0 && !card) show();
    const v = speed(t);
    const angle = (turns(t) % 1) * 1000;
    for (const extra of extras) extra.currentTime = angle;
    for (const a of own) a.updatePlaybackRate(1 + v * 6);
    tiles.forEach((el, i) => {
      const [x, y] = [Math.sin(t * 61 + i * 2) * v * v * SHAKE, Math.cos(t * 73 + i) * v * v * SHAKE];
      el.style.translate = `${x.toFixed(2)}px ${y.toFixed(2)}px`;
      el.style.rotate = `${(x * 0.16).toFixed(3)}deg`;
    });
    if (card && !closing) {
      frost(calm ? clamp(p * 5) : spring(p, 1, 0.55));
      box.style.opacity = clamp(p * 5);
      if (!calm) box.style.transform = `translateY(${((spring(p, 0.62, 0.5) - 1) * 420).toFixed(2)}px) rotate(${((spring(p - 0.05, 0.45, 0.55) - 1) * 7).toFixed(3)}deg)`;
    }
    if (p < 2.4) frame = requestAnimationFrame(draw);
    else {
      box.style.transform = "";
      rest();
    }
  };
  frame = requestAnimationFrame(draw);
  return end;
}
