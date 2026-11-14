// Servidor local del estudio de pantallas. Sirve la carpeta padre del estudio (así ../kit funciona) y guarda los
// comentarios en comments.json junto a este archivo.
// Uso:  bun serve.ts            -> http://localhost:__PORT__/__DIR__/
//       PORT=4400 bun serve.ts   |   ROOT=/otra/carpeta bun serve.ts
import { join, normalize, basename } from "node:path";
import { networkInterfaces } from "node:os";
import { rename } from "node:fs/promises";

const HERE = import.meta.dir;
const ROOT = process.env.ROOT ? normalize(process.env.ROOT) : join(HERE, "..");
const DIR = basename(HERE);
const COMMENTS = join(HERE, "comments.json");
const PORT = Number(process.env.PORT ?? __PORT__);

type Comment = { id: string; [k: string]: unknown };
const read = async (): Promise<Comment[]> => {
  const f = Bun.file(COMMENTS);
  if (!(await f.exists())) return [];
  try { return await f.json(); } catch { return []; }
};
// Escritura atómica (archivo temporal + rename) y en serie, para que dos pestañas no pisen el archivo.
let queue: Promise<unknown> = Promise.resolve();
const write = (all: Comment[]) =>
  (queue = queue.then(async () => {
    const tmp = COMMENTS + ".tmp";
    await Bun.write(tmp, JSON.stringify(all, null, 2) + "\n");
    await rename(tmp, COMMENTS);
  }));

Bun.serve({
  port: PORT,
  hostname: "0.0.0.0",
  async fetch(req) {
    const url = new URL(req.url);
    const p = decodeURIComponent(url.pathname);
    if (p === "/api/studio-comments") {
      if (req.method === "GET") return Response.json(await read());
      if (req.method === "POST") {
        const body = await req.json().catch(() => null);
        if (!Array.isArray(body)) return Response.json({ error: "se espera un arreglo" }, { status: 400 });
        // Mezcla por id: una pestaña vieja nunca borra comentarios escritos por otra pestaña o por un agente.
        let count = 0;
        await (queue = queue.then(async () => {
          const byId = new Map((await read()).map((c) => [c.id, c]));
          for (const c of body) if (c && c.id) byId.set(c.id, { ...byId.get(c.id), ...c });
          const merged = [...byId.values()];
          count = merged.length;
          const tmp = COMMENTS + ".tmp";
          await Bun.write(tmp, JSON.stringify(merged, null, 2) + "\n");
          await rename(tmp, COMMENTS);
        }));
        return Response.json({ ok: true, count });
      }
      return new Response("method not allowed", { status: 405 });
    }
    if (p === "/") return Response.redirect(`/${DIR}/`, 302);
    const rel = normalize(p).replace(/^\/+/, "");
    if (rel.startsWith("..")) return new Response("forbidden", { status: 403 });
    let file = Bun.file(join(ROOT, rel));
    if (rel === "" || rel.endsWith("/")) file = Bun.file(join(ROOT, rel, "index.html"));
    else if (rel === DIR) return Response.redirect(`/${DIR}/`, 302);
    return (await file.exists()) ? new Response(file) : new Response("not found", { status: 404 });
  },
});

const lan = Object.values(networkInterfaces()).flat().find((i) => i && i.family === "IPv4" && !i.internal)?.address;
console.log(`Estudio: http://localhost:${PORT}/${DIR}/`);
if (lan) console.log(`En tu red: http://${lan}:${PORT}/${DIR}/`);
