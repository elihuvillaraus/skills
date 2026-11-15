/* P02 · las nueve sucursales; en el paso 1 las fichas cambian sin parar (el caos); en el 2 se ordenan bajo una sola lectura */
MOD.P02 = (function () {
  var SUC = ["Norte", "Centro", "Sur", "Bajío", "Golfo", "Pacífico", "Valle", "Sierra", "Costa"];
  var FILAS = [["Canal", ["Correo", "Chat", "Teléfono", "WhatsApp", "Portal"]], ["Sistema", ["Mesa A", "Mesa B", "Hoja", "CRM propio"]], ["Horario", ["24 h", "Hábil", "Extendido"]], ["Prioridad", ["Por fecha", "Por cliente", "Por monto", "Libre"]]];
  var r = rng(5), vivo = false;
  function draw() {
    var s = '<span></span>' + SUC.map(function (n, i) { return '<span class="col" style="transition-delay:' + i * 50 + 'ms">' + n + "</span>"; }).join("");
    FILAS.forEach(function (f, fi) {
      s += '<span class="rot">' + f[0].toUpperCase() + "</span>";
      SUC.forEach(function (n, i) { s += '<span class="ch" style="transition-delay:' + (200 + fi * 80 + i * 40) + 'ms">' + f[1][(i + fi * 2) % f[1].length] + "</span>"; });
    });
    $("matriz2").innerHTML = s;
  }
  function caos() {
    if (!vivo) return;
    var chs = document.querySelectorAll("#matriz2 .ch");
    for (var k = 0; k < 7; k++) {
      var i = Math.floor(r() * chs.length), fila = FILAS[Math.floor(i / SUC.length)][1], ch = chs[i];
      ch.classList.remove("gira"); void ch.offsetWidth; ch.classList.add("gira");
      (function (ch, v) { later(function () { ch.textContent = v; }, 250); })(ch, fila[Math.floor(r() * fila.length)]);
    }
    later(caos, 700);
  }
  return {
    draw: draw,
    enter: function () { $("matriz2").classList.remove("vis"); },
    leave: function () { vivo = false; },
    paso: function (p) {
      var m = $("matriz2"); void m.offsetWidth; m.classList.add("vis");
      vivo = p === 1; if (vivo) later(caos, 500);
    }
  };
})();

NOTAS.P02 = "Corporativo Demo opera nueve sucursales y cada una atiende a su manera: unas por correo, otras por chat o por teléfono; con mesas de ayuda distintas, horarios distintos y su propia regla para decidir qué va primero. Ese es el reto: cada combinación cambia todo el tiempo. ORBE las lee todas en un solo tablero, sin pedirle a ninguna sucursal que cambie cómo trabaja.";
