// Statischer Server für den HA-Nachbau: /vzug_panel_files/* kommt direkt aus custom_components (das getestete Panel), alles andere aus sim/.
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = fileURLToPath(new URL(".", import.meta.url));
const panelDir = join(here, "..", "..", "custom_components", "vzug_panel", "panel");
const TYPES = { ".mp3": "audio/mpeg", ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8" };
const PREFIX = "/vzug_panel_files/";

function resolve(url) {
  const path = decodeURIComponent(new URL(url, "http://x").pathname);
  if (path.includes("..")) return null;
  if (path.startsWith(PREFIX)) return join(panelDir, path.slice(PREFIX.length));
  const tone = path.match(/^\/api\/vzug_panel\/sound\/1\/(\w+)\.mp3$/);
  if (tone) return join(panelDir, "..", "sounds", `${tone[1]}-1.mp3`);
  return join(here, "sim", path === "/" ? "ha-sim.html" : path);
}

export function startServer(port) {
  const server = createServer(async (req, res) => {
    if (req.url.startsWith("/favicon.ico")) return res.writeHead(204).end();
    try {
      const file = resolve(req.url);
      const body = await readFile(file);
      res.writeHead(200, { "content-type": TYPES[extname(file)] || "application/octet-stream", "cache-control": "no-store" });
      res.end(body);
    } catch {
      res.writeHead(404).end("not found");
    }
  });
  return new Promise((ok, fail) => server.once("error", fail).listen(port, "127.0.0.1", () => ok(server)));
}
