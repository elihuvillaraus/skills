#!/usr/bin/env node
// Ensambla un deck en UN solo archivo HTML (viewer.html) + story.json, sin servidor ni cuenta.
//   node assemble.mjs <deck.mjs> [--out viewer.html]
// Contrato de deck.mjs (export default):
//   { title, lang: "es"|"en", fonts?: <url de Google Fonts>, css: <string: tokens de marca + escenas>,
//     assetsDir?: "assets", slides: [{ id, label, notes, acc?, html, frags?: [[ids...], ...],
//                                      branchOf?: "<id de la lámina madre>", branchLabel?: "<texto del botón>" }] }
// Las láminas viven en un lienzo fijo de 1920x1080 escalado a la ventana. Las imágenes viajan una sola vez
// (variables CSS y <img data-asset>), así el archivo no se infla. Las láminas con branchOf son «detalle»:
// no entran al recorrido lineal y se abren desde un botón.
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { resolve, dirname, join } from "node:path";
import { pathToFileURL } from "node:url";

const [, , deckPath, ...rest] = process.argv;
if (!deckPath) { console.error("uso: node assemble.mjs <deck.mjs> [--out viewer.html]"); process.exit(2); }
const outArg = rest.indexOf("--out");
const deckFile = resolve(deckPath);
const deck = (await import(pathToFileURL(deckFile).href)).default;
const base = dirname(deckFile);
const out = resolve(outArg >= 0 ? rest[outArg + 1] : join(base, "viewer.html"));
const assetsDir = resolve(base, deck.assetsDir || "assets");

const UI = {
  es: { notes: "Notas para quien presenta", nav: "navegar", index: "índice", full: "pantalla completa", idx: "Índice", byClick: "Por clic", all: "Ver todo", back: "← Volver", cover: "Portada", detail: "Detalle, si preguntan", slides: "Láminas", detailTag: "detalle", coverTag: "portada", notesBtn: "Notas" },
  en: { notes: "Speaker notes", nav: "navigate", index: "index", full: "fullscreen", idx: "Index", byClick: "Step by step", all: "Show all", back: "← Back", cover: "Cover", detail: "Detail, if asked", slides: "Slides", detailTag: "detail", coverTag: "cover", notesBtn: "Notes" },
}[deck.lang || "es"];

// ── Imágenes: una sola vez ──
const mime = { png: "image/png", webp: "image/webp", jpg: "image/jpeg", jpeg: "image/jpeg", svg: "image/svg+xml" };
const all = deck.css + deck.slides.map((s) => s.html).join("");
const names = [...new Set([...all.matchAll(/assets\/([\w.-]+\.(?:png|webp|jpe?g|svg))/g)].map((x) => x[1]))];
const data = Object.fromEntries(names.map((n) => {
  const p = join(assetsDir, n);
  if (!existsSync(p)) { console.error(`falta el asset ${p}`); process.exit(1); }
  return [n, `data:${mime[n.split(".").pop()]};base64,` + readFileSync(p).toString("base64")];
}));
const v = (n) => "--a-" + n.replace(/\.\w+$/, "");
const css = deck.css.replace(/url\((["']?)assets\/([\w.-]+)\1\)/g, (_, _q, n) => `var(${v(n)})`);
const defs = ":root {" + names.map((n) => `${v(n)}: url("${data[n]}");`).join("") + "}";
const imgs = (h) => h.replace(/src="assets\/([\w.-]+)"/g, 'data-asset="$1"');

// ── Láminas y fragmentos (clics de revelado) ──
const main = deck.slides.filter((s) => !s.branchOf);
const branches = deck.slides.filter((s) => s.branchOf);
const order = [...main, ...branches];
const words = (h) => h.replace(/<style[\s\S]*?<\/style>|<[^>]+>/g, " ").replace(/&[a-z#0-9]+;/gi, " ").split(/\s+/).filter(Boolean).length;
const laminas = order.map((s) => {
  let body = imgs(s.html);
  for (const id of (s.frags || []).flat()) {
    if (!body.includes(`id="${id}"`)) { console.error(`lámina ${s.id}: el fragmento «${id}» no existe en su HTML`); process.exit(1); }
    body = body.replace(`id="${id}"`, `id="${id}" data-frag`);
  }
  return `      <div id="slide-${s.id}" class="lamina" data-acc="${s.acc || ""}" data-label="${(s.label || "").replace(/"/g, "&quot;")}">${body}</div>`;
});
const ramaDe = Object.fromEntries(branches.map((b) => [b.branchOf, [b.id, b.branchLabel || b.label]]));

writeFileSync(join(dirname(out), "story.json"), JSON.stringify(order.map((s) => ({
  id: s.id, label: s.label, notes: s.notes || "", frags: (s.frags || []).length, wordsOnScreen: words(s.html), branchOf: s.branchOf || null,
})), null, 2));

const shell = `/* ── Visor: una lámina a la vez, escalada a la ventana ── */
:root { color-scheme: dark; --deck-bg: var(--ink-950, #05070d); --deck-fg: var(--fg-strong, #f3f6ff); --deck-text: var(--fg, #c9d2ea); --deck-muted: var(--fg-muted, #9aa6c4);
  --deck-line: var(--line-800, #212a45); --deck-accent: var(--cobalt-500, #1a67fe); --deck-accent-soft: var(--cobalt-300, #8fb2ff); --deck-panel: #0b1024;
  --deck-sans: var(--font-sans, "Geist", system-ui, sans-serif); --deck-mono: var(--font-mono, "Geist Mono", ui-monospace, monospace); }
html, body { height: 100%; }
body { margin: 0; overflow: hidden; background: var(--deck-bg); color: var(--deck-text); font-family: var(--deck-sans); -webkit-font-smoothing: antialiased; }
* { box-sizing: border-box; }
#app { position: fixed; inset: 0; background: var(--deck-bg); }
#vista { position: absolute; inset: 0; overflow: hidden; cursor: pointer; }
#escena { position: absolute; left: 50%; top: 50%; width: 1920px; height: 1080px; transform-origin: 0 0; }
.lamina { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; overflow: hidden; background: var(--deck-bg); opacity: 0; visibility: hidden; pointer-events: none; }
.lamina.act { opacity: 1; visibility: visible; pointer-events: auto; }
[data-frag] { opacity: 0; transform: translateY(18px); transition: opacity .38s ease, transform .38s ease; }
[data-frag].on { opacity: 1; transform: none; }
.lamina.act [data-anim] { animation: entra .5s cubic-bezier(.16,1,.3,1) both; }
@keyframes entra { from { opacity: 0; transform: translateY(26px); } }
@media (prefers-reduced-motion: reduce) { [data-frag] { transition: none; transform: none; } .lamina.act [data-anim] { animation: none; } }
#progreso { position: absolute; left: 0; top: 0; height: 3px; width: 0; background: linear-gradient(90deg, var(--deck-accent), var(--deck-accent-soft)); z-index: 20; transition: width .35s cubic-bezier(.16,1,.3,1); }
#barra { position: absolute; left: 50%; bottom: calc(18px + env(safe-area-inset-bottom, 0px)); transform: translateX(-50%); z-index: 20; display: flex; align-items: center; gap: 6px; padding: 6px; background: rgba(11,16,36,.82); border: 1px solid var(--deck-line); border-radius: 14px; box-shadow: 0 20px 50px -20px rgba(0,0,0,.8); backdrop-filter: blur(10px); font: 500 14px/1 var(--deck-sans); color: var(--deck-muted); transition: opacity .3s, transform .3s; }
#barra.oculta { opacity: 0; transform: translate(-50%, 12px); pointer-events: none; }
#barra button { font: inherit; color: var(--deck-fg); background: transparent; border: 0; border-radius: 9px; padding: 10px 13px; cursor: pointer; }
#barra button:hover { background: rgba(143,178,255,.12); }
#barra button:focus-visible { outline: 2px solid var(--deck-accent-soft); outline-offset: 1px; }
#barra button[hidden] { display: none; }
#barra .sep { width: 1px; height: 22px; background: var(--deck-line); margin: 0 4px; }
#cuenta { font: 500 14px var(--deck-mono); font-variant-numeric: tabular-nums; min-width: 58px; text-align: center; color: var(--deck-fg); }
#titulo { max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding: 0 8px; }
#rama { background: rgba(76,139,255,.16); color: var(--deck-accent-soft); }
#notas { display: none; position: absolute; left: 50%; bottom: 84px; transform: translateX(-50%); width: min(880px, calc(100% - 32px)); z-index: 19; padding: 16px 20px; background: rgba(11,16,36,.94); border: 1px solid var(--deck-line); border-radius: 12px; color: var(--deck-text); font: 400 16px/1.55 var(--deck-sans); }
#notas.ver { display: block; }
#notas b { color: var(--deck-accent-soft); font: 500 12px var(--deck-mono); letter-spacing: .1em; text-transform: uppercase; display: block; margin-bottom: 8px; }
#indice { position: absolute; top: 0; bottom: 0; right: 0; width: min(340px, 86%); z-index: 30; padding: 22px 16px; background: rgba(7,10,18,.96); border-left: 1px solid var(--deck-line); overflow-y: auto; transform: translateX(102%); transition: transform .35s cubic-bezier(.16,1,.3,1); }
#indice.ver { transform: none; }
#indice h2 { margin: 0 0 14px; padding: 0 10px; font: 500 12px var(--deck-mono); letter-spacing: .14em; text-transform: uppercase; color: var(--deck-muted); }
#indice button { display: flex; gap: 12px; align-items: baseline; width: 100%; text-align: left; padding: 11px 10px; border: 0; border-radius: 10px; background: transparent; color: var(--deck-text); font: 500 16px/1.3 var(--deck-sans); cursor: pointer; }
#indice button:hover { background: rgba(143,178,255,.1); }
#indice button.act { background: rgba(76,139,255,.16); color: var(--deck-fg); }
#indice button i { font: 500 13px var(--deck-mono); font-style: normal; color: var(--deck-muted); min-width: 26px; }
#indice .grupo { margin: 16px 10px 6px; font: 500 11px var(--deck-mono); letter-spacing: .14em; text-transform: uppercase; color: var(--deck-muted); }
#ayuda { position: absolute; left: 50%; top: 24px; transform: translateX(-50%); z-index: 25; padding: 10px 16px; border-radius: 999px; background: rgba(11,16,36,.9); border: 1px solid var(--deck-line); font: 500 14px var(--deck-sans); color: var(--deck-text); transition: opacity .6s; }
#ayuda kbd { font: 500 12px var(--deck-mono); padding: 2px 7px; border-radius: 5px; border: 1px solid var(--deck-line); color: var(--deck-fg); margin: 0 2px; }
@media (max-width: 700px) { #titulo { display: none; } }`;

const html = `<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<title>${deck.title}</title>
${deck.fonts ? `<link rel="preconnect" href="https://fonts.googleapis.com" />\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n<link href="${deck.fonts}" rel="stylesheet" />` : ""}
<style>
${defs}
${css}
${shell}
</style>
<div id="app">
  <div id="progreso"></div>
  <div id="vista" aria-live="polite">
    <div id="escena">
${laminas.join("\n")}
    </div>
    <div id="notas"><b>${UI.notes}</b><span id="notas-t"></span></div>
    <div id="ayuda"><kbd>&#8592;</kbd><kbd>&#8594;</kbd> ${UI.nav} &nbsp;·&nbsp; <kbd>I</kbd> ${UI.index} &nbsp;·&nbsp; <kbd>F</kbd> ${UI.full}</div>
  </div>
  <div id="indice" aria-label="${UI.idx}"><h2>${UI.slides}</h2><div id="lista"></div></div>
  <div id="barra">
    <button id="ant" type="button" aria-label="Previous">&#8592;</button><span id="cuenta"></span><button id="sig" type="button" aria-label="Next">&#8594;</button>
    <span class="sep"></span><span id="titulo"></span><button id="rama" type="button" hidden></button><span class="sep"></span>
    <button id="ix" type="button">${UI.idx}</button><button id="modo" type="button">${UI.byClick}</button><button id="nt" type="button">${UI.notesBtn}</button><button id="fs" type="button" aria-label="Fullscreen">&#9974;</button>
  </div>
</div>
<script>
(function () {
  var S = ${JSON.stringify(order.map((s) => ({ id: s.id, label: s.label, groups: s.frags || [], notas: s.notes || "" })))};
  var ASSETS = ${JSON.stringify(data)}, UI = ${JSON.stringify(UI)}, NMAIN = ${main.length}, RAMA = ${JSON.stringify(ramaDe)};
  document.querySelectorAll("img[data-asset]").forEach(function (im) { im.src = ASSETS[im.getAttribute("data-asset")]; });
  var i = 0, paso = 0, revelarTodo = true, volverA = null, idle = null;
  var $ = function (id) { return document.getElementById(id); };
  var esc = $("escena"), vista = $("vista"), barra = $("barra");
  function el(k) { return $("slide-" + S[k].id); }
  function ajusta() { var k = Math.min(vista.clientWidth / 1920, vista.clientHeight / 1080); esc.style.transform = "scale(" + k + ") translate(-50%, -50%)"; }
  (function () {
    var html = "";
    for (var k = 0; k < S.length; k++) {
      if (k === NMAIN) html += '<div class="grupo">' + UI.detail + "</div>";
      html += '<button type="button" data-k="' + k + '"><i>' + (k < NMAIN ? (k === 0 ? "" : ("0" + k).slice(-2)) : "+") + "</i><span>" + (k === 0 ? UI.cover : S[k].label) + "</span></button>";
    }
    $("lista").innerHTML = html;
    $("lista").onclick = function (e) {
      var b = e.target.closest("button"); if (!b) return; var k = +b.getAttribute("data-k");
      volverA = k >= NMAIN ? i : null; ir(k, k >= NMAIN ? S[k].groups.length : 0); cierraIndice();
    };
  })();
  function cierraIndice() { $("indice").classList.remove("ver"); }
  function pinta() {
    for (var k = 0; k < S.length; k++) el(k).classList.toggle("act", k === i);
    var gs = S[i].groups;
    for (var g = 0; g < gs.length; g++) for (var j = 0; j < gs[g].length; j++) { var n = $(gs[g][j]); if (n) n.classList.toggle("on", revelarTodo || i >= NMAIN || g < paso); }
    var esRama = i >= NMAIN;
    $("cuenta").textContent = esRama ? UI.detailTag : (i === 0 ? UI.coverTag : i + " / " + (NMAIN - 1));
    $("titulo").textContent = i === 0 ? UI.cover : S[i].label;
    $("notas-t").textContent = S[i].notas;
    $("progreso").style.width = (esRama ? 100 : (i / Math.max(1, NMAIN - 1)) * 100) + "%";
    var r = RAMA[S[i].id], b = $("rama"); b.hidden = !(r || esRama);
    if (esRama) b.textContent = UI.back; else if (r) b.textContent = r[1];
    $("modo").textContent = revelarTodo ? UI.byClick : UI.all;
    document.querySelectorAll("#lista button").forEach(function (x) { x.classList.toggle("act", +x.getAttribute("data-k") === i); });
    try { history.replaceState(null, "", "#" + S[i].id); } catch (e) {}
  }
  function ir(k, p) { i = Math.max(0, Math.min(S.length - 1, k)); paso = p || 0; pinta(); }
  function sig() { if (i >= NMAIN) return; if (!revelarTodo && paso < S[i].groups.length) { paso++; pinta(); return; } if (i < NMAIN - 1) ir(i + 1, 0); }
  function ant() { if (i >= NMAIN) { volver(); return; } if (!revelarTodo && paso > 0) { paso--; pinta(); return; } if (i > 0) ir(i - 1, revelarTodo ? 0 : S[i - 1].groups.length); }
  function volver() { var k = volverA == null ? 0 : volverA; ir(k, revelarTodo ? 0 : S[k].groups.length); volverA = null; }
  function rama() { if (i >= NMAIN) { volver(); return; } var r = RAMA[S[i].id]; if (!r) return; for (var k = NMAIN; k < S.length; k++) if (S[k].id === r[0]) { volverA = i; ir(k, S[k].groups.length); return; } }
  function fs() { try { if (document.fullscreenElement) document.exitFullscreen(); else $("app").requestFullscreen().catch(function () {}); } catch (e) {} }
  $("sig").onclick = sig; $("ant").onclick = ant; $("rama").onclick = rama; $("fs").onclick = fs;
  $("ix").onclick = function () { $("indice").classList.toggle("ver"); };
  $("modo").onclick = function () { revelarTodo = !revelarTodo; paso = 0; pinta(); };
  $("nt").onclick = function () { $("notas").classList.toggle("ver"); };
  vista.onclick = function (e) { if ($("indice").classList.contains("ver")) { cierraIndice(); return; } if (e.clientX < vista.getBoundingClientRect().width * 0.25) ant(); else sig(); };
  document.addEventListener("keydown", function (e) {
    var k = e.key;
    if (k === "ArrowRight" || k === " " || k === "PageDown") { e.preventDefault(); sig(); }
    else if (k === "ArrowLeft" || k === "PageUp") { e.preventDefault(); ant(); }
    else if (k === "Home") ir(0, 0); else if (k === "End") ir(NMAIN - 1, 0);
    else if (k === "n" || k === "N") $("nt").click(); else if (k === "f" || k === "F") fs(); else if (k === "i" || k === "I") $("ix").click();
    else if (k === "Escape") { cierraIndice(); $("notas").classList.remove("ver"); }
    muestra();
  });
  var x0 = null;
  vista.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  vista.addEventListener("touchend", function (e) { if (x0 == null) return; var dx = e.changedTouches[0].clientX - x0; x0 = null; if (Math.abs(dx) > 50) { if (dx < 0) sig(); else ant(); } }, { passive: true });
  function muestra() { barra.classList.remove("oculta"); clearTimeout(idle); idle = setTimeout(function () { if (!barra.matches(":hover")) barra.classList.add("oculta"); }, 2800); }
  document.addEventListener("mousemove", muestra); document.addEventListener("touchstart", muestra, { passive: true });
  setTimeout(function () { var a = $("ayuda"); a.style.opacity = "0"; setTimeout(function () { a.hidden = true; }, 700); }, 4500);
  window.addEventListener("resize", ajusta);
  var h = (location.hash || "").slice(1); for (var k = 0; k < S.length; k++) if (S[k].id === h) i = k;
  ajusta(); pinta(); muestra();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(ajusta);
})();
</script>
`;
writeFileSync(out, html);
console.log(`${out} · ${order.length} láminas (${main.length} principales) · ${(html.length / 1024).toFixed(0)} KB`);
