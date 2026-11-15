// Crea un estudio de pantallas en <target-dir> copiando el motor genérico y las plantillas del skill.
//   bun new-studio.ts <target-dir> --brand "Nombre" [--kit-global KIT --kit-dir ../kit [--kit-files a.css,b.js,...]]
//        [--langs es,en] [--port 4377] [--accent "#D4FF3D"] [--device phone|desktop [--desktop-width 1440]] [--force]
//   bun new-studio.ts --sync <studio-dir>     regenera los <script> de screens/*.js en index.html
// Sin --kit-dir copia también phone-kit.css/js (clases .m-*) para que funcione sin kit propio.
import { join, resolve, basename, dirname, relative } from "node:path";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";

const ENGINE = join(import.meta.dir, "..", "assets", "engine");
const argv = process.argv.slice(2);
const BOOL = new Set(["force", "sync"]);
const opts: Record<string, string | true> = {};
const pos: string[] = [];
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (!a.startsWith("--")) { pos.push(a); continue; }
  const k = a.slice(2);
  if (BOOL.has(k)) opts[k] = true;
  else opts[k] = argv[++i];
}
const flag = (n: string) => (typeof opts[n] === "string" ? (opts[n] as string) : undefined);
const has = (n: string) => n in opts;

const SCREENS = /(<!-- screens:start -->\n)[\s\S]*?(<!-- screens:end -->)/;
function sync(dir: string) {
  const idx = join(dir, "index.html");
  const files = readdirSync(join(dir, "screens")).filter((f) => f.endsWith(".js")).sort();
  const tags = files.map((f) => `<script src="screens/${f}"></script>\n`).join("");
  const html = readFileSync(idx, "utf8");
  if (!SCREENS.test(html)) { console.error("index.html no tiene los marcadores screens:start / screens:end"); process.exit(1); }
  writeFileSync(idx, html.replace(SCREENS, (_m, a, b) => a + tags + b));
  console.log(`index.html: ${files.length} archivos de pantallas (${files.join(", ")})`);
}
if (has("sync")) { sync(resolve(pos[0] ?? ".")); process.exit(0); }

if (!pos[0]) {
  console.error('uso: bun new-studio.ts <target-dir> --brand "Nombre" [--kit-global KIT --kit-dir ../kit] [--langs es,en] [--port 4377] [--device phone|desktop] [--force]');
  process.exit(1);
}
const target = resolve(pos[0]);
const brand = flag("brand") ?? basename(dirname(target));
const langs = (flag("langs") ?? "es").split(",").map((s) => s.trim()).filter(Boolean);
const port = Number(flag("port") ?? 4377);
const kitDir = flag("kit-dir")?.replace(/\/+$/, "");
const kitGlobal = flag("kit-global") ?? null;
const accent = flag("accent");
const device = flag("device") ?? "phone";
if (!["phone", "desktop"].includes(device)) { console.error(`--device debe ser phone o desktop (llegó ${device})`); process.exit(1); }
const deskW = flag("desktop-width");
const prefix = brand.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "studio";

if ((existsSync(join(target, "studio.js")) || existsSync(join(target, "index.html"))) && !has("force")) {
  console.error(`Ya hay un estudio en ${target}. Usa --force para sobrescribir el motor (config, flows.js, README y screens/ se respetan).`);
  process.exit(1);
}
mkdirSync(join(target, "screens"), { recursive: true });

// Archivos del kit: --kit-files explícito, o heurística (css primero; js: símbolos, datos de ejemplo, kit.js, resto, galería).
let kitFiles: string[] = [];
if (kitDir) {
  const abs = resolve(target, kitDir);
  if (!existsSync(abs)) { console.error(`No existe --kit-dir ${abs}`); process.exit(1); }
  kitFiles = flag("kit-files")?.split(",").map((s) => s.trim()).filter(Boolean) ?? [];
  if (!kitFiles.length) {
    const rank = (f: string) => (f.endsWith(".css") ? 0 : /symbol/.test(f) ? 1 : /sample|data/.test(f) && !/gallery/.test(f) ? 2 : /^kit\.js$/.test(f) ? 3 : /gallery/.test(f) ? 5 : 4);
    kitFiles = readdirSync(abs).filter((f) => /\.(css|js)$/.test(f)).sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
    console.log(`Kit sin --kit-files: orden por heurística (${kitFiles.join(", ")}). Revisa los <script> del kit en index.html.`);
  }
}

const PLAIN = `// Reemplaza estas funciones por llamadas a tu kit (p. ej. ${kitGlobal ?? "KIT"}.screen(...)).
const caja = (t) => \`<div style="padding:72px 24px;font:17px/1.4 system-ui;color:inherit"><h1 style="margin:0 0 12px">\${t}</h1><p>Marcador de posición: usa tu kit aquí.</p><div id="grupo-notif" style="margin-top:16px;padding:16px;border:1px solid currentColor;border-radius:12px">Grupo</div></div>\`;
const lista = (l) => caja(tr(l).lista);
const detalle = (l) => caja(tr(l).det);
const ajustes = (l) => caja(tr(l).ajustes);
const privacidad = (l) => caja(tr(l).priv);`;

const rel = relative(process.cwd(), target);
const fill = (s: string) =>
  s.replaceAll("__BRAND__", brand).replaceAll("__LANGS__", "[" + langs.map((l) => `'${l}'`).join(", ") + "]").replaceAll("__PREFIX__", prefix)
    .replaceAll("__KIT_GLOBAL__", kitGlobal ? `'${kitGlobal}'` : "null").replaceAll("__PORT__", String(port))
    .replaceAll("__DIRPATH__", rel ? rel + "/" : "").replaceAll("__DIR__", basename(target));
// keep = no pisar si ya existe (archivos que el usuario edita).
const put = (name: string, transform?: (s: string) => string, keep = false) => {
  const dst = join(target, name);
  if (keep && existsSync(dst)) return;
  mkdirSync(dirname(dst), { recursive: true });
  const s = fill(readFileSync(join(ENGINE, name), "utf8"));
  writeFileSync(dst, transform ? transform(s) : s);
};

for (const f of ["studio.js", "studio.css", "serve.ts", "bundle.py"]) put(f);
put("studio.config.js", (s) => {
  if (accent) s = s.replace("accent: '#D4FF3D'", `accent: '${accent}'`);
  if (device === "desktop") s = s.replace("device: 'phone'", "device: 'desktop'").replace("defaultTheme: 'dark'", "defaultTheme: 'light'");
  if (deskW) s = s.replace("desktopWidth: 1440", `desktopWidth: ${Number(deskW)}`).replace("desktopHeight: 900", `desktopHeight: ${Math.round((Number(deskW) * 900) / 1440)}`);
  return s;
}, true);
put("flows.js", undefined, true);
put("README.md", undefined, true);
put("screens/_ejemplo.js", kitDir ? (s) => s.replace(/\/\/ <PK>[\s\S]*?\/\/ <\/PK>/, () => PLAIN) : undefined, true);
if (!existsSync(join(target, ".gitignore"))) writeFileSync(join(target, ".gitignore"), "comments.json.tmp\n");
if (!existsSync(join(target, "studio.build.json"))) writeFileSync(join(target, "studio.build.json"), JSON.stringify({ copy: kitDir ? [kitDir] : [] }, null, 2) + "\n");
if (!kitDir) for (const f of ["phone-kit.css", "phone-kit.js"]) put(f);

// index.html se reescribe siempre salvo con estudio previo (entonces solo se toca con --force).
put("index.html", (s) => {
  const links = kitFiles.map((f) => (f.endsWith(".css") ? `<link rel="stylesheet" href="${kitDir}/${f}">` : `<script src="${kitDir}/${f}"></script>`));
  s = s.replace("<!-- kit:start -->\n<!-- kit:end -->", `<!-- kit:start -->\n${links.join("\n")}${links.length ? "\n" : ""}<!-- kit:end -->`);
  if (kitDir) s = s.replace(/<!-- phone-kit:start -->[\s\S]*?<!-- phone-kit:end -->\n/, "").replace(/<!-- phone-kit-js:start -->[\s\S]*?<!-- phone-kit-js:end -->\n/, "");
  return s;
});
sync(target);
console.log(`Estudio creado en ${target}\nSiguiente: bun ${join(target, "serve.ts")}  ->  http://localhost:${port}/${basename(target)}/`);
