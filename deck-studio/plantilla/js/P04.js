/* P04 · ECharts: el antes (paso 0), el después con ORBE (paso 1) y la meta (paso 2). El color sigue a la serie, nunca al paso. */
MOD.P04 = (function () {
  var MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct"];
  var ANTES = [1240, 1310, 1280, 1350, 1300, 1270, null, null, null, null];
  var CON = [null, null, null, null, null, 1270, 980, 820, 690, 620];
  function opcion(p) {
    var serie = function (id, nombre, datos, color, marca) {
      return { id: id, name: nombre, type: "line", data: datos, symbolSize: 12, lineStyle: { width: 5, color: color }, itemStyle: { color: color },
        label: { show: true, position: "top", fontSize: 18, color: color, formatter: function (d) { return d.dataIndex === marca ? fmt(d.value) : ""; } } };
    };
    var s = [serie("antes", "Antes", ANTES, tok("--viz-4"), 5)];
    if (p >= 1) s.push(serie("con", "Con ORBE", CON, tok("--accent-ink"), 9));
    if (p >= 2) s[s.length - 1].markLine = { symbol: "none", silent: true, lineStyle: { type: "dashed", width: 3, color: tok("--pos") }, label: { formatter: "Meta 600", fontSize: 18, color: tok("--pos"), position: "insideStartTop" }, data: [{ yAxis: 600 }] };
    return {
      grid: { left: 90, right: 40, top: 40, bottom: 60 },
      xAxis: { type: "category", data: MESES, boundaryGap: false, axisLine: { lineStyle: { color: tok("--hair") } }, axisTick: { show: false }, axisLabel: { fontSize: 20, color: tok("--dim") } },
      yAxis: { type: "value", min: 0, max: 1500, interval: 500, splitLine: { lineStyle: { color: tok("--line") } }, axisLabel: { fontSize: 20, color: tok("--dim"), formatter: function (v) { return fmt(v); } } },
      series: s
    };
  }
  return {
    draw: function () { echarts.init($("graf4"), null, { renderer: "svg" }); }, // el arranque de ECharts es caro: se paga al cargar, nunca al entrar
    enter: function () { echarts.getInstanceByDom($("graf4")).clear(); }, // al entrar, la gráfica se dibuja de nuevo
    // el dibujo va en el cuadro siguiente: si bloquea el hilo en el mismo cuadro del cambio de paso, se come el fundido de entrada (WebKit)
    paso: function (p) { requestAnimationFrame(function () { requestAnimationFrame(function () { grafica($("graf4"), opcion(p)); }); }); }
  };
})();

NOTAS.P04 = "Este es el resultado que más le importa a operaciones. De enero a junio, las quejas por entrega se mantenían cerca de mil trescientas al mes. En julio, ORBE empezó a avisar al supervisor el mismo día de cada entrega en riesgo, y para octubre las quejas bajaron a seiscientas veinte: la mitad. La meta del año es seiscientas, y ya está a un paso.";
