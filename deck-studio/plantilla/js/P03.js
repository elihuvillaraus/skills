/* P03 · la fila activa crece; a la derecha, la forma que mejor dice esa cifra (puntos, años, barras) */
MOD.P03 = (function () {
  var NPUN = 128, ANIOS = 2.43;
  function draw() {
    var s = ""; for (var i = 0; i < NPUN; i++) s += "<i></i>"; $("puntos3").innerHTML = s;
    $("anios3").innerHTML = "<span><i></i></span><span><i></i></span><span><i></i></span>";
  }
  function puntos(adelante) {
    var ps = $("puntos3").children, cont = $("cont3"), meta = 128400;
    for (var i = 0; i < ps.length; i++) ps[i].className = "";
    if (!adelante) { for (var j = 0; j < NPUN; j++) ps[j].className = j === NPUN - 1 ? "on ult" : "on"; cont.textContent = fmt(meta); return; }
    var dur = 1700, t0 = performance.now();
    (function tick(now) {
      var f = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - f, 3), n = Math.floor(e * NPUN);
      for (var k = 0; k < n; k++) ps[k].className = "on";
      if (f >= 1) ps[NPUN - 1].className = "on ult";
      cont.textContent = fmt(e * meta);
      if (f < 1 && MOD.P03.vivo) requestAnimationFrame(tick);
    })(t0);
  }
  function anios(adelante) {
    var as = $("anios3").children;
    for (var k = 0; k < as.length; k++) (function (k) {
      var h = k < 2 ? 100 : (ANIOS - 2) * 100, el = as[k].firstChild;
      el.style.transition = adelante ? "" : "none"; el.style.height = "0%";
      if (!adelante) el.style.height = h + "%"; else later(function () { el.style.height = h + "%"; }, 120 + k * 160);
    })(k);
  }
  function barras(vis, adelante) {
    vis.querySelectorAll(".t i").forEach(function (i, k) { i.style.transition = adelante ? "" : "none"; i.style.width = "0"; later(function () { i.style.width = i.dataset.w + "%"; }, adelante ? 150 + k * 500 : 0); });
  }
  return {
    draw: draw, vivo: false,
    enter: function () { this.vivo = true; },
    leave: function () { this.vivo = false; },
    paso: function (p, adelante) {
      document.querySelectorAll("#filas3 .fila").forEach(function (f) { f.classList.toggle("act", +f.dataset.f === p); });
      var vis = document.querySelectorAll("#P03 .der .vz")[p];
      if (p === 0) puntos(adelante); else if (p === 1) anios(adelante); else barras(vis, adelante);
    }
  };
})();

NOTAS.P03 = "Esto ya opera. Desde enero, ORBE leyó ciento veintiocho mil cuatrocientos tickets, todos, completos. Son más de veintiún mil horas de conversación con clientes: casi dos años y medio si alguien los leyera sin parar. Lo que antes tardaba tres días en llegar al supervisor, hoy llega en cuatro minutos. Y con el ritmo que medimos en el ensayo, cada sucursal puede procesar unos seis mil tickets al día; es un cálculo, y crece con el volumen.";
