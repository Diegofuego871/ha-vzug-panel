// Stile des Panels. Präfix der Klassen und Variablen: vz.
export const STYLES = `
:host {
  --vz-card: var(--card-background-color, #fff);
  --vz-text: var(--primary-text-color, #1f2328);
  --vz-muted: var(--secondary-text-color, #5d6572);
  --vz-line: var(--divider-color, rgba(15, 23, 42, .1));
  --vz-accent: light-dark(#0f766e, #2dd4bf);
  --vz-on-accent: light-dark(#fff, #06251f);
  --vz-red: light-dark(#c62828, #ff8a80);
  /* Auf sehr breiten Bildschirmen höchstens 1680 px breit und mittig, wie Alarmageddon */
  --vz-px: max(20px, calc((100vw - 1680px) / 2));
  --vz-soft: color-mix(in srgb, var(--vz-text) 7%, var(--vz-card));
  /* Runde Knöpfe: überall 44 px und dieser Abstand, Vorbild ist der Kopf des Protokolls (Wunsch des Nutzers) */
  --vz-gap: 28px;
  display: flex; flex-direction: column; box-sizing: border-box; color: var(--vz-text); font-size: 14px; line-height: 1.4;
  font-family: var(--ha-font-family-body, Roboto, system-ui, sans-serif); -webkit-font-smoothing: antialiased;
  /* handle_safe_area: Home Assistant schreibt die Abstände in dieses Dokument, das Panel hält sie selbst frei */
  padding: var(--safe-area-inset-top, 0px) var(--safe-area-inset-right, 0px) 0 var(--safe-area-inset-left, 0px);
}
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
button, input, select { font: inherit; color: inherit; }
button { cursor: pointer; -webkit-tap-highlight-color: transparent; }
button:disabled { opacity: .5; cursor: default; }
h1, h2, h3, p { margin: 0; }
svg { display: block; }
b { font-weight: 600; }
:is(button, a, input, select):focus-visible { outline: 2px solid var(--vz-accent); outline-offset: 2px; }
.vz-i { flex: none; display: block; }
.vz-sub { color: var(--vz-muted); font-size: 13px; }
.vz-tx { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.vz-tx > b, .vz-tx > .vz-sub { display: block; }
.vz-head { flex: none; display: flex; align-items: center; gap: 8px; min-height: 64px; padding: 0 var(--vz-px); }
.vz-head h1 { flex: 1; font-size: 22px; font-weight: 600; white-space: nowrap; }
/* Tippfläche 44 px */
.vz-logo { flex: none; margin: -4px; padding: 4px; user-select: none; -webkit-user-select: none; touch-action: manipulation; -webkit-tap-highlight-color: transparent; }

/* Easter Egg: Tönung über dem ganzen Panel (die Unschärfe setzt egg.js), davor die Karte */
.vz-egg { position: fixed; inset: 0; width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; outline: 0; overflow: hidden; background: none; color: var(--vz-text); }
.vz-egg[open] { display: grid; place-items: center; }
.vz-egg::backdrop { background: none; }
.vz-frost { position: absolute; inset: 0; opacity: 0; background: light-dark(rgba(236, 240, 245, .5), rgba(12, 14, 18, .58)); }
.vz-about { position: relative; display: flex; align-items: center; gap: 18px; max-width: calc(100vw - 32px); padding: 20px 26px 20px 22px; border: 1px solid color-mix(in srgb, #fff 22%, transparent); border-radius: 32px; background: color-mix(in srgb, var(--vz-card) 62%, transparent); box-shadow: 0 30px 80px rgba(0, 0, 0, .38), inset 0 1px 0 rgba(255, 255, 255, .18); cursor: default; }
.vz-aboutdrum { flex: none; width: 76px; height: 76px; filter: drop-shadow(0 8px 16px rgba(0, 0, 0, .35)); }
.vz-aboutname { font-size: 27px; font-weight: 700; line-height: 1.1; letter-spacing: -.022em; white-space: nowrap; }
.vz-aboutversion { margin-top: 6px; font-size: 15px; font-weight: 500; opacity: .78; }
@media (prefers-reduced-transparency: reduce) { .vz-frost { background: light-dark(rgb(236, 240, 245), rgb(12, 14, 18)); } .vz-about { background: var(--vz-card); } }
.vz-headacts { display: flex; gap: var(--vz-gap); }
.vz-menu { margin-left: -8px; background: none !important; }
.vz-content { flex: 1; min-height: 0; overflow: auto; padding: 4px var(--vz-px) calc(24px + var(--safe-area-inset-bottom, 0px)); }
.vz-ib { flex: none; width: 44px; height: 44px; padding: 0; border: 0; border-radius: 50%; display: grid; place-items: center; background: var(--vz-soft); color: var(--vz-muted); transition: transform .12s; }
.vz-ib:active, .vz-btn:active, .vz-chip:active { transform: scale(.96); }
.vz-ib.vz-danger { color: var(--vz-red); }
.vz-btn { min-height: 44px; padding: 0 18px; border: 1px solid var(--vz-line); border-radius: 22px; background: var(--vz-card); color: var(--vz-text); display: inline-flex; align-items: center; justify-content: center; gap: 8px; font-weight: 500; text-decoration: none; transition: transform .12s; }
.vz-btn.vz-primary { background: var(--vz-accent); border-color: transparent; color: var(--vz-on-accent); }
.vz-btn.vz-danger { background: var(--vz-red); border-color: transparent; color: light-dark(#fff, #2b0705); }
.vz-btn[aria-pressed="true"] { border-color: #d97706; background: color-mix(in srgb, #d97706 14%, var(--vz-card)); }
.vz-empty { max-width: 460px; margin: 10vh auto; padding: 0 12px; text-align: center; }
.vz-empty h2 { margin-bottom: 8px; font-size: 20px; }
.vz-empty p { margin-bottom: 18px; color: var(--vz-muted); line-height: 1.5; }

/* Kacheln */
.vz-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(330px, 100%), 1fr)); gap: 18px; }
.vz-tile { --c: #0d9488; --ct: color-mix(in srgb, var(--c) 72%, var(--vz-text)); min-width: 0; padding: 16px; display: flex; flex-direction: column; gap: 14px; border: 1px solid var(--vz-line); border-radius: 22px; background: var(--vz-card); overflow-wrap: anywhere; }
.vz-tile { position: relative; }
.vz-open { position: absolute; inset: 0; padding: 0; border: 0; border-radius: 21px; background: none; cursor: pointer; -webkit-tap-highlight-color: transparent; transition: background .12s; }
.vz-open:active { background: color-mix(in srgb, var(--vz-text) 6%, transparent); }
.vz-open:disabled { opacity: 1; }
.vz-ordering .vz-open { display: none; }
.vz-tile > .vz-btn { position: relative; }
.vz-tile > .vz-ringrow { pointer-events: none; }
.vz-tl { display: flex; align-items: center; gap: 8px; min-height: 44px; }
.vz-tile h3 { font-size: 17px; font-weight: 600; }
.vz-ringrow { display: flex; align-items: center; gap: 16px; }
.vz-ring { position: relative; flex: none; width: 136px; height: 136px; }
.vz-ring > svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.vz-ring > svg circle { fill: none; stroke-width: 8; }
.vz-track { stroke: color-mix(in srgb, var(--c) 20%, transparent); }
.vz-arc { stroke: var(--c); stroke-linecap: round; transition: stroke-dasharray .8s ease, opacity .3s; }
.vz-off .vz-track { stroke: var(--vz-soft); }
.vz-drum { position: absolute; inset: 14px; }
.vz-drum svg { width: 100%; height: 100%; }
.vz-info { flex: 1; min-width: 0; display: grid; gap: 5px; }
.vz-state { display: inline-flex; align-items: center; gap: 6px; color: var(--ct); font-size: 13px; font-weight: 600; }
.vz-state i { flex: none; width: 8px; height: 8px; border-radius: 50%; background: currentColor; }
.vz-off .vz-state { color: var(--vz-muted); }
.vz-big { font-size: 32px; font-weight: 600; line-height: 1.05; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.vz-small-unit { margin-left: 6px; color: var(--vz-muted); font-size: 14px; font-weight: 500; letter-spacing: 0; }
.vz-notice { display: flex; align-items: center; gap: 8px; padding: 9px 12px; border-radius: 12px; background: color-mix(in srgb, #d97706 14%, var(--vz-card)); }
.vz-paused .vz-drum { opacity: .75; }

/* Farbe und Symbol des Geräts: der Verlauf läuft von links nach rechts aus, wie bei den Aktionen in Alarmageddon */
.vz-tile { border-color: color-mix(in srgb, var(--c) 30%, var(--vz-line)); background: linear-gradient(100deg, color-mix(in srgb, var(--c) 22%, var(--vz-card)) 0%, var(--vz-card) 70%); }
.vz-sym { flex: none; width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center; background: var(--c); color: #fff; }
/* Über der Tippfläche der Kachel (.vz-open) */
.vz-tl .vz-ib { position: relative; }
.vz-tl .vz-ib:not(.vz-move) ~ .vz-ib:not(.vz-move) { margin-left: calc(var(--vz-gap) - 8px); }
.vz-symnow { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 8px; }
.vz-symbig { width: 48px; height: 48px; margin-right: 4px; }
.vz-syms { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; }
.vz-syms button { height: 52px; padding: 0; border: 1px solid var(--vz-line); border-radius: 14px; display: grid; place-items: center; background: none; }
.vz-syms button[aria-checked="true"] { border-color: transparent; background: var(--c); color: #fff; }
.vz-pair { display: flex; flex-wrap: wrap; column-gap: 36px; }
.vz-details { position: relative; display: grid; gap: 8px; }
.vz-detail { display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 6px 12px; border: 1px solid var(--vz-line); border-radius: 14px; background: var(--vz-card); }
.vz-detail .vz-tx { flex: 1; min-width: 0; }
.vz-detail.vz-off > :is(.vz-tx, .vz-grip) { opacity: .55; }
.vz-detail.vz-lift { position: relative; z-index: 3; box-shadow: 0 10px 30px rgba(0, 0, 0, .25); }
.vz-details.vz-sorting::before { border-radius: 14px; }
.vz-note { display: flex; align-items: flex-start; gap: 12px; max-width: 460px; margin-top: 14px; padding: 14px; border-radius: 20px; background: color-mix(in srgb, var(--vz-text) 7%, var(--vz-card)); overflow-wrap: anywhere; }
.vz-note .vz-tx > * { display: block; }
.vz-noteicon { flex: none; display: grid; place-items: center; width: 38px; height: 38px; border-radius: 50%; background: var(--c); color: #fff; }
.vz-dev { display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 6px 0; }
.vz-dev > .vz-tx > b { font-weight: 500; }
.vz-dev + .vz-dev, .vz-dev + div > .vz-dev:first-child { border-top: 1px solid var(--vz-line); }

/* Ablauf einer Routine */
.vz-plan { max-width: 640px; margin: 0 auto; }
.vz-ask { display: flex; align-items: center; gap: 12px; padding: 12px 14px; margin-bottom: 18px; border-radius: 16px; background: var(--vz-soft); }
.vz-ask > :first-child { flex: none; }
.vz-ask > span:nth-child(2) { flex: 1; min-width: 0; line-height: 1.35; }
.vz-ask > input { flex: none; width: auto; min-width: 104px; text-align: center; font-weight: 600; }
.vz-at { --z: #d97706; display: grid; grid-template-columns: 74px 26px minmax(0, 1fr); column-gap: 8px; }
.vz-at.vz-first { --z: #0d9488; }
.vz-at.vz-last { --z: #64748b; }
.vz-time { padding-top: 3px; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
.vz-time small { display: block; color: var(--vz-muted); font-size: 12.5px; font-weight: 400; }
.vz-rail { position: relative; display: grid; justify-items: center; align-content: start; }
.vz-rail::before { content: ""; position: absolute; top: 0; bottom: 0; width: 2px; background: color-mix(in srgb, var(--z) 45%, transparent); }
.vz-at:first-child .vz-rail::before { top: 12px; }
.vz-last .vz-rail::before { bottom: auto; height: 12px; }
.vz-pause .vz-rail::before { background: repeating-linear-gradient(var(--vz-muted) 0 4px, transparent 4px 9px); opacity: .6; }
.vz-dot { position: relative; margin-top: 5px; width: 16px; height: 16px; border-radius: 50%; background: var(--z); box-shadow: 0 0 0 4px var(--vz-card); }
.vz-what { min-width: 0; padding: 2px 0 18px; overflow-wrap: anywhere; }
.vz-what > b { font-size: 16px; }
.vz-pause .vz-what { padding: 4px 0 16px; color: var(--vz-muted); font-size: 14px; line-height: 1.4; }
.vz-act { display: flex; align-items: center; gap: 10px; margin-top: 10px; line-height: 1.35; }
.vz-act small { display: block; color: var(--vz-muted); font-size: 13px; }
.vz-act.vz-skip { opacity: .62; }
.vz-act.vz-skip b { text-decoration: line-through; }
.vz-check { display: flex; gap: 8px; margin-top: 8px; padding: 8px 11px; border-radius: 12px; background: var(--vz-soft); font-size: 14px; line-height: 1.4; }
.vz-check svg { flex: none; margin-top: 1px; color: var(--vz-muted); }
.vz-check.vz-no { background: color-mix(in srgb, var(--vz-red) 10%, var(--vz-card)); }
.vz-check.vz-no svg, .vz-stops svg { color: var(--vz-red); }
.vz-stops { margin-top: 6px; padding: 14px; border: 1px solid color-mix(in srgb, var(--vz-red) 35%, var(--vz-line)); border-radius: 16px; background: color-mix(in srgb, var(--vz-red) 7%, var(--vz-card)); }
.vz-stops > b { display: block; margin-bottom: 6px; }
.vz-stops > div { display: flex; gap: 10px; padding: 4px 0; font-size: 14.5px; line-height: 1.4; overflow-wrap: anywhere; }
.vz-stops svg { flex: none; }
.vz-stops > p { margin: 8px 0 0; }

.vz-rules > :last-child { margin-bottom: 14px; }

/* Inhalt einer Meldung: Vorschau, Textfeld mit Bausteinen, Auswahl. --k ist die Farbe des Bausteins */
.vz-note .vz-tx { min-width: 0; line-height: 1.4; }
.vz-note .vz-tx > span { white-space: pre-line; }
.vz-form .vz-note { margin-top: 0; }
.vz-top { flex: none; padding: 0 22px 10px; }
.vz-top .vz-note { max-width: none; margin: 0; max-height: 30vh; overflow-y: auto; }
.vz-said { min-height: 112px; padding: 10px 14px; border: 1px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 14px; background: var(--vz-card); font-size: 16px; line-height: 2.1; white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; -webkit-user-select: text; }
.vz-said:focus { outline: 2px solid var(--vz-accent); outline-offset: -1px; }
.vz-tok { display: inline-flex; align-items: center; gap: 5px; max-width: 100%; height: 30px; margin: 0 1px; padding: 0 10px 0 8px; vertical-align: middle; border-radius: 10px; background: color-mix(in srgb, var(--k) 20%, var(--vz-card)); color: color-mix(in srgb, var(--k) 55%, var(--vz-text)); font-size: 14.5px; font-weight: 600; line-height: 30px; white-space: nowrap; cursor: grab; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
.vz-tok.vz-on { box-shadow: 0 0 0 2px var(--k); }
.vz-tok.vz-away { opacity: .35; }
.vz-tok.vz-ghost { position: fixed; inset: 0 auto auto 0; margin: 0; border: 0; overflow: visible; cursor: grabbing; pointer-events: none; box-shadow: 0 10px 30px rgba(0, 0, 0, .35); }
.vz-saidbox { position: relative; }
.vz-status { margin-top: 8px; }
.vz-caret { position: absolute; left: -1.5px; top: -15px; width: 3px; height: 30px; border-radius: 2px; background: var(--vz-accent); pointer-events: none; }
.vz-caret[hidden] { display: none; }
.vz-tok.vz-gone { opacity: .6; text-decoration: line-through; }
.vz-opt { margin-top: 10px; padding: 12px; border-radius: 14px; background: color-mix(in srgb, var(--k) 10%, var(--vz-card)); }
.vz-opt .vz-chips { margin-top: 10px; }
.vz-optrow { display: flex; align-items: center; gap: 10px; }
.vz-optrow .vz-tx { flex: 1; min-width: 0; }
.vz-pal { display: grid; gap: 12px; }
.vz-pal .vz-chips { margin-top: 6px; }
.vz-pal .vz-chip { border-color: color-mix(in srgb, var(--k) 40%, var(--vz-line)); }
.vz-pal .vz-chip svg { color: color-mix(in srgb, var(--k) 70%, var(--vz-text)); }

/* Eine Routine ersetzt die Standardmeldung: ausgegraut in der Liste */
.vz-instead { display: flex; align-items: flex-start; gap: 6px; margin-top: 4px; color: var(--vz-muted); font-size: 13px; line-height: 1.35; }
.vz-instead svg { flex: none; margin-top: 1px; opacity: .7; }

/* Ablauf aller Routinen und Meldungen: jede Zeile nennt ihre Herkunft */
.vz-asks { display: grid; gap: 8px; margin-bottom: 18px; }
.vz-asks .vz-ask { margin: 0; }
.vz-part { margin-top: 12px; }
.vz-what > .vz-part:first-child { margin-top: 0; }
.vz-from { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; }
.vz-src { display: inline-flex; align-items: center; gap: 6px; max-width: 100%; padding: 3px 10px 3px 8px; border-radius: 12px; background: color-mix(in srgb, var(--s) 20%, var(--vz-card)); font-size: 13.5px; font-weight: 600; line-height: 1.35; overflow-wrap: anywhere; }
.vz-src svg { flex: none; color: color-mix(in srgb, var(--s) 70%, var(--vz-text)); }
.vz-srcs { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0 4px; }
.vz-stops .vz-src svg { color: color-mix(in srgb, var(--s) 70%, var(--vz-text)); }
.vz-stops + .vz-check { margin-top: 12px; }

/* Statistik */
.vz-choose { display: grid; gap: 10px; }
.vz-choose .vz-seg { max-width: none; }
.vz-choose .vz-seg:last-child { grid-auto-columns: auto; }
.vz-choose .vz-seg:last-child button { flex-direction: row; min-height: 44px; white-space: nowrap; }
.vz-hero { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; min-height: 74px; margin: 12px 2px 8px; }
.vz-hero b { display: block; font-size: 40px; line-height: 1.1; letter-spacing: -.02em; }
.vz-hero b small { font-size: 20px; letter-spacing: 0; }
.vz-hero span { color: var(--vz-muted); font-size: 14.5px; line-height: 1.3; }
.vz-delta { flex: none; max-width: 48%; text-align: right; }
.vz-delta strong { display: block; font-size: 16px; font-weight: 600; }
.vz-plot { border-radius: 8px; touch-action: pan-y; cursor: crosshair; user-select: none; -webkit-user-select: none; }
.vz-plot svg { display: block; width: 100%; overflow: visible; }
.vz-plot text { fill: var(--vz-muted); font-size: 12.5px; font-variant-numeric: tabular-nums; }
.vz-lines line { stroke: var(--vz-line); }
.vz-lines .vz-floor { stroke: color-mix(in srgb, var(--vz-text) 30%, transparent); }
.vz-mean { stroke: var(--vz-muted); stroke-width: 1.5; stroke-dasharray: 6 4; }
.vz-bars path { fill: var(--c); transition: opacity .18s; }
.vz-bars.vz-on path:not(.vz-hit) { opacity: .38; }
.vz-facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(96px, 1fr)); gap: 10px; margin: 18px 0; }
.vz-facts > div { min-width: 0; padding: 10px 12px; border: 1px solid var(--vz-line); border-radius: 16px; overflow-wrap: anywhere; }
.vz-facts b { display: block; font-size: 17px; }
.vz-facts span { display: block; color: var(--vz-muted); font-size: 13px; line-height: 1.3; }

/* Protokoll */
/* Raster aus Knöpfen: ohne diese Zeilenhöhe behält Safari nach dem Drehen des iPhones die Höhe aus einem schmalen Zwischenschritt */
.vz-sums, .vz-pick { grid-auto-rows: max-content; }
.vz-sums { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }
.vz-sums > button { position: relative; min-width: 0; min-height: 44px; padding: 10px 26px 10px 14px; border: 1px solid var(--vz-line); border-radius: 16px; background: none; color: inherit; font: inherit; text-align: left; overflow-wrap: anywhere; cursor: pointer; transition: transform .1s ease-out, background .15s; }
.vz-sums > button:active { transform: scale(.97); background: var(--vz-soft); }
.vz-sums > button::after { content: ""; position: absolute; right: 14px; top: 50%; width: 7px; height: 7px; margin-top: -4px; border: solid var(--vz-muted); border-width: 2px 2px 0 0; rotate: 45deg; }
@media (hover: hover) { .vz-sums > button:hover { background: var(--vz-soft); } }
.vz-sums b { display: block; font-size: 19px; font-variant-numeric: tabular-nums; }
/* Die Leiste klebt beim Scrollen oben (Wunsch des Nutzers). Erst dann liegt mattes Glas dahinter: vorher sähe man es auf dem Verlauf des Fensters */
.vz-mark { display: block; height: 1px; margin-bottom: -1px; }
.vz-filter { position: sticky; top: calc(-1 * var(--vz-dt)); z-index: 2; display: flex; align-items: center; gap: 10px; margin: -8px -22px 0; padding: 8px 22px; border-bottom: 1px solid transparent; }
.vz-seek { flex: 1; min-width: 120px; }
.vz-seek .vz-search { margin: 0; background: var(--vz-card); }
.vz-selects { display: contents; }
.vz-filter, .vz-seek { transition: border-color .2s; }
.vz-filter.vz-stuck { border-color: var(--vz-line); background: var(--vz-glass); -webkit-backdrop-filter: blur(18px) saturate(1.6); backdrop-filter: blur(18px) saturate(1.6); }
@media (prefers-reduced-transparency: reduce) { .vz-filter.vz-stuck, .vz-stuck .vz-seek { background: color-mix(in srgb, var(--c) 12%, var(--vz-card)) !important; } }
.vz-selects .vz-select { max-width: 190px; font-size: 14px; }
.vz-programs { display: contents; }
.vz-sort { display: none; }
.vz-log { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
.vz-log th { padding: 0; text-align: left; font-weight: 600; }
.vz-log th button { min-height: 44px; padding: 0 6px; border: 0; background: none; color: var(--vz-muted); font-size: 13px; font-weight: 600; white-space: nowrap; }
.vz-log th[aria-sort] button { color: var(--vz-text); }
.vz-log th[aria-sort="descending"] button::after { content: " ↓"; }
.vz-log th[aria-sort="ascending"] button::after { content: " ↑"; }
.vz-log td { height: 48px; padding: 6px; border-top: 1px solid var(--vz-line); overflow-wrap: anywhere; }
.vz-log :is(.vz-c-duration, .vz-c-energy, .vz-c-water, .vz-c-emptied) { text-align: right; white-space: nowrap; }
.vz-log td.vz-c-finished { white-space: nowrap; }
.vz-log td.vz-c-emptied { color: var(--vz-muted); }
.vz-nowater .vz-c-water { display: none; }
.vz-aborted { color: light-dark(#b45309, #fbbf24); font-weight: 600; }

/* Vorschau der Live-Aktivität. Die Karten sehen aus wie auf dem Telefon, darum feste Farben statt jener des Designs */
.vz-live { display: grid; grid-template-columns: minmax(0, 1fr); gap: 0 28px; }
.vz-liveflips { display: flex; flex-wrap: wrap; gap: 8px 16px; margin-bottom: 10px; }
.vz-livenote { margin-top: 8px; line-height: 1.45; }
.vz-wall { max-width: 420px; padding: 14px 12px; border-radius: 22px; background: linear-gradient(140deg, #3b4a57, #5b4a55 55%, #2f3a33); }
.vz-spot { padding: 0; border: 0; background: none; color: inherit; font: inherit; text-align: left; touch-action: manipulation; -webkit-tap-highlight-color: transparent; }
.vz-spot .vz-livemark { border-radius: 6px; outline: 2px dashed rgba(255, 255, 255, .45); outline-offset: 3px; }
.vz-spot[aria-pressed="true"] .vz-livemark { outline: 2px solid #5eead4; }
.vz-ios { padding: 16px; border-radius: 26px; background: rgba(0, 0, 0, .72); color: #fff; display: grid; gap: 12px; }
.vz-ios.vz-tinted { background: color-mix(in srgb, var(--c) 38%, #0b0d12); }
.vz-iosrow { display: flex; align-items: flex-start; gap: 12px; }
.vz-liveicon { flex: none; width: 48px; height: 48px; border: 1px solid color-mix(in srgb, var(--c) 45%, transparent); border-radius: 12px; display: grid; place-items: center; background: color-mix(in srgb, var(--c) 25%, transparent); color: var(--c); }
.vz-tinted .vz-liveicon { color: color-mix(in srgb, var(--c) 75%, #fff); }
.vz-ioslines { flex: 1; min-width: 0; display: grid; justify-items: start; gap: 4px; font-size: 18px; line-height: 24px; font-variant-numeric: tabular-nums; }
.vz-ioslines b { max-width: 100%; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.vz-ioslines span { max-width: 100%; color: rgba(255, 255, 255, .72); }
.vz-ioslines .vz-long { font-size: 16px; line-height: 21px; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.vz-iosside { flex: none; min-width: 44px; min-height: 44px; font-size: 17px; line-height: 24px; font-weight: 600; text-align: right; display: flex; justify-content: flex-end; align-items: flex-start; }
/* Der Balken ist 10 px hoch, seine Taste ohne sichtbaren Platz 44 px */
.vz-railspot { display: block; width: 100%; }
button.vz-railspot { padding: 17px 0; margin: -17px 0; }
.vz-livebar { height: 10px; border-radius: 5px; background: rgba(255, 255, 255, .14); overflow: hidden; }
.vz-livebar i { display: block; height: 100%; border-radius: 5px; background: var(--c); }
.vz-tinted .vz-livebar i { background: color-mix(in srgb, var(--c) 75%, #fff); }
.vz-livegone .vz-livebar { background: none; }
.vz-android { display: flex; gap: 14px; padding: 14px 16px; border-radius: 26px; background: #e9edf7; color: #1d2433; font-size: 15px; line-height: 21px; }
.vz-android .vz-liveicon { width: 36px; height: 36px; margin-top: 4px; border: 0; border-radius: 50%; background: var(--c); color: #fff; }
.vz-android > div:last-child { flex: 1; min-width: 0; font-variant-numeric: tabular-nums; }
.vz-android .vz-spot .vz-livemark { outline-color: rgba(29, 36, 51, .35); }
.vz-android .vz-spot[aria-pressed="true"] .vz-livemark { outline-color: #0f766e; }
.vz-android :is(.vz-head2, .vz-androidtext) { display: flex; align-items: center; width: 100%; min-height: 44px; overflow-wrap: anywhere; }
.vz-androidtext { padding: 4px 0; }
.vz-android button.vz-railspot { padding: 20px 0; margin: -13px 0; }
.vz-android .vz-livebar { height: 5px; background: rgba(29, 36, 51, .18); }
.vz-android .vz-livegone .vz-livebar { background: none; }
@media (min-width: 701px) { .vz-live { grid-template-columns: minmax(0, 420px) minmax(0, 1fr); } }

/* Ausräumen erkennen: zwei Stufen, von einer Linie verbunden */
.vz-stages { display: grid; gap: 22px; margin: 0; padding: 0; list-style: none; }
.vz-stage { position: relative; display: grid; grid-template-columns: 28px minmax(0, 1fr); gap: 12px; }
.vz-stage:not(:last-child)::before { content: ""; position: absolute; left: 13px; top: 32px; bottom: -18px; width: 2px; background: var(--vz-line); }
.vz-stagenumber { width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; background: color-mix(in srgb, var(--vz-accent) 16%, transparent); color: var(--vz-accent); font-size: 13px; font-weight: 600; }
.vz-stage b { display: block; line-height: 28px; }
.vz-stage p { margin: 0; line-height: 1.45; }
.vz-stage .vz-sensors { margin-top: 12px; }
/* Gewählte Sensoren mit X, dahinter das Plus */
.vz-sensors .vz-chip { padding-right: 10px; }
.vz-sensors .vz-chip .vz-i:last-child { color: var(--vz-muted); }
.vz-addsensor { border-style: dashed; color: var(--vz-accent); }
.vz-sensors .vz-check { margin-top: 12px; }
.vz-sensorhead { margin: 18px 0 6px; color: var(--vz-muted); font-size: 13px; font-weight: 600; }
.vz-sensorlist { border: 1px solid var(--vz-line); border-radius: 16px; overflow: hidden; }
.vz-sensor { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 52px; padding: 8px 14px; border: 0; background: none; text-align: left; }
.vz-sensor + .vz-sensor { border-top: 1px solid var(--vz-line); }
.vz-sensor > .vz-i { color: var(--vz-muted); }
.vz-sensor .vz-tx { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.vz-tick { flex: none; width: 24px; height: 24px; border: 2px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 8px; display: grid; place-items: center; color: transparent; }
.vz-sensor[aria-pressed="true"] > .vz-i { color: var(--vz-accent); }
.vz-sensor[aria-pressed="true"] .vz-tick { border-color: var(--vz-accent); background: var(--vz-accent); color: var(--vz-on-accent); }

/* Bereiche und Ordnen */
.vz-frame { padding: 10px 14px 14px; border: 1.5px solid var(--vz-line); border-radius: 26px; }
section + .vz-frame { margin-top: 18px; }
.vz-fh { display: flex; align-items: center; gap: 10px; min-height: 44px; margin: 0 4px 6px; }
.vz-fh h2 { flex: 1; min-width: 0; font-size: 17px; font-weight: 600; overflow-wrap: anywhere; }
.vz-grid { position: relative; }
.vz-ordering .vz-fh .vz-btn, .vz-content:not(.vz-ordering) .vz-move, .vz-ordering .vz-tl .vz-ib:not(.vz-move) { display: none; }
.vz-ordering .vz-frame { border: 2px dashed color-mix(in srgb, var(--vz-accent) 55%, transparent); padding: 9.5px 13.5px 13.5px; }
.vz-ordering .vz-tile > .vz-btn { pointer-events: none; opacity: .5; }
.vz-move { cursor: grab; touch-action: none; user-select: none; -webkit-user-select: none; }
.vz-tile.vz-lift { position: relative; z-index: 3; box-shadow: 0 18px 40px rgba(0, 0, 0, .35); }
.vz-lift .vz-move { cursor: grabbing; }
.vz-sorting::before { content: ""; position: absolute; left: var(--h-left); top: var(--h-top); width: var(--h-width); height: var(--h-height); border: 2px dashed var(--vz-accent); border-radius: 22px; background: color-mix(in srgb, var(--vz-accent) 10%, transparent); }
/* Bereiche verschieben: beim Ziehen bleibt von jedem nur der Name */
.vz-areas { position: relative; }
.vz-fh .vz-move { margin-right: -4px; }
.vz-frame.vz-lift { position: relative; z-index: 4; background: var(--primary-background-color, #fafafa); box-shadow: 0 18px 40px rgba(0, 0, 0, .35); }
.vz-folded .vz-grid { display: none; }
.vz-folded.vz-sorting::before { border-radius: 26px; }

/* Fenster "Gerät" */
.vz-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 44px; }
.vz-cols h3 { margin-top: 20px; }
.vz-cols > div > h3:first-child { margin-top: 4px; }
.vz-set { display: flex; align-items: center; gap: 14px; min-height: 60px; padding: 8px 0; border-bottom: 1px solid var(--vz-line); }
.vz-set:last-child { border-bottom: 0; }
.vz-set > b { flex: 1; min-width: 0; font-weight: 500; overflow-wrap: anywhere; }
.vz-val { min-width: 0; color: var(--vz-muted); text-align: right; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.vz-set > .vz-val { max-width: 60%; }
.vz-num { display: flex; align-items: center; gap: 10px; min-width: 0; }
.vz-num input[type="range"] { width: 130px; height: 44px; margin: 0; accent-color: var(--vz-accent); }
.vz-num input[type="number"] { width: 72px; height: 44px; border: 1px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 12px; background: var(--vz-card); text-align: center; font-size: 16px; }
/* Selbst gezeichnet: das iPhone gibt eigenen Auswahlfeldern sonst nur 28 px Höhe und einen dunklen Pfeil. Das Grau des Pfeils passt zu hell und dunkel */
.vz-select { min-width: 0; max-width: 55%; min-height: 44px; margin: 0; padding: 0 36px 0 14px; border: 1px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 22px; background: var(--vz-card) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23808893' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 9.5l6 6 6-6'/%3E%3C/svg%3E") no-repeat right 12px center / 18px; font-size: 16px; text-align: left; text-overflow: ellipsis; -webkit-appearance: none; appearance: none; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.vz-select:disabled { cursor: default; }
.vz-select.vz-wide { width: 100%; max-width: none; font-size: 16px; }
.vz-set :is(input, select, .vz-tg):disabled { opacity: .45; }
.vz-more { margin-top: 12px; }
.vz-db .vz-notice { margin-bottom: 12px; }
.vz-db .vz-hint { margin: 10px 0; }

/* Bewegung: eigener Schalter je Maschine */
.vz-spin { transform-box: view-box; transform-origin: 100px 100px; }
.vz-cloth { transform-box: view-box; }
.vz-tile { --d: 2.6s; }
.vz-warm, .vz-crease { --d: 7s; }
:is(.vz-run, .vz-crease) .vz-spin { animation: vz-rot var(--d) linear infinite; }
:is(.vz-run, .vz-crease) .vz-cloth { animation: vz-tumble var(--d) linear infinite; animation-delay: calc(var(--d) * var(--p)); }
.vz-run .vz-water { animation: vz-wave 2.4s linear infinite; }
.vz-run .vz-bubble { animation: vz-bubble 2.6s ease-in infinite; }
:is(.vz-done, .vz-crease) :is(.vz-water, .vz-bubble) { display: none; }
.vz-still .vz-drum * { animation: none !important; }
@keyframes vz-rot { to { transform: rotate(360deg); } }
@keyframes vz-tumble { 22% { transform: translate(-44px, -22px) rotate(70deg); } 42% { transform: translate(-34px, -76px) rotate(140deg); } 52% { transform: translate(-4px, -84px) rotate(180deg); } 70% { transform: translate(24px, -14px) rotate(265deg); } 85% { transform: translate(16px, 4px) rotate(320deg); } 100% { transform: rotate(360deg); } }
@keyframes vz-wave { to { transform: translateX(-80px); } }
@keyframes vz-bubble { 20% { opacity: .8; } 100% { transform: translateY(-46px); opacity: 0; } }

/* Dialog */
.vz-dlg { width: min(1080px, calc(100vw - 40px)); height: min(840px, calc(100dvh - 40px)); max-width: none; max-height: none; padding: 0; border: 0; border-radius: 22px; background: var(--vz-card); color: var(--vz-text); overflow: hidden; box-shadow: 0 20px 60px rgba(0, 0, 0, .35); }
.vz-dlg[open] { display: flex; flex-direction: column; }
/* fit-content, nicht auto: auto streckt einen <dialog> über die ganze Höhe */
.vz-dlg.vz-small { width: min(400px, calc(100vw - 32px)); height: fit-content; max-height: calc(100dvh - 32px); }
.vz-dlg::backdrop { background: rgba(8, 14, 18, .5); }
/* Kopf jedes Fensters: Symbol, Name und Knöpfe überall am selben Ort (Wunsch des Nutzers), auch neben dem Stift oder einem langen Namen. Darum oben ausgerichtet und ohne Ausnahme für einzelne Fenster */
.vz-dh { --g: 12px; flex: none; display: flex; align-items: flex-start; gap: var(--g); padding: 14px 16px 10px 22px; }
.vz-dh > .vz-sym { margin-top: 4px; }
.vz-dh > .vz-ib + .vz-ib { margin-left: calc(var(--vz-gap) - var(--g)); }
.vz-headtx { flex: 1; min-width: 0; min-height: 44px; display: grid; align-content: start; outline: 0; }
.vz-headtx:has(> .vz-where:empty) { align-content: center; }
.vz-where { display: block; color: var(--vz-muted); font-size: 13px; }
.vz-name:has(input) + .vz-where { display: none; }
/* Fenster eines Geräts: derselbe Verlauf wie auf seiner Kachel (Entscheid des Nutzers). Nebentexte dunkler, damit sie darauf lesbar bleiben */
.vz-dlg.vz-hue {
  --vz-muted: color-mix(in srgb, var(--secondary-text-color, #5d6572) 55%, var(--vz-text));
  --vz-soft: color-mix(in srgb, var(--vz-text) 7%, transparent);
  /* Derselbe Verlauf, durchscheinend, für eine Leiste am oberen Rand */
  --vz-glass: linear-gradient(100deg, color-mix(in srgb, color-mix(in srgb, var(--c) 21%, var(--vz-card)) 84%, transparent), color-mix(in srgb, var(--vz-card) 84%, transparent) 75%);
  border: 1px solid color-mix(in srgb, var(--c) 30%, var(--vz-line)); background: linear-gradient(100deg, color-mix(in srgb, var(--c) 22%, var(--vz-card)) 0%, var(--vz-card) 70%);
}
.vz-dh h2 { font-size: 19px; font-weight: 600; overflow-wrap: anywhere; }
.vz-name { min-width: 0; display: flex; align-items: center; gap: 6px; }
.vz-name h2 { flex: 0 1 auto; }
/* Der Stift behält 44 px Tippfläche, macht die Zeile aber nicht höher */
.vz-name .vz-ib { margin-block: -12px; background: none; }
.vz-name .vz-input { max-width: 420px; font-size: 18px; font-weight: 600; }
.vz-name .vz-sub { margin-top: 4px; }
.vz-db { flex: 1; min-height: 0; overflow: auto; overscroll-behavior: contain; --vz-dt: 6px; padding: var(--vz-dt) 22px 20px; }
.vz-df { flex: none; display: flex; justify-content: flex-end; gap: 10px; padding: 12px 22px; border-top: 1px solid var(--vz-line); }
.vz-left { margin-right: auto; }
.vz-df > .vz-sub { align-self: center; }
.vz-prev { max-width: 360px; }
.vz-pane .vz-flow { max-width: none; margin: 0; }
/* Reiter stehen fest zwischen Kopf und Inhalt, nur der Inhalt rollt */
.vz-tabs { flex: none; padding: 6px 22px 8px; }
.vz-seg { position: relative; max-width: 540px; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 2px; padding: 3px; border-radius: 14px; background: var(--vz-soft); isolation: isolate; user-select: none; -webkit-user-select: none; }
.vz-seg button { display: flex; align-items: center; justify-content: center; gap: 6px; min-width: 0; min-height: 44px; padding: 0 6px; border: 0; border-radius: 11px; background: none; color: color-mix(in srgb, var(--vz-text) 72%, transparent); font-size: 13.5px; transition: color .22s ease; }
.vz-seg button:hover { color: var(--vz-text); }
.vz-seg button[aria-selected="true"] { color: var(--vz-accent); font-weight: 500; touch-action: pan-y; }
.vz-seg:not(.vz-dragging) button:active { transform: scale(.97); }
.vz-seg.vz-dragging button[aria-selected="true"]:not(.vz-near) { color: var(--vz-muted); font-weight: 400; }
.vz-seg.vz-dragging .vz-near { color: var(--vz-accent); }
.vz-pill { position: absolute; z-index: -1; top: 3px; bottom: 3px; left: 0; border-radius: 11px; background: var(--primary-background-color, #fafafa); box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--vz-text) 7%, transparent); pointer-events: none;
  transition: transform .46s cubic-bezier(.3, 1.35, .5, 1), width .46s cubic-bezier(.3, 1.35, .5, 1), opacity .46s ease; }
.vz-pill.vz-go { opacity: .8; }
@media (prefers-reduced-motion: reduce) { .vz-pill, .vz-seg button { transition: none; } }
.vz-row { display: flex; align-items: center; gap: 12px; padding: 12px 0; }
.vz-pane > * + *:not(.vz-flow, .vz-flow + *) { border-top: 1px solid var(--vz-line); }
.vz-extra { padding: 0 0 12px 4px; }
.vz-extra .vz-block { border-top: 1px solid var(--vz-line); margin-top: 12px; }
.vz-why { margin-bottom: 8px; line-height: 1.45; }
.vz-lead { padding: 12px 0; line-height: 1.5; }
/* Welches Gerät: Farbe, Symbol und Name wie auf seiner Kachel */
.vz-of { display: flex; align-items: center; gap: 6px; width: fit-content; max-width: 100%; margin: 5px 0 3px; padding: 3px 10px 3px 4px; border-radius: 99px; background: color-mix(in srgb, var(--c) 20%, var(--vz-card)); font-size: 13.5px; font-weight: 600; }
.vz-of > span:first-child { flex: none; display: grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; background: var(--c); color: #fff; }
.vz-badge { flex: none; width: 36px; height: 36px; border-radius: 11px; display: grid; place-items: center; background: color-mix(in srgb, var(--z, var(--vz-accent)) 15%, var(--vz-card)); color: color-mix(in srgb, var(--z, var(--vz-accent)) 80%, var(--vz-text)); }
.vz-tg { position: relative; flex: none; width: 46px; height: 28px; padding: 3px; border: 0; border-radius: 20px; background: color-mix(in srgb, var(--vz-text) 38%, var(--vz-card)); transition: background .2s; }
.vz-tg::before { content: ""; position: absolute; inset: -8px 0; }
.vz-tg::after { content: ""; display: block; width: 22px; height: 22px; border-radius: 50%; background: #fff; box-shadow: 0 1px 3px rgba(0, 0, 0, .3); transition: transform .25s cubic-bezier(.3, 1.3, .5, 1); }
.vz-tg[aria-checked="true"] { background: light-dark(#0f766e, #14a394); }
.vz-tg[aria-checked="true"]::after { transform: translateX(18px); }
.vz-section { padding: 10px 0; }
.vz-ch { display: block; margin-bottom: 6px; color: var(--vz-muted); font-size: 13px; font-weight: 600; }
.vz-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.vz-chip { min-height: 44px; max-width: 100%; padding: 6px 14px; border: 1px solid var(--vz-line); border-radius: 22px; background: var(--vz-card); display: inline-flex; align-items: center; gap: 7px; text-align: left; overflow-wrap: anywhere; transition: transform .12s; }
.vz-chip > span:last-child { min-width: 0; }
.vz-chip:is([aria-checked="true"], [aria-pressed="true"]) { border-color: var(--vz-accent); background: color-mix(in srgb, var(--vz-accent) 13%, var(--vz-card)); color: var(--vz-accent); font-weight: 600; }
.vz-chip.vz-missing { border-style: dashed; border-color: var(--vz-red); color: var(--vz-red); }
.vz-swatch { width: 44px; height: 44px; padding: 0; border: 4px solid var(--vz-card); border-radius: 50%; background: var(--s); box-shadow: 0 0 0 1px var(--vz-line); }
.vz-swatch[aria-checked="true"] { box-shadow: 0 0 0 3px var(--s); }
.vz-input { width: 100%; min-height: 44px; padding: 0 14px; border: 1px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 12px; background: var(--vz-card); font-size: 16px; }
.vz-field { display: block; padding: 10px 0 4px; }
.vz-times { display: flex; align-items: center; gap: 10px; }
.vz-times .vz-input { flex: 0 1 152px; min-width: 0; }
.vz-actions { display: flex; flex-wrap: wrap; gap: 8px; padding: 10px 0; }
.vz-atend { justify-content: flex-end; }
.vz-stepper, .vz-tone, .vz-volume { display: flex; align-items: center; gap: 8px; }
.vz-volume { gap: 12px; }
.vz-volume input[type="range"] { flex: 1; min-width: 0; height: 44px; margin: 0; accent-color: var(--vz-accent); }
.vz-stepper input, .vz-volume input[type="number"] { flex: none; width: 64px; height: 44px; border: 1px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 12px; background: var(--vz-card); text-align: center; font-size: 16px; appearance: textfield; }
.vz-stepper input::-webkit-inner-spin-button, .vz-volume input::-webkit-inner-spin-button { display: none; }
.vz-search { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; padding-left: 14px; border: 1px solid color-mix(in srgb, var(--vz-text) 30%, var(--vz-card)); border-radius: 22px; color: var(--vz-muted); }
.vz-search:focus-within { outline: 2px solid var(--vz-accent); outline-offset: 1px; }
.vz-search input { flex: 1; min-width: 0; height: 42px; border: 0; outline: 0; background: none; color: var(--vz-text); font-size: 16px; }
/* Filter der Auswahl: ohne Rand, damit sie sich von den Einträgen abheben; am Telefon eine Zeile zum Wischen */
.vz-groups { margin-bottom: 8px; }
.vz-groups .vz-chip { border-color: transparent; background: var(--vz-soft); font-size: 13px; }
.vz-groups .vz-chip[aria-checked="true"] { border-color: transparent; background: var(--vz-accent); color: var(--vz-on-accent); }
.vz-chosen { position: relative; z-index: 1; padding: 2px 2px 10px; }
.vz-hits { max-height: 230px; overflow: auto; padding: 2px; }

/* Ablauf */
.vz-flow { max-width: 640px; margin: 0 auto; }
.vz-step { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; padding: 12px; border: 1px solid var(--vz-line); border-radius: 16px; background: var(--vz-card); }
:is(.vz-step, .vz-chips) + .vz-step { margin-top: 10px; }
.vz-group { padding: 12px; border: 1.5px solid color-mix(in srgb, var(--z) 55%, var(--vz-card)); border-radius: 22px; background: color-mix(in srgb, var(--z) 6%, var(--vz-card)); }
.vz-group > .vz-step { padding: 0 0 8px; border: 0; background: none; }
.vz-group > .vz-step > .vz-form { padding: 4px 4px 0; }
.vz-in { margin-left: 4px; padding-left: 14px; border-left: 3px solid var(--z); }
.vz-again { display: flex; align-items: center; gap: 8px; margin-top: 6px; color: color-mix(in srgb, var(--z) 70%, var(--vz-text)); font-size: 13px; font-weight: 600; }
.vz-plus.vz-drop button > span { width: 100%; height: 8px; border: 0; border-radius: 8px; background: var(--vz-accent); }
.vz-plus.vz-drop button { width: 100%; }
.vz-plus.vz-drop svg { display: none; }
:is(.vz-step, .vz-group).vz-drag { position: relative; z-index: 2; box-shadow: 0 10px 30px rgba(0, 0, 0, .25); opacity: .88; transform-origin: 20px 34px; }
/* Beim Ziehen nur die Kopfzeile: sonst müsste man eine Gruppe an ihrem ganzen Inhalt vorbeiziehen */
.vz-drag :is(.vz-form, .vz-in, .vz-again) { display: none; }
/* Die gezogene Karte ist schmaler: rechts bleibt sichtbar, wo sie hinkommt */
.vz-group:has(.vz-drop) { border-color: var(--vz-accent); box-shadow: 0 0 0 2px var(--vz-accent); }
.vz-openstep { border-color: color-mix(in srgb, var(--z, var(--vz-accent)) 60%, var(--vz-card)); }
.vz-form { flex: 0 0 100%; min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr); gap: 6px; }
.vz-acts { display: flex; gap: var(--vz-gap); }
.vz-grip { flex: none; width: 32px; height: 44px; margin: 0 -6px 0 -8px; padding: 0; border: 0; display: grid; place-items: center; background: none; color: var(--vz-muted); cursor: grab; touch-action: none; }
.vz-lab { margin: 16px 0 6px; color: var(--vz-muted); font-size: 13px; font-weight: 700; }
.vz-plus { display: flex; flex-direction: column; align-items: center; }
.vz-plus::before, .vz-plus::after { content: ""; width: 2px; height: 9px; background: var(--vz-line); }
.vz-plus button { width: 44px; height: 44px; margin: -6px 0; padding: 0; border: 0; display: grid; place-items: center; background: none; }
.vz-plus button span { display: grid; place-items: center; }
.vz-plus button > span { width: 28px; height: 28px; border: 1.5px dashed var(--vz-accent); border-radius: 50%; color: var(--vz-accent); }
.vz-gap { padding: 10px 0; }
.vz-pick { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; padding: 12px; border-radius: 16px; background: color-mix(in srgb, var(--vz-accent) 7%, var(--vz-card)); }
.vz-pick > button:not(.vz-btn) { display: flex; align-items: center; gap: 10px; min-height: 60px; padding: 10px; border: 1px solid var(--vz-line); border-radius: 14px; background: var(--vz-card); text-align: left; }
.vz-pick b, .vz-pick .vz-sub { display: block; }
.vz-cond { padding: 0; gap: 0; }
.vz-cond button { min-width: 40px; min-height: 42px; padding: 6px 4px 6px 14px; display: flex; align-items: center; gap: 7px; border: 0; background: none; text-align: left; }
.vz-cond button + button { padding: 0 10px; justify-content: center; color: var(--vz-muted); }
.vz-todo { color: var(--vz-red); }
.vz-end { padding: 4px 0; text-align: center; }
.vz-toast { position: fixed; inset: auto auto calc(28px + var(--safe-area-inset-bottom, 0px)) 50%; transform: translateX(-50%); width: max-content; max-width: min(460px, calc(100vw - 32px)); margin: 0; padding: 12px 18px; border: 0; border-radius: 16px; background: #1f2a30; color: #fff; box-shadow: 0 8px 30px rgba(0, 0, 0, .35); }
.vz-toast:popover-open { display: flex; align-items: center; gap: 10px; }
.vz-toast.vz-error { background: #8e1f1f; }

@media (prefers-reduced-motion: no-preference) {
  .vz-dlg[open] { animation: vz-in .26s cubic-bezier(.2, .9, .3, 1); }
  @keyframes vz-in { from { opacity: 0; transform: translateY(16px) scale(.98); } }
}
@media (max-width: 700px) {
  :host { --vz-px: 14px; }
  .vz-toast { inset: calc(12px + var(--safe-area-inset-top, 0px)) auto auto 50%; }
  .vz-grid { gap: 14px; }
  .vz-dlg:not(.vz-small) { width: 100vw; height: 100dvh; margin: 0; border: 0; border-radius: 0; padding: var(--safe-area-inset-top, 0px) 0 var(--safe-area-inset-bottom, 0px); }
  .vz-dh { --g: 8px; padding-left: 16px; }
  .vz-name { gap: 0; }
  .vz-name .vz-ib { margin-inline: -4px -8px; }
  .vz-tabs { padding: 4px 16px 8px; }
  .vz-db { --vz-dt: 4px; padding: var(--vz-dt) 16px 16px; }
  .vz-top { padding: 0 16px 10px; }
  .vz-df { flex-wrap: wrap; padding: 12px 16px; }
  .vz-df .vz-btn { flex: 1; }
  .vz-df .vz-left { flex: 1 0 100%; }
  .vz-cols { grid-template-columns: minmax(0, 1fr); }
  .vz-cols > div + div > h3:first-child { margin-top: 20px; }
  .vz-frame { padding: 6px 10px 10px; }
  .vz-ordering .vz-frame { padding: 5.5px 9.5px 9.5px; }
  .vz-num input[type="range"] { width: 104px; }
  .vz-sums { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  /* Nur die Suche klebt, sonst bliebe auf dem Telefon zu wenig Platz für die Liste */
  .vz-filter { display: contents; }
  .vz-seek { position: sticky; top: calc(-1 * var(--vz-dt)); z-index: 2; margin: -8px -16px 0; padding: 8px 16px; border-bottom: 1px solid transparent; }
  .vz-seek .vz-search { border-radius: 24px; }
  .vz-seek input { height: 46px; }
  .vz-stuck .vz-seek { border-color: var(--vz-line); background: var(--vz-glass); -webkit-backdrop-filter: blur(18px) saturate(1.6); backdrop-filter: blur(18px) saturate(1.6); }
  .vz-selects { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin: 2px 0 14px; }
  .vz-groups { overflow-x: auto; scrollbar-width: none; padding: 2px; }
  .vz-groups .vz-chips { flex-wrap: nowrap; width: max-content; }
  .vz-selects .vz-select { width: 100%; max-width: none; min-height: 48px; border-radius: 24px; font-size: 16px; }
  .vz-sort { display: block; }
  .vz-log, .vz-log tbody { display: block; }
  .vz-log thead, .vz-log td.vz-c-emptied:not([data-label]) { display: none; }
  .vz-log tr { display: grid; grid-template: "p e w" auto "f d d" auto "x x x" auto / minmax(0, 1fr) auto auto; gap: 2px 12px; padding: 11px 2px; border-top: 1px solid var(--vz-line); }
  .vz-log td { height: auto; padding: 0; border: 0; }
  .vz-log td.vz-c-program { grid-area: p; font-size: 15px; font-weight: 600; }
  .vz-log td.vz-c-energy { grid-area: e; }
  .vz-log td.vz-c-water { grid-area: w; }
  .vz-log td:is(.vz-c-finished, .vz-c-duration) { color: var(--vz-muted); font-size: 13px; }
  .vz-log td.vz-c-finished { grid-area: f; }
  .vz-log td.vz-c-duration { grid-area: d; }
  .vz-log td.vz-c-emptied { grid-area: x; text-align: left; white-space: normal; font-size: 13px; }
  .vz-log td:is(.vz-c-duration, .vz-c-emptied)::before { content: attr(data-label) " "; }
  .vz-log td.vz-c-emptied[data-sign]::after { content: " · " attr(data-sign); }
  .vz-in { margin-left: 0; padding-left: 8px; }
  .vz-group .vz-pick { grid-template-columns: minmax(0, 1fr); }
  .vz-seg button { flex-direction: column; gap: 2px; min-height: 52px; font-size: 12px; }
  .vz-choose .vz-seg:last-child { gap: 0; }
  .vz-flow .vz-step[data-step] > .vz-acts, .vz-group > .vz-step > .vz-acts, .vz-flow > .vz-step[data-id] > .vz-acts { width: 100%; justify-content: flex-end; }
}
/* Reicht die Breite nicht für Namen und Knöpfe, rücken die Knöpfe neben die Trommel, damit der Name die ganze Zeile hat */
.vz-tile:has(> .vz-knobs) { container-type: inline-size; }
@container (max-width: 380px) {
  .vz-knobs { flex-wrap: wrap; justify-content: flex-end; row-gap: 14px; position: relative; z-index: 1; pointer-events: none; }
  .vz-knobs > .vz-tx { flex-basis: calc(100% - 60px); }
  .vz-knobs > .vz-ib { pointer-events: auto; }
  .vz-knobs + .vz-ringrow { margin-top: -58px; gap: 12px; }
  .vz-knobs + .vz-ringrow > .vz-info { padding-top: 54px; }
  /* Drei Knöpfe brauchen 188 px, die Trommel nimmt den Rest */
  .vz-knobs + .vz-ringrow > .vz-ring { width: min(136px, calc(100cqw - 200px)); height: auto; aspect-ratio: 1; }
  .vz-knobs + .vz-ringrow .vz-drum { inset: 10.3%; }
}
/* Sehr schmal: die Knöpfe haben eine eigene Zeile */
@container (max-width: 295px) {
  .vz-knobs + .vz-ringrow { margin-top: 0; }
  .vz-knobs + .vz-ringrow > .vz-info { padding-top: 0; }
  .vz-knobs + .vz-ringrow > .vz-ring { width: 112px; }
}
@media (max-width: 380px) { .vz-head { gap: 4px; } .vz-menu { margin-right: -4px; } .vz-head h1 { margin-left: 2px; font-size: 18px; } .vz-logo svg { width: 30px; height: 30px; } }
/* Neben Stift, Knopf und X muss "Waschmaschine" auf eine Zeile passen */
@media (max-width: 380px) { .vz-dh h2 { font-size: 17px; } }
@media (max-width: 370px) { .vz-dh { padding-inline: 12px; } }
@media (max-width: 360px) { .vz-ringrow { flex-wrap: wrap; } .vz-pick { grid-template-columns: minmax(0, 1fr); } }
`;
