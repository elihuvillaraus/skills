/* Motor de láminas · utilidades compartidas. El build envuelve DECK + base + láminas + motor en una sola función. */
var $ = function (id) { return document.getElementById(id); };
var REDUCE = false; // las animaciones corren siempre, también con «reducir movimiento» activado en el equipo del presentador
var NS = "http://www.w3.org/2000/svg";
var LOCALE = document.documentElement.lang === "es-ES" ? "de-DE" : "en-US"; // coma de millares (es-MX, en-US); punto en España
var fmt = function (n) { return Math.round(n).toLocaleString(LOCALE); };
function rng(seed) { var s = seed >>> 0; return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
var timers = [];
function later(fn, ms) { var t = setTimeout(fn, ms); timers.push(t); return t; }
function clearTimers() { timers.forEach(clearTimeout); timers = []; }
function tok(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); } // color de un token de tema.css
function cuenta(el, hasta, ms) { var t0 = performance.now(); (function f(now) { var x = Math.min(1, (now - t0) / ms), e = 1 - Math.pow(1 - x, 3); el.textContent = fmt(e * hasta); if (x < 1) requestAnimationFrame(f); })(t0); }
// ECharts incrustado (sólo si alguna lámina lo usa): render SVG, fuentes y colores del tema.
// Iniciar la instancia en draw() y llamar grafica() en un requestAnimationFrame: el primer dibujo bloquea el hilo y, en el mismo cuadro, se come la transición de entrada.
function grafica(el, opcion) {
  var g = echarts.getInstanceByDom(el) || echarts.init(el, null, { renderer: "svg" });
  opcion.textStyle = Object.assign({ fontFamily: "Inter, Arial, sans-serif", fontSize: 18, color: tok("--dim") }, opcion.textStyle || {});
  opcion.animationDuration = opcion.animationDuration || 900; opcion.animationEasing = opcion.animationEasing || "cubicOut";
  g.setOption(opcion, { replaceMerge: ["series"] }); return g; // por id: la serie que ya estaba no se redibuja, sólo entra la nueva
}
var MOD = {};
var NOTAS = {};
