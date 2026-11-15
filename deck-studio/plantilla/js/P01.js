/* P01 · el flujo de tickets nunca se detiene: cruzan la lente y los que importan salen encendidos */
MOD.P01 = (function () {
  var svg, ts = [], raf = 0, t0 = 0, N = 46, W = 1500, LX = 980, CY = 140;
  function draw() {
    svg = $("flujo1"); var r = rng(11), s = '<circle class="lente-h" cx="' + LX + '" cy="' + CY + '" r="118"/><circle class="lente" cx="' + LX + '" cy="' + CY + '" r="118"/>';
    for (var i = 0; i < N; i++) {
      ts.push({ x: r() * W, y: CY + (r() - 0.5) * 190, v: 90 + r() * 120, c: r() < 0.22, w: 34 + r() * 30 });
      s += '<rect class="t" rx="5" height="18"/>';
    }
    s += '<g class="dec"><path d="M' + (W + 40) + " " + CY + 'h70m-14 -10l14 10-14 10" fill="none" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><text x="' + (W + 126) + '" y="' + (CY + 12) + '">DECISIÓN</text></g>';
    svg.innerHTML = s; ts.forEach(function (t, i) { t.el = svg.querySelectorAll(".t")[i]; });
  }
  function frame(now) {
    if (!t0) t0 = now; var dt = Math.min(0.05, (now - t0) / 1000); t0 = now;
    ts.forEach(function (t) {
      t.x += t.v * dt; if (t.x > W) t.x = -60;
      var pasada = t.x > LX, y = pasada ? t.y + (CY - t.y) * Math.min(1, (t.x - LX) / 400) : t.y; // al cruzar la lente, convergen hacia la decisión
      t.el.setAttribute("x", t.x.toFixed(1)); t.el.setAttribute("y", (y - 9).toFixed(1)); t.el.setAttribute("width", t.w.toFixed(0));
      t.el.setAttribute("class", pasada && t.c ? "t c" : "t"); t.el.style.opacity = pasada && !t.c ? 0.35 : 1;
    });
    raf = requestAnimationFrame(frame);
  }
  return { draw: draw, enter: function () { t0 = 0; cancelAnimationFrame(raf); raf = requestAnimationFrame(frame); }, leave: function () { cancelAnimationFrame(raf); } };
})();

NOTAS.P01 = "Buenos días. Cada día, las nueve sucursales de Corporativo Demo reciben cientos de tickets en los que el cliente cuenta qué le pasó, qué espera y si piensa quedarse. Hoy les mostramos cómo cada uno de esos tickets se vuelve una decisión, el mismo día.";
