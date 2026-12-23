// Zeichnet die GIFs (Telefon, dunkel) und je ein Standbild (Desktop, hell) mit dem echten Panel: node src/build.mjs [a b c d e]. Einzelbilder nach $FRAMES.
import { mkdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { launch, open, PORT } from "../../../../tests/panel/lib.mjs";
import { startServer } from "../../../../tests/panel/server.mjs";

const out = fileURLToPath(new URL("../", import.meta.url));
const code = readFileSync(new URL("./egg.js", import.meta.url), "utf-8");
const NAMES = { a: "karte-a", b: "trommel-b", c: "schleudern-c", d: "bullauge-d", e: "blasen-e" };
const FPS = 20, LENGTH = 7;
const wanted = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(NAMES);
const server = await startServer(PORT);
const browser = await launch();
const ready = async (mobile) => {
  const p = await open(browser, { mobile, theme: mobile ? "dark" : "light" });
  await p.page.evaluate(() => {
    const d = window.__server.devices;
    d[0].name = "Waschmaschine"; d[2].status = null; Object.assign(d[1], { phase: "idle", status: null, finished: null, last_program: "Normal trocken", last_finished: new Date(Date.now() - 9e6).toISOString() }); d[1].options.color = "#2563eb";
    window.__publish();
  });
  await p.page.waitForTimeout(300);
  const frame = p.page.frames().find((f) => f !== p.page.mainFrame());
  await frame.addScriptTag({ content: code });
  return { ...p, inner: frame };
};
await Promise.all(wanted.map(async (v) => {
  const dir = `${process.env.FRAMES}/${v}`;
  mkdirSync(dir, { recursive: true });
  const m = await ready(true);
  await m.inner.evaluate((x) => { window.__draw = window.__egg(x); }, v);
  for (let i = 0; i < FPS * LENGTH; i += 1) {
    await m.inner.evaluate((t) => window.__draw(t), i / FPS);
    await m.page.screenshot({ path: `${dir}/${String(i).padStart(3, "0")}.png`, scale: "css" });
  }
  const d = await ready(false);
  await d.inner.evaluate((x) => { window.__draw = window.__egg(x); window.__draw(0.9); window.__draw(6.4); }, v);
  await d.page.screenshot({ path: `${out}${NAMES[v]}-desktop.png` });
}));
await browser.close();
server.close();
process.exit(0);
