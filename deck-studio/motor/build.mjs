#!/usr/bin/env node
// Motor de láminas (estándar deck v6) → UN solo HTML que funciona sin red: CSS, láminas, fuentes, imágenes y ECharts incrustados.
//   node motor/build.mjs            (desde la carpeta del deck; lee ./deck.json)
//   node motor/build.mjs <carpeta>  (otra carpeta de deck)
//   DECK_SOLO=P02,P05 node motor/build.mjs   (construye sólo esas láminas; el pie y el contador sólo recorren lo construido)
// Falla si hay un recurso externo, un asset que falta, una lámina sin nota, una lámina huérfana, una cifra sin fuente,
// un término retirado, un antetítulo, una frase que abre en negativo o un «no es X, es Y».
import { readFileSync, writeFileSync, existsSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const MOTOR = dirname(fileURLToPath(import.meta.url));
const DECK = resolve(process.argv[2] || join(MOTOR, ".."));
const lee = (...p) => readFileSync(join(...p), "utf8");
const cfg = JSON.parse(lee(DECK, "deck.json"));
const salida = resolve(DECK, process.env.DECK_OUT || cfg.salida || "deck.html");
const fallos = [];
const ID = /^[A-Z]+\d+$/; // P01, V13, R1…

// ── Láminas: laminas/<ID>.html, css/<ID>.css, js/<ID>.js. El orden lo fija deck.json → caps ──
const SOLO = process.env.DECK_SOLO ? process.env.DECK_SOLO.split(",") : null;
const ids = (d, ext) => (existsSync(join(DECK, d)) ? readdirSync(join(DECK, d)) : []).filter((f) => f.endsWith(ext) && ID.test(f.split(".")[0])).map((f) => f.split(".")[0])
  .filter((id) => !SOLO || SOLO.includes(id) || id === cfg.respaldo).sort();
const enCaps = new Set(cfg.caps.flatMap((c) => c[2]));
const lams = ids("laminas", ".html");
const htmlDe = Object.fromEntries(lams.map((id) => [id, lee(DECK, "laminas", id + ".html")]));
const jsDe = Object.fromEntries(ids("js", ".js").map((id) => [id, lee(DECK, "js", id + ".js")]));
const cssDe = ids("css", ".css").map((id) => lee(DECK, "css", id + ".css"));
for (const id of lams) {
  if (!enCaps.has(id) && id !== cfg.respaldo) fallos.push(`${id}: lámina huérfana (no está en deck.json → caps ni es el respaldo)`);
  if (!new RegExp(`<section[^>]*\\bid="${id}"`).test(htmlDe[id])) fallos.push(`${id}: laminas/${id}.html no tiene <section id="${id}">`);
  if (!/NOTAS\.\w+\s*=/.test(jsDe[id] || "") || !(jsDe[id] || "").includes(`NOTAS.${id}`)) fallos.push(`${id}: falta NOTAS.${id} en js/${id}.js (toda lámina lleva nota del presentador)`);
}
const laminas = lams.map((id) => htmlDe[id]).join("\n");
const jsLam = Object.values(jsDe).join("\n");

// ── Candado de términos ── base (metanotas, estados, proveedores, modelos, competidores, costo propio) + deck.json → prohibido
const BASE = [
  // metanotas y estados: nada en pantalla dice que algo falta, es ilustrativo o está por llegar
  "ejemplo", "construcc", "pendiente", "marcador", "próximamente", "proximamente", "\\bbeta\\b", "roadmap", "lorem", ["\\bTODO\\b", ""], ["\\bTBD\\b", ""],
  "placeholder", "por definir", "en desarrollo", "próxima versión", "coming soon", "borrador", "maqueta", "en esta lámina", "en este slide", "a continuación veremos",
  // proveedores, nubes y modelos
  "OpenAI", "ChatGPT", "\\bGPT-?\\d", "Anthropic", "\\bClaude\\b", "Gemini", "Google", "Mistral", ["\\bLlama\\b", ""], "Qwen", "DeepSeek", "Whisper", "Deepgram",
  "AssemblyAI", "ElevenLabs", "\\bAWS\\b", "Amazon", "Azure", "Hugging ?Face", "Alibaba", ["\\bModal\\b", ""], "Nvidia",
  // competidores habituales de analítica de conversaciones y BI (cada deck suma los suyos)
  "Genesys", "Five9", ["\\bNICE\\b", ""], "Verint", "CallMiner", "Observe\\.?AI", "Talkdesk", "Calabrio", "Tethr", "Power BI", "Tableau", "Looker",
  // costo propio: nunca en pantalla ni en notas
  "margen", "nuestro costo", "costo (interno|propio)", "costo por (GPU|token|hora de GPU)", "\\btokens?\\b",
];
// cadena = sin distinguir mayúsculas; [patrón, ""] = exacto (TODO, NICE, Modal y Llama son palabras comunes en minúscula)
const re = (x) => (Array.isArray(x) ? new RegExp(x[0], x[1]) : new RegExp(x, "i"));
const PROHIBIDO = BASE.map(re).concat((cfg.prohibido || []).map(re));
const texto = laminas + "\n" + jsLam;
for (const r of PROHIBIDO) { const m = texto.match(r); if (m) fallos.push(`texto prohibido ${r}: «…${texto.slice(Math.max(0, m.index - 40), m.index + 40).replace(/\s+/g, " ")}…»`); }

// ── Redacción: ninguna frase abre en negativo; ningún «no es X, es Y» ni «X, no Y»; ningún antetítulo-instrucción ──
const sinSvg = (h) => h.replace(/<!--[\s\S]*?-->/g, "").replace(/<svg[\s\S]*?<\/svg>/g, "");
const visibleDe = (h) => sinSvg(h).replace(/<[^>]+>/g, "\n");
const visible = visibleDe(laminas);
const cadenas = [...jsLam.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((m) => m[1]).filter((t) => /[a-záéíóúñ] [a-záéíóúñ]/i.test(t) && !/[<>{}=]/.test(t));
const NEG = /^[¿«(\s]*(no|ni|nadie|nada|ningún|ninguna|ninguno|nunca|sin|tampoco|jamás)\b/i;
const DATO = new Set((cfg.frasesPermitidas || []).map((t) => t.toLowerCase()));
const XY = [/\bno es\b[^.]{0,80}?,\s*es\b/i, /\bno\b[^.]{0,60}?,\s*sino\b/i, /,\s*no\s+(en|con|de|por|un|una|el|la|se)\b/i, /\bnot\b[^.]{0,60}?,\s*(but|it'?s)\b/i];
for (const bloque of [visible, ...cadenas]) {
  for (const seg of bloque.split(/[.!?:;\n·]+/)) { const t = seg.trim(); if (t && NEG.test(t) && !DATO.has(t.toLowerCase())) fallos.push(`abre en negativo: «${t.slice(0, 70)}»`); }
  for (const r of XY) { const m = bloque.match(r); if (m) fallos.push(`«no es X, es Y»: «…${bloque.slice(Math.max(0, m.index - 30), m.index + 50).replace(/\s+/g, " ")}…»`); }
}
if (/class="[^"]*\b(eyebrow|kicker|antetitulo|antetítulo|overline|sobretitulo)\b/i.test(laminas)) fallos.push("antetítulo: el capítulo vive en el pie, no encima del titular");
for (const seg of visible.split(/\n+/)) { const t = seg.trim(); if ((t.match(/\b[A-ZÁÉÍÓÚÑ]{2,}\b/g) || []).length >= 4 && t === t.toUpperCase() && /[A-Z]/.test(t)) fallos.push(`antetítulo en mayúsculas: «${t.slice(0, 70)}» (una instrucción para ti no es contenido)`); }

// ── Cifras con fuente: una lámina con una cifra visible lleva su .fuente (escape: data-sin-fuente="motivo" en la <section>) ──
for (const id of lams) {
  const h = htmlDe[id], vis = visibleDe(h.replace(/<[^>]*class="[^"]*\bfuente\b[^"]*"[^>]*>[\s\S]*?<\/(p|div|span)>/g, ""));
  if (/\d/.test(vis) && !/class="[^"]*\bfuente\b/.test(h) && !/data-sin-fuente="[^"]+"/.test(h)) fallos.push(`${id}: muestra cifras y no trae .fuente (o data-sin-fuente="motivo")`);
}

// ── Pasos declarados contra pasos usados ──
for (const id of lams) {
  const n = +(htmlDe[id].match(/data-pasos="(\d+)"/) || [0, 0])[1];
  const usados = [...htmlDe[id].matchAll(/data-(?:p|solo)="(\d+)"/g)].map((m) => +m[1]);
  if (usados.some((k) => k > n)) fallos.push(`${id}: usa data-p/data-solo hasta ${Math.max(...usados)} y declara data-pasos="${n}"`);
}

// ── Fuentes (latin) ──
const fuentes = JSON.parse(lee(MOTOR, "fonts", "fonts.json"));
const fontCss = fuentes.map(([fam, w, file, rng]) => `@font-face{font-family:'${fam}';font-style:normal;font-weight:${w};font-display:block;src:url(data:font/woff2;base64,${readFileSync(join(MOTOR, "fonts", file)).toString("base64")}) format('woff2');unicode-range:${rng};}`).join("\n");

// ── Imágenes: <img data-asset="logo.svg"> recibe su src incrustado ──
const mime = { png: "image/png", svg: "image/svg+xml", webp: "image/webp", jpg: "image/jpeg", jpeg: "image/jpeg" };
const assets = {};
const icono = cfg.icono ? [cfg.icono] : [];
for (const n of new Set([...laminas.matchAll(/data-asset="([\w.-]+)"/g)].map((m) => m[1]).concat(icono))) {
  const p = join(DECK, "assets", n);
  if (!existsSync(p)) { fallos.push(`falta el asset ${p}`); continue; }
  assets[n] = `data:${mime[n.split(".").pop().toLowerCase()]};base64,` + readFileSync(p).toString("base64");
}
const cuerpo = laminas.replace(/<img\b([^>]*?)\sdata-asset="([\w.-]+)"/g, (m, a, n) => `<img${a} src="${assets[n] || ""}" data-asset="${n}"`);
const favicon = cfg.icono ? assets[cfg.icono] : "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Ccircle cx='8' cy='8' r='6' fill='%2317171c'/%3E%3C/svg%3E";

const tema = existsSync(join(DECK, "tema.css")) ? lee(DECK, "tema.css") : "";
const css = [lee(MOTOR, "base.css"), lee(MOTOR, "pie.css"), tema].concat(cssDe).join("\n");
const conf = { titulo: cfg.titulo, caps: cfg.caps, respaldo: cfg.respaldo || null };
const js = '(function () {\n"use strict";\nvar DECK = ' + JSON.stringify(conf) + ";\n" + lee(MOTOR, "base.js") + "\n" + jsLam + "\n" + lee(MOTOR, "motor.js") + "\n})();\n";
const usaEcharts = /\becharts\./.test(jsLam) || /\bgrafica\(/.test(jsLam);
const vendor = usaEcharts ? lee(MOTOR, "vendor", "echarts-5.5.1.min.js").replace(/<\/script/gi, "<\\/script") : "";
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

const html = `<!doctype html>
<html lang="${cfg.lang || "es"}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(cfg.titulo)}</title>
<link rel="icon" href="${favicon}">
<style>
${fontCss}
${css}
</style>
</head>
<body>
<div id="stage">
<main id="lienzo">
${cuerpo}
</main>
<nav id="pie" aria-label="Navegación">
  <div class="ctl">
    <button class="btn" id="prev" aria-label="Paso anterior"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3 5 8l5 5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
    <button class="btn prim" id="next" aria-label="Paso siguiente"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="m6 3 5 5-5 5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
  </div>
  <div id="caps"></div>
  <div class="ctl">
    <button class="pill" id="bnotas">Notas</button>
    <span class="cnt" id="cnt"></span>
  </div>
</nav>
</div>
${usaEcharts ? `<script>\n${vendor}\n</script>\n` : ""}<script>
${js.replace(/<\/script/gi, "<\\/script")}
</script>
</body>
</html>
`;

// recursos externos: se revisa todo menos el código de ECharts (sus cadenas de espacio de nombres no son peticiones; el QA mide las peticiones reales)
const propio = html.replace(vendor, "");
if (/(?:src|href)\s*=\s*["']?\s*(https?:)?\/\//i.test(propio)) fallos.push("hay src=/href= hacia la red");
if (/url\(\s*["']?\s*(https?:)?\/\//i.test(propio)) fallos.push("hay url( hacia la red");
if (/@import/i.test(propio)) fallos.push("hay @import");
if (/<script[^>]+src=/i.test(propio) || /<link[^>]+stylesheet/i.test(propio)) fallos.push("hay <script src> o <link stylesheet>: todo va incrustado");

const hechas = cfg.caps.flatMap((c) => c[2]).filter((id) => lams.includes(id));
if (fallos.length) { console.error("BUILD FALLA:\n- " + fallos.join("\n- ")); process.exit(1); }
writeFileSync(salida, html);
console.log(`ok ${salida} (${(html.length / 1048576).toFixed(2)} MB) · ${hechas.length} de ${enCaps.size} láminas construidas${cfg.respaldo && lams.includes(cfg.respaldo) ? " + respaldo " + cfg.respaldo : ""}${usaEcharts ? " · ECharts incrustado" : ""}`);
