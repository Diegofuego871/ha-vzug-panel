// Zeichnet die Entwürfe mit dem echten Panel: Nur settings-dialog.js wird beim Laden ergänzt. node docs/mockups/kontakt-v1/src/build.mjs
import { fileURLToPath } from "node:url";
import { launch, open, PORT } from "../../../../tests/panel/lib.mjs";
import { startServer } from "../../../../tests/panel/server.mjs";

const out = fileURLToPath(new URL("../", import.meta.url));
const REMIND = 'visitPicker(t, choices.visits, draft.remind_unless, set("remind_unless"))';
// Auswahl mit Hinweis, sobald ein Bewegungsmelder dabei ist
const PICK = `(() => {
  draft.unloaded_by ??= ["binary_sensor.wm_tuer", "binary_sensor.keller"];
  const items = choices.visits.map((i) => ({ ...i, iconName: i.kind, group: i.kind }));
  const warn = h("div", { class: "vz-check" }, icon("alert", 18), h("span", {}, "Ein Bewegungsmelder löst auch aus, wenn jemand nur vorbeigeht."));
  const show = () => { warn.hidden = !choices.visits.some((i) => i.kind === "motion" && draft.unloaded_by.includes(i.id)); };
  show();
  return h("div", {}, section("Türen und Melder", h("p", { class: "vz-sub vz-why" }, "Wähle beliebig viele. Es genügt, wenn nach dem Ende einer davon auslöst."),
    picker(t, { label: "Türen und Melder", multi: true, items, value: draft.unloaded_by, onChange: (v) => { draft.unloaded_by = v; show(); } })), warn,
    h("p", { class: "vz-sub vz-lead" }, "Danach enden Erinnerungen, Wiederholungen und die Live-Aktivität, genau wie beim Tippen."));
})()`;
const ROW = `toggleRow({ iconName: "door", color: "#0d9488", title: "Von selbst ausgeräumt", text: "Eine Tür oder ein Melder zählt wie der Tipp auf \\"Ausgeräumt\\"", value: true, onChange: () => {}, key: "unloaded", extra: ${PICK} })`;
const VARIANTS = {
  "zeile-a": { tab: "push", at: "unloaded", patch: (s) => s.replace("detailsPart(), othersPart()]", `detailsPart(), othersPart(), ${ROW}]`) },
  "reiter-b": { tab: "unloaded", at: null, patch: (s) => s.replace('["live", "cell"]].map(([id, iconName]) => ({ id, iconName, label: t(`tab_${id}`) }))', '["live", "cell"], ["unloaded", "door"]].map(([id, iconName]) => ({ id, iconName, label: id === "unloaded" ? "Ausgeräumt" : t(`tab_${id}`) }))').replace("    live: () => {", `    unloaded: () => [${ROW}],\n    live: () => {`) },
  "erinnerung-c": { tab: "push", at: "remind", patch: (s) => s.replace(REMIND, `${REMIND}, section("Gilt als ausgeräumt", h("p", { class: "vz-sub vz-why" }, "Löst einer davon aus, zählt es wie der Tipp auf \\"Ausgeräumt\\"."), picker(t, { label: "Gilt als ausgeräumt", multi: true, items: choices.visits.map((i) => ({ ...i, iconName: i.kind })), value: ["binary_sensor.wm_tuer"], onChange: () => {} }))`) },
};
const server = await startServer(PORT);
const browser = await launch();
for (const [name, { tab, at, patch }] of Object.entries(VARIANTS)) for (const mobile of [true, false]) {
  const patched = { newContext: async (options) => {
    const ctx = await browser.newContext({ ...options, deviceScaleFactor: 2 });
    await ctx.route("**/settings-dialog.js*", async (route) => {
      const answer = await route.fetch(), before = await answer.text(), body = patch(before.replace("structuredClone(device().options);", `structuredClone(device().options); Object.assign(draft, { push: true, recipients: ["notify.mobile_app_anna"], remind: true, remind_unless: ["binary_sensor.flur"] });`));
      if (body === before) throw new Error(`${name}: nichts ersetzt`);
      await route.fulfill({ response: answer, body });
    });
    return ctx;
  } };
  const p = await open(patched, { mobile, theme: mobile ? "dark" : "light" });
  await p.page.evaluate(() => {
    window.__server.visits = [{ id: "binary_sensor.wm_tuer", name: "Kontakt Waschmaschinentür", kind: "door" }, { id: "binary_sensor.keller", name: "Bewegung Keller", kind: "motion" }];
  });
  await p.frame.locator('.vz-tile [title="Einstellungen"], .vz-tile [data-key^="settings"]').first().click();
  await p.frame.locator(`[data-tab="${tab}"]`).click();
  if (at) await p.frame.locator(`[data-key="${at}"]`).evaluate((el) => { const box = el.closest(".vz-db"); box.scrollTop += el.getBoundingClientRect().top - box.getBoundingClientRect().top - 24; });
  await p.page.waitForTimeout(500);
  await p.page.screenshot({ path: `${out}${name}-${mobile ? "telefon" : "desktop"}.png` });
  if (p.errors.length) console.log(name, p.errors);
  await p.ctx.close();
}
await browser.close();
server.close();
process.exit(0);
