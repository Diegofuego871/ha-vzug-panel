// Startet den HA-Nachbau und alle Suiten (oder die mit den genannten Namensanfängen), PANEL_JOBS gleichzeitig (Standard 2). Exit-Code 1 bei Fehlern.
import { spawn } from "node:child_process";
import { readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { PORT } from "./lib.mjs";
import { startServer } from "./server.mjs";

const dir = fileURLToPath(new URL("./suites/", import.meta.url));
const wanted = process.argv.slice(2);
const queue = readdirSync(dir).filter((f) => f.endsWith("-e2e.mjs") && (!wanted.length || wanted.some((w) => f.startsWith(w)))).sort();
if (!queue.length) {
  console.log("Keine Suite gefunden");
  process.exit(1);
}
const server = await startServer(PORT);
let bad = 0;

const runOne = (suite) =>
  new Promise((ok) => {
    const child = spawn(process.execPath, [dir + suite], { stdio: ["ignore", "pipe", "pipe"] });
    let text = "";
    child.stdout.on("data", (d) => (text += d));
    child.stderr.on("data", (d) => (text += d));
    child.on("close", (code) => {
      const pass = (text.match(/^PASS/gm) || []).length;
      // Eine Suite ohne eine einzige Prüfung gilt als Fehler
      const failed = code !== 0 || pass === 0;
      bad += failed ? 1 : 0;
      console.log(`${failed ? "✗" : "✓"} ${suite}: ${pass} bestanden${failed ? `, Exit ${code}\n${text}` : ""}`);
      ok();
    });
  });

const jobs = Math.max(1, Number(process.env.PANEL_JOBS) || 2);
await Promise.all(Array.from({ length: jobs }, async () => {
  while (queue.length) await runOne(queue.shift());
}));
server.close();
process.exit(bad ? 1 : 0);
