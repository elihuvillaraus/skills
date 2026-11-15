// ── Estructura: DECK.caps = [[número, capítulo, [ids]]] de deck.json. El pie y el contador recorren sólo las láminas presentes en el HTML:
//    ningún segmento ni número apunta a una lámina sin construir (un prototipo navega sólo lo construido).
var CAPS = DECK.caps.map(function (c) { return [c[0], c[1], c[2].filter(function (id) { return !!$(id); })]; }).filter(function (c) { return c[2].length; });
var HECHAS = []; CAPS.forEach(function (c) { c[2].forEach(function (id) { HECHAS.push(id); }); });
var RESP = DECK.respaldo && $(DECK.respaldo) ? DECK.respaldo : null;

// ── motor ──
var actual = -1, paso = 0;
function pasos(id) { return +$(id).dataset.pasos || 0; }
function aplicar(id, p, adelante) {
  var sec = $(id);
  for (var k = 0; k <= Math.max(6, pasos(id)); k++) sec.classList.toggle("p" + k, k === p);
  void sec.offsetWidth; // el diseño del paso se aplica antes de encender lo que entra: así su transición parte de 0 y siempre corre
  sec.querySelectorAll("[data-p]").forEach(function (el) { el.classList.toggle("vis", +el.dataset.p <= p); });
  sec.querySelectorAll("[data-solo]").forEach(function (el) { el.classList.toggle("vis", +el.dataset.solo === p); });
  if (MOD[id] && MOD[id].paso) MOD[id].paso(p, adelante);
  paso = p; pie(); notas();
}
function ir(i, p, adelante) {
  if (i < 0 || i >= HECHAS.length) return;
  clearTimers();
  if (actual >= 0) { var prev = HECHAS[actual]; $(prev).classList.remove("on"); if (MOD[prev] && MOD[prev].leave) MOD[prev].leave(); }
  actual = i; var id = HECHAS[i]; $(id).classList.add("on");
  if (MOD[id] && MOD[id].enter) MOD[id].enter();
  aplicar(id, p == null ? 0 : p, adelante !== false);
  try { history.replaceState(null, "", "#" + id + (paso ? "-" + paso : "")); } catch (e) {}
}
function siguiente() { if (resp) { if (paso < pasos(RESP)) aplicar(RESP, paso + 1, true); return; } var id = HECHAS[actual]; if (paso < pasos(id)) aplicar(id, paso + 1, true); else ir(actual + 1, 0, true); }
function anterior() { if (resp) { if (paso > 0) { clearTimers(); aplicar(RESP, paso - 1, false); } return; } var id = HECHAS[actual]; if (paso > 0) { clearTimers(); aplicar(id, paso - 1, false); } else if (actual > 0) ir(actual - 1, pasos(HECHAS[actual - 1]), false); }

// ── respaldo (tecla B): fuera del recorrido y del contador; B o Esc regresa a la lámina y al paso donde se estaba ──
var resp = null;
function abrirRespaldo() {
  if (!RESP || resp) return;
  clearTimers(); var id = HECHAS[actual]; resp = { i: actual, p: paso };
  $(id).classList.remove("on"); if (MOD[id] && MOD[id].leave) MOD[id].leave();
  $(RESP).classList.add("on"); if (MOD[RESP] && MOD[RESP].enter) MOD[RESP].enter();
  aplicar(RESP, 0, true);
}
function cerrarRespaldo() {
  if (!resp) return;
  clearTimers(); $(RESP).classList.remove("on"); if (MOD[RESP] && MOD[RESP].leave) MOD[RESP].leave();
  var s = resp; resp = null; ir(s.i, s.p, false);
}

// ── pie de navegación: capítulos numerados, un segmento por lámina; el activo se llena paso a paso ──
function armarPie() {
  $("caps").innerHTML = CAPS.map(function (c, n) {
    return '<div class="cap" data-cap="' + n + '" style="flex:' + (c[2].length + 0.6) + '"><span class="et">' + (c[0] ? "<b>" + c[0] + "</b>" : "") + c[1] + '</span><span class="segs">' +
      c[2].map(function (id) { return '<span class="seg" data-id="' + id + '"><i></i></span>'; }).join("") + "</span></div>";
  }).join("");
  document.querySelectorAll("#caps .cap").forEach(function (c) {
    c.onclick = function () { cerrarRespaldo(); ir(HECHAS.indexOf(CAPS[+c.dataset.cap][2][0]), 0, true); };
  });
  $("prev").onclick = anterior; $("next").onclick = siguiente;
  $("bnotas").onclick = abrirNotas;
}
function pie() {
  var id = HECHAS[actual], g = actual;
  document.querySelectorAll("#caps .seg").forEach(function (s) {
    var k = HECHAS.indexOf(s.dataset.id), i = s.firstChild;
    s.classList.toggle("pas", k < g); s.classList.toggle("act", k === g);
    i.style.width = k < g ? "100%" : k === g ? (resp ? 100 : (paso + 1) / (pasos(id) + 1) * 100) + "%" : "0";
  });
  CAPS.forEach(function (c, n) { document.querySelector('.cap[data-cap="' + n + '"]').classList.toggle("on", c[2].indexOf(id) >= 0); });
  $("cnt").textContent = (g + 1) + " / " + HECHAS.length;
}

// ── notas del presentador (tecla N, otra ventana para la segunda pantalla) ──
var vn = null;
function abrirNotas() {
  vn = window.open("", "notas-deck", "width=760,height=560");
  if (!vn) return;
  vn.document.title = "Notas · " + DECK.titulo;
  vn.document.body.style.cssText = "font:20px/1.55 Inter,Arial,sans-serif;padding:28px 34px;color:#17171c;background:#faf9f7";
  $("bnotas").classList.add("on"); notas();
}
function notas() {
  if (!vn || vn.closed) { if ($("bnotas")) $("bnotas").classList.remove("on"); return; }
  var id = resp ? RESP : HECHAS[actual];
  vn.document.body.innerHTML = '<div style="font:600 13px monospace;letter-spacing:.14em;color:#b8361f">' + id + " · PASO " + (paso + 1) + " / " + (pasos(id) + 1) + "</div><p style=\"margin-top:14px\">" + (NOTAS[id] || "") + "</p>";
}

// ── escala del lienzo 1920×1080 a la ventana ──
function escala() { var k = Math.min(innerWidth / 1920, innerHeight / 1080); $("stage").style.transform = "translate(-50%,-50%) scale(" + k + ")"; }

document.addEventListener("keydown", function (e) {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  var k = e.key;
  if (k === "ArrowRight" || k === " " || k === "PageDown") { e.preventDefault(); siguiente(); }
  else if (k === "ArrowLeft" || k === "PageUp") { e.preventDefault(); anterior(); }
  else if (k === "b" || k === "B") { if (resp) cerrarRespaldo(); else abrirRespaldo(); }
  else if (k === "Escape") cerrarRespaldo();
  else if (k === "Home") { cerrarRespaldo(); ir(0, 0, true); }
  else if (k === "End") { cerrarRespaldo(); ir(HECHAS.length - 1, 0, true); }
  else if (k === "n" || k === "N") abrirNotas();
  else if (k === "p" || k === "P") document.body.classList.toggle("sin-pie");
  else if (k === "f" || k === "F") { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen && document.documentElement.requestFullscreen(); }
});
addEventListener("resize", escala);

HECHAS.concat(RESP ? [RESP] : []).forEach(function (id) { if (MOD[id] && MOD[id].draw) MOD[id].draw(); });
armarPie(); escala();
var h = (location.hash || "").slice(1).split("-"), j = HECHAS.indexOf(h[0]);
ir(j >= 0 ? j : 0, j >= 0 ? Math.min(+h[1] || 0, pasos(HECHAS[j])) : 0, true);

// gancho del QA
window.__deck = {
  orden: HECHAS, respaldo: RESP, ir: function (i, p) { cerrarRespaldo(); ir(i, p || 0, true); }, pasos: pasos, siguiente: siguiente, anterior: anterior,
  estado: function () { return { id: resp ? RESP : HECHAS[actual], paso: paso, respaldo: !!resp }; },
  abrirRespaldo: abrirRespaldo, cerrarRespaldo: cerrarRespaldo
};
