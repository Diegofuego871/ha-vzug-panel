// Fünf Entwürfe des Easter Eggs. Jedes Bild ist eine reine Funktion der Zeit t (Sekunden), damit sich die GIFs Bild für Bild zeichnen lassen.
(() => {
  const START = 0.85, POP = START + 3.4, TOP_SPEED = 2.2;
  const root = document.querySelector("vzug-panel").shadowRoot;
  const clamp = (x) => Math.min(1, Math.max(0, x));
  const smooth = (x) => { const c = clamp(x); return c * c * (3 - 2 * c); };
  // Feder nach Dämpfung und Antwortzeit, wie bei Apple; 0 vor dem Beginn, danach gegen 1
  const spring = (t, damping, response) => {
    if (t <= 0) return 0;
    const w = (2 * Math.PI) / response;
    if (damping >= 1) return 1 - Math.exp(-w * t) * (1 + w * t);
    const d = w * Math.sqrt(1 - damping * damping);
    return 1 - Math.exp(-damping * w * t) * (Math.cos(d * t) + ((damping * w) / d) * Math.sin(d * t));
  };
  const speed = (t) => TOP_SPEED * smooth((t - START) / 1.8) * (1 - smooth((t - POP) / 1.6));
  const turns = [0];
  for (let i = 1; i < 1200; i += 1) turns.push(turns[i - 1] + speed(i / 100) / 100);
  const turned = (t) => turns[Math.max(0, Math.min(1199, Math.round(t * 100)))];

  const css = `
    .e-all { position: fixed; inset: 0; z-index: 50; pointer-events: none; font-family: inherit; color: var(--primary-text-color); }
    .e-scrim { position: absolute; inset: 0; }
    .e-mid { position: absolute; inset: 0; display: grid; place-items: center; }
    .e-name { white-space: nowrap; font-size: 27px; font-weight: 700; letter-spacing: -.022em; line-height: 1.1; }
    .e-ver { margin-top: 6px; font-size: 15px; font-weight: 500; letter-spacing: .005em; opacity: .72; }
    .e-card { display: flex; flex-direction: column; align-items: center; width: 276px; padding: 30px 24px 28px; border-radius: 32px; text-align: center; border: 1px solid color-mix(in srgb, #fff 22%, transparent);
      background: color-mix(in srgb, var(--card-background-color) 62%, transparent); box-shadow: 0 30px 80px rgba(0, 0, 0, .38), inset 0 1px 0 rgba(255, 255, 255, .18); }
    .e-card svg.e-d { width: 104px; height: 104px; margin-bottom: 18px; filter: drop-shadow(0 8px 16px rgba(0,0,0,.35)); }
    .e-tap { position: absolute; width: 46px; height: 46px; margin: -23px; border-radius: 50%; background: rgba(255,255,255,.45); box-shadow: 0 0 0 1px rgba(0,0,0,.25); opacity: 0; }
    .e-row { flex-direction: row; width: auto; padding: 20px 24px; text-align: left; gap: 18px; } .e-row svg.e-d { width: 76px; height: 76px; margin: 0; }
    .e-port { position: relative; width: 300px; height: 300px; border-radius: 50%; background: conic-gradient(from 40deg, #f8fafc, #aeb9c1, #e8edf0, #8d99a2, #f8fafc, #aeb9c1, #f8fafc); box-shadow: 0 30px 80px rgba(0,0,0,.5), inset 0 0 0 1px rgba(255,255,255,.6); }
    .e-glass { position: absolute; inset: 24px; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 50% 40%, #35515e, #0f1d24); box-shadow: inset 0 0 0 7px #16242b, inset 0 18px 40px rgba(0,0,0,.55); color: #fff; }
    .e-glass svg { position: absolute; inset: 0; } .e-glass .e-tx { position: absolute; inset: 0; display: grid; place-content: center; text-align: center; }
    .e-big { font-size: 44px; font-weight: 700; letter-spacing: -.03em; line-height: 1.05; white-space: nowrap; } .e-big span { display: inline-block; white-space: pre; }
    .e-bub { position: absolute; border-radius: 50%; background: radial-gradient(circle at 32% 28%, rgba(255,255,255,.85) 0 7%, rgba(255,255,255,.14) 22%, rgba(56,189,248,.16) 62%, rgba(255,255,255,.5) 100%); box-shadow: inset 0 0 0 1px rgba(255,255,255,.35); }`;
  const make = (html) => { const el = document.createElement("div"); el.innerHTML = html; return el.firstElementChild; };
  const wash = root.querySelector(".vz-tile .vz-drum svg");
  // Eigene Kennungen: Verweise auf das Original wären leer, sobald es ausgeblendet ist
  const drum = () => { const svg = wash.cloneNode(true); svg.classList.add("e-d"); return svg.outerHTML.replace(/\b(vz\d+)([brc])\b/g, "e$1$2"); };
  const words = '<div class="e-name">V-ZUG Panel</div><div class="e-ver">Version 0.9.0</div>';
  const letters = [..."V-ZUG Panel"].map((c) => `<span>${c}</span>`).join("");
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const BUBBLES = Array.from({ length: 46 }, () => ({ x: rnd(), size: 14 + rnd() ** 2 * 74, at: START + 0.7 + rnd() * 3.6, up: 1.7 + rnd() * 1.6, sway: 8 + rnd() * 18, phase: rnd() * 6 }));

  const BODY = {
    a: `<div class="e-card">${drum()}${words}</div>`,
    b: `<div style="display:grid;justify-items:center;text-align:center"><div style="height:210px"></div><div class="e-tx">${words}</div></div>`,
    c: `<div class="e-card e-row">${drum()}<div>${words}</div></div>`,
    d: `<div class="e-port"><div class="e-glass"><svg viewBox="0 0 252 252"><g class="e-w1"><path d="M-80 150q20-12 40 0t40 0 40 0 40 0 40 0 40 0 40 0 40 0 40 0V300H-80Z" fill="#38bdf8" opacity=".35"/></g><g class="e-w2"><path d="M-80 158q20 12 40 0t40 0 40 0 40 0 40 0 40 0 40 0 40 0 40 0V300H-80Z" fill="#0ea5e9" opacity=".4"/></g><path d="M44 92A92 92 0 0 1 104 38" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round" opacity=".35"/></svg><div class="e-tx">${words}</div></div></div>`,
    e: `<div style="text-align:center"><div class="e-big">${letters}</div><div class="e-ver" style="font-size:18px">Version 0.9.0</div></div>`,
  };

  window.__egg = (variant) => {
    root.querySelector(".e-all")?.remove();
    const all = make('<div class="e-all"><style></style><div class="e-bubs"></div><div class="e-scrim"></div><div class="e-mid"></div><div class="e-fly"></div><div class="e-tap"></div></div>');
    all.querySelector("style").textContent = css;
    root.append(all);
    const $ = (s) => all.querySelector(s);
    const mid = $(".e-mid");
    mid.innerHTML = BODY[variant];
    const body = mid.firstElementChild;
    const title = root.querySelector("h1").getBoundingClientRect();
    const range = document.createRange(); range.selectNodeContents(root.querySelector("h1"));
    const at = range.getBoundingClientRect();
    Object.assign($(".e-tap").style, { left: `${at.x + at.width / 2}px`, top: `${title.y + title.height / 2}px` });
    const tiles = [...root.querySelectorAll(".vz-tile")];
    const spins = [...root.querySelectorAll(".vz-tile .vz-spin")];
    const own = [...all.querySelectorAll(".e-d .vz-spin")];
    const moving = document.getAnimations().concat(root.getAnimations()).filter((a) => a.effect?.target?.matches?.(".vz-cloth, .vz-water, .vz-bubble"));
    moving.forEach((a) => a.pause());
    [...spins, ...own].forEach((el) => { el.style.animation = "none"; });
    all.querySelectorAll(".e-d :is(.vz-cloth, .vz-water, .vz-bubble)").forEach((el) => { el.style.animation = "none"; });
    const bubs = variant === "e" ? BUBBLES.map((b) => { const el = make('<div class="e-bub"></div>'); el.style.width = el.style.height = `${b.size}px`; $(".e-bubs").append(el); return el; }) : [];
    let fly = null, from = null;
    const source = tiles[0].querySelector(".vz-drum");
    if (variant === "b") {
      from = source.getBoundingClientRect();
      fly = make(drum()); fly.style.cssText = `position:absolute;left:${from.x}px;top:${from.y}px;width:${from.width}px;height:${from.height}px;transform-origin:0 0;filter:drop-shadow(0 10px 18px rgba(0,0,0,.4));will-change:transform`;
      $(".e-fly").append(fly);
      own.push(...fly.querySelectorAll(".vz-spin")); own.forEach((el) => { el.style.animation = "none"; });
      fly.querySelectorAll(":is(.vz-cloth, .vz-water, .vz-bubble)").forEach((el) => { el.style.animation = "none"; });
    }

    return (t) => {
      const v = speed(t) / TOP_SPEED, angle = turned(t), p = t - POP;
      // Drei Tipper
      const tap = [0.2, 0.45, 0.7].map((x) => t - x).find((x) => x >= 0 && x < 0.2);
      $(".e-tap").style.opacity = tap === undefined ? 0 : 1 - tap / 0.2; $(".e-tap").style.transform = `scale(${0.7 + (tap || 0) * 2.4})`;
      // Laufende Maschinen drehen auch vorher; alles andere kommt dazu
      spins.forEach((el, i) => { el.style.transform = `rotate(${(i === 0 ? t * 90 : 0) + angle * 360}deg)`; el.style.filter = v > 0.3 ? `blur(${(v * 0.9).toFixed(2)}px)` : ""; });
      moving.forEach((a) => { a.currentTime = 4000 + t * 1000 + angle * 1500; });
      own.forEach((el) => { el.style.transform = `rotate(${t * 90 * (1 - smooth(p / 1.6)) + angle * 360}deg)`; });
      const shake = variant === "c" ? v * v * 3.4 : v * v * 0.8;
      tiles.forEach((el, i) => {
        const a = Math.sin(t * 61 + i * 2) * shake, b = Math.cos(t * 73 + i) * shake;
        (variant === "c" ? el : el.querySelector(".vz-ring, .vz-drum") || el).style.transform = shake > 0.02 ? `translate(${a.toFixed(2)}px, ${b.toFixed(2)}px) rotate(${(a * 0.16).toFixed(3)}deg)` : "";
      });
      // Mattglas: Unschärfe, Sättigung und Tönung kommen gemeinsam
      const k = spring(p, 1, 0.55);
      const blur = `blur(${(k * 22).toFixed(1)}px) saturate(${(1 + k * 0.6).toFixed(2)})`;
      Object.assign($(".e-scrim").style, { backdropFilter: k > 0.004 ? blur : "none", background: `light-dark(rgba(236,240,245,${k * 0.5}), rgba(12,14,18,${k * 0.58}))` });
      body.style.opacity = clamp(p * 5);
      if (variant === "a") { const s = spring(p, 1, 0.42); body.style.transform = `scale(${0.86 + 0.14 * s})`; body.style.filter = s < 0.98 ? `blur(${(1 - s) * 14}px)` : ""; }
      if (variant === "b") {
        const x = spring(p, 1, 0.55), y = spring(p, 0.86, 0.62), size = 176, W = innerWidth, H = innerHeight;
        fly.style.visibility = p > 0 ? "" : "hidden"; source.style.visibility = p > 0 ? "hidden" : "";
        const s = 1 + (size / from.width - 1) * x;
        fly.style.transform = `translate(${((W - size) / 2 - from.x) * x}px, ${(H / 2 - 142 - from.y) * y}px) scale(${s})`;
        const w = spring(p - 0.42, 1, 0.45); body.style.opacity = clamp((p - 0.42) * 4); body.style.transform = `translateY(${(1 - w) * 16}px)`; body.style.filter = w < 0.98 ? `blur(${(1 - w) * 8}px)` : "";
      }
      if (variant === "c") { const s = spring(p, 0.62, 0.5); body.style.transform = `translateY(${(1 - s) * -420}px) rotate(${(1 - spring(p - 0.05, 0.45, 0.55)) * -7}deg)`; }
      if (variant === "d") {
        const s = spring(p, 0.8, 0.5); body.style.transform = `scale(${0.55 + 0.45 * s})`;
        const ring = 200 + (1 - spring(p, 1, 1.1)) * -260; body.style.background = `conic-gradient(from ${ring}deg, #f8fafc, #aeb9c1, #e8edf0, #8d99a2, #f8fafc, #aeb9c1, #f8fafc)`;
        const rise = (1 - spring(p - 0.15, 1, 1)) * 100 + 36;
        $(".e-w1").setAttribute("transform", `translate(${(t * 46) % 80} ${rise})`); $(".e-w2").setAttribute("transform", `translate(${80 - ((t * 62) % 80)} ${rise})`);
      }
      if (variant === "e") {
        [...body.querySelectorAll(".e-big span")].forEach((el, i) => { const s = spring(p - 0.1 - i * 0.045, 0.72, 0.5); el.style.transform = `translateY(${(1 - s) * 46}px) scale(${0.6 + 0.4 * s})`; el.style.opacity = clamp((p - 0.1 - i * 0.045) * 6); });
        const s = spring(p - 0.75, 1, 0.45); body.lastElementChild.style.opacity = clamp((p - 0.75) * 4) * 0.72; body.lastElementChild.style.transform = `translateY(${(1 - s) * 12}px)`;
        BUBBLES.forEach((b, i) => { const q = (t - b.at) / b.up; bubs[i].style.opacity = q > 0 && q < 1 ? Math.min(1, (1 - q) * 5) : 0; bubs[i].style.transform = `translate(${b.x * innerWidth - b.size / 2 + Math.sin(t * 2.4 + b.phase) * b.sway}px, ${innerHeight + 20 - q * (innerHeight + 140)}px)`; });
      }
    };
  };
})();
