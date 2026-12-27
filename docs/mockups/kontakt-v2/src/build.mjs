// Zeichnet die Entwürfe mit dem echten Panel: Nur settings-dialog.js wird beim Laden ergänzt. node docs/mockups/kontakt-v2/src/build.mjs
import { fileURLToPath } from "node:url";
import { launch, open, PORT } from "../../../../tests/panel/lib.mjs";
import { startServer } from "../../../../tests/panel/server.mjs";

const out = fileURLToPath(new URL("../", import.meta.url));
const CSS = `
.mk-steps { display: grid; gap: 22px; }
.mk-step { position: relative; display: grid; grid-template-columns: 28px minmax(0, 1fr); gap: 12px; }
.mk-step:not(:last-child)::before { content: ""; position: absolute; left: 13px; top: 32px; bottom: -18px; width: 2px; background: var(--vz-line); }
.mk-n { width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; background: color-mix(in srgb, var(--vz-accent) 16%, transparent); color: var(--vz-accent); font-weight: 600; font-size: 13px; }
.mk-step b { display: block; line-height: 28px; } .mk-step .vz-sub { display: block; }
.mk-picked { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.mk-picked .vz-chip { padding-right: 10px; } .mk-picked .vz-chip .vz-i:last-child { opacity: .75; margin-left: 2px; }
.mk-add { border-style: dashed; color: var(--vz-accent); }
.mk-why { margin-top: 12px; }
.mk-list { border: 1px solid var(--vz-line); border-radius: 16px; background: var(--vz-card); overflow: hidden; }
.mk-line { display: flex; align-items: center; gap: 12px; min-height: 60px; padding: 8px 8px 8px 14px; width: 100%; border: 0; background: none; text-align: left; }
.mk-line + .mk-line { border-top: 1px solid var(--vz-line); }
.mk-line .vz-tx { flex: 1; min-width: 0; } .mk-line > .vz-i { color: var(--vz-muted); }
.mk-line.mk-plus { color: var(--vz-accent); font-weight: 600; } .mk-line.mk-plus > .vz-i { color: inherit; }
.mk-line .vz-tg { margin-right: 8px; }
.mk-pills { display: flex; gap: 8px; margin: 10px 0 0; }
.mk-pills .vz-chip { flex: none; border-color: transparent; background: var(--vz-soft); font-size: 13px; }
.mk-pills .vz-chip[aria-checked="true"] { background: var(--vz-accent); color: var(--vz-on-accent); }
.mk-areas { flex-wrap: wrap; }
.mk-head { margin: 18px 0 6px; font-weight: 600; color: var(--vz-muted); font-size: 13px; }
.mk-box { width: 24px; height: 24px; border-radius: 8px; border: 2px solid var(--vz-line); display: grid; place-items: center; margin-right: 6px; flex: none; }
.mk-on .mk-box { background: var(--vz-accent); border-color: var(--vz-accent); color: var(--vz-on-accent); }
.mk-on > .vz-i { color: var(--vz-accent); }
@media (max-width: 700px) { .mk-areas { flex-wrap: nowrap; overflow-x: auto; margin-inline: -16px; padding-inline: 16px; scrollbar-width: none; } }`;
const PARTS = `
const MK = [["Kontakt Waschmaschinentür", "door", "Waschküche"], ["Tür Waschküche", "door", "Waschküche"], ["Bewegung Waschküche", "motion", "Waschküche"], ["Bewegung Bad", "motion", "Bad"], ["Fenster Bad", "door", "Bad"], ["Bewegung Büro", "motion", "Büro"], ["Bewegung Flur", "motion", "Flur"], ["Haustür", "door", "Flur"], ["Garagentor", "door", "Garage"], ["Bewegung Garage", "motion", "Garage"], ["Bewegung Keller", "motion", "Keller"], ["Kellertür", "door", "Keller"], ["Bewegung Küche", "motion", "Küche"], ["Balkontür", "door", "Wohnzimmer"], ["Präsenz Wohnzimmer", "motion", "Wohnzimmer"]].map(([name, kind, area]) => ({ name, kind, area }));
const picked = MK.slice(0, 1).concat(MK[2]);
const mkWindow = () => {
  const pills = (items, on, extra = "") => h("div", { class: "mk-pills " + extra, role: "radiogroup" }, items.map(([label, iconName]) => h("button", { type: "button", class: "vz-chip", role: "radio", "aria-checked": String(label === on) }, iconName && icon(iconName, 18), h("span", {}, label))));
  const areas = [...new Set(MK.map((i) => i.area))];
  const win = openDialog(root, t, { title: "Sensoren wählen", body: h("div", {},
    h("label", { class: "vz-search" }, icon("search", 18), h("input", { type: "search", placeholder: t("search") })),
    pills([["Alle Arten"], ["Türen und Fenster", "door"], ["Bewegung", "motion"]], "Alle Arten", "mk-areas"),
    pills([["Alle Bereiche"], ...areas.map((a) => [a])], "Alle Bereiche", "mk-areas"),
    areas.map((a) => h("div", {}, h("p", { class: "mk-head" }, a === "Waschküche" ? "Waschküche · Bereich dieser Maschine" : a), h("div", { class: "mk-list" }, MK.filter((i) => i.area === a).map((i) => h("button", { type: "button", class: "mk-line" + (picked.includes(i) ? " mk-on" : "") }, icon(i.kind, 20), h("span", { class: "vz-tx" }, i.name), h("span", { class: "mk-box" }, picked.includes(i) && icon("check", 16)))))))),
    footer: [h("span", { class: "vz-sub vz-left" }, "2 gewählt"), button("Übernehmen", { iconName: "check", primary: true, onclick: () => win.close() })] });
};
const mkChips = () => h("div", { class: "mk-picked" }, picked.map((i) => h("button", { type: "button", class: "vz-chip", "aria-label": i.name + " entfernen" }, icon(i.kind, 18), h("span", {}, i.name), icon("close", 16))), h("button", { type: "button", class: "vz-chip mk-add", "data-key": "mkadd", onclick: mkWindow }, icon("plus", 18), h("span", {}, "Sensor hinzufügen")));
const mkWarn = () => h("div", { class: "vz-check mk-why" }, icon("alert", 18), h("span", {}, "Ein Bewegungsmelder löst auch aus, wenn jemand nur vorbeigeht."));
const AUTO = "Aus Zeichen der Maschine, etwa wenn sie nach dem Ende ausgeschaltet oder geweckt wird. Die Zeit steht im Protokoll.", SENS = "Löst nach dem Ende einer davon aus, gilt das wie der Tipp auf \\"Ausgeräumt\\": Erinnerungen und Live-Aktivität enden.";
`;
const step = (n, title, text, more = "null") => `h("div", { class: "mk-step" }, h("span", { class: "mk-n" }, "${n}"), h("div", {}, h("b", {}, "${title}"), h("span", { class: "vz-sub" }, ${text}), ${more}))`;
const TITLE = 'title: "Ausräumen erkennen", text: "Auch wenn niemand \\"Ausgeräumt\\" tippt"';
const VARIANTS = {
  "stufen-a": `toggleRow({ iconName: "door", color: "#0d9488", ${TITLE}, value: true, onChange: () => {}, key: "mk", extra: h("div", { class: "mk-steps" }, ${step(1, "Automatisch", "AUTO")}, ${step(2, "Zusätzlich mit Sensoren", "SENS", 'h("div", {}, mkChips(), mkWarn())')}) })`,
  "schalter-b": `toggleRow({ iconName: "sync", color: "#0d9488", title: "Ausräumen automatisch erkennen", text: AUTO, value: true, onChange: () => {}, key: "mk" }), toggleRow({ iconName: "door", color: "#0d9488", title: "Ausräumen mit Sensoren erkennen", text: SENS, value: true, onChange: () => {}, extra: h("div", {}, mkChips(), mkWarn()) })`,
  "liste-c": `section("Ausräumen erkennen", h("p", { class: "vz-sub vz-why", "data-key": "mk" }, "Auch wenn niemand \\"Ausgeräumt\\" tippt. Ein Sensor zählt wie der Tipp, die Automatik füllt nur das Protokoll."), h("div", { class: "mk-list" }, h("div", { class: "mk-line" }, icon("sync", 20), h("div", { class: "vz-tx" }, h("b", {}, "Automatisch"), h("span", { class: "vz-sub" }, "Aus Zeichen der Maschine")), toggle("Automatisch", true, () => {})), picked.map((i) => h("div", { class: "mk-line" }, icon(i.kind, 20), h("div", { class: "vz-tx" }, h("b", {}, i.name), h("span", { class: "vz-sub" }, i.area)), iconButton("close", "Entfernen", () => {}))), h("button", { type: "button", class: "mk-line mk-plus", "data-key": "mkadd", onclick: mkWindow }, icon("plus", 20), h("span", {}, "Sensor hinzufügen"))), mkWarn())`,
};
const server = await startServer(PORT);
const browser = await launch();
for (const [name, part] of Object.entries(VARIANTS)) for (const mobile of [true, false]) {
  const patched = { newContext: async (options) => {
    const ctx = await browser.newContext({ ...options, deviceScaleFactor: 2 });
    await ctx.route("**/settings-dialog.js*", async (route) => {
      const answer = await route.fetch(), before = await answer.text();
      const body = before.replace("detailsPart(), othersPart()]", () => `detailsPart(), othersPart(), ${part}]`).replace("  const panes = {", () => `${PARTS}\n  const panes = {`);
      if (body.length < before.length + PARTS.length + part.length) throw new Error(`${name}: nicht alles ersetzt`);
      await route.fulfill({ response: answer, body });
    });
    return ctx;
  } };
  const p = await open(patched, { mobile, theme: mobile ? "dark" : "light" });
  const shoot = async (file) => { await p.page.waitForTimeout(450); await p.page.screenshot({ path: `${out}${file}-${mobile ? "telefon" : "desktop"}.png` }); };
  await p.frame.locator('.vz-tile [title="Einstellungen"]').first().click();
  await p.frame.locator(".vz-dlg").first().evaluate((el, css) => { const sheet = document.createElement("style"); sheet.textContent = css; el.getRootNode().append(sheet); }, CSS);
  await p.frame.locator('[data-tab="push"]').click();
  await p.frame.locator('[data-key="mk"]').evaluate((el) => { const box = el.closest(".vz-db"); box.scrollTop += el.getBoundingClientRect().top - box.getBoundingClientRect().top - 50; });
  await shoot(name);
  if (name === "stufen-a") { await p.frame.locator('[data-key="mkadd"]').click(); await shoot("fenster"); }
  if (p.errors.length) console.log(name, p.errors);
  await p.ctx.close();
}
await browser.close();
server.close();
process.exit(0);
