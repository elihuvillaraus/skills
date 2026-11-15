/* P05 · el cursor recorre la réplica: paso 1 abre la alerta, paso 2 resuelve la entrega */
MOD.P05 = (function () {
  function a(el, x, y) { el.style.left = x + "px"; el.style.top = y + "px"; }
  function clic(c) { c.classList.remove("clic"); void c.offsetWidth; c.classList.add("clic"); }
  return {
    paso: function (p, adelante) {
      var c = $("cur5"), det = $("det5"), fila = $("fila5"), btn = $("btn5"), ok = $("ok5");
      det.classList.toggle("on", p >= 1); fila.classList.toggle("sel", p >= 1); btn.classList.toggle("on", false); ok.classList.toggle("on", p >= 2);
      c.style.opacity = 1;
      if (p === 0) { a(c, 1100, 470); if (adelante) { c.style.transition = "none"; a(c, 1300, 560); void c.offsetWidth; c.style.transition = ""; later(function () { a(c, 1100, 470); }, 60); } }
      if (p === 1) { a(c, 700, 268); later(function () { clic(c); }, 700); }
      if (p === 2) { a(c, 1260, 418); later(function () { clic(c); btn.classList.add("on"); }, 750); }
    }
  };
})();

NOTAS.P05 = "Esta es la pantalla que usa el supervisor. Cada mañana ve las alertas del día, ordenadas por riesgo. Abre una: el cliente escribió que si mañana su mueble llega tarde, cancela el pedido. Con un clic reprograma la entrega con prioridad y el cliente queda avisado. Ese ticket ya no se convierte en queja.";
