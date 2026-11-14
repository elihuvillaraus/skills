# ECharts en historias

## Dónde va cada cosa

| Contexto | Gráfico |
| --- | --- |
| Producto TRUTH (`apps/web`) | **Siempre ECharts, por el primitivo** de `components/cohere/charts/`: `echart.tsx` (`EChart`), `echart-formas.tsx` (`GraficoRanking`, `GraficoContraPromedio`, `GraficoRangos`, `GraficoMapaDeCalor`, `GraficoCurvaAcumulada`, `GraficoAcumuladoAnual`), `echart-tema.ts` (tema desde tokens), `echart-motor.ts` (registro por módulos). Regla en `CLAUDE.md` § Gráficos; `charts/__tests__/solo-echarts.test.ts` falla con recharts o con `echarts` importado fuera de `charts/`. `echarts` 6.1.0 |
| Iris | Verificado sólo esto: el `package.json` de `iris-rebrand` y el de `sellia` declaran `recharts`. Antes de construir ahí, mira sus componentes de gráfico |
| Historias, decks y páginas autónomas (cualquier plataforma) | ECharts 6.1.0 incrustado, como la plantilla `assets/scrolly-sankey/` |

Verifica el primitivo en `origin/master`, no en un checkout local atrasado: el 14-nov-2026 el
`master` local iba 175 commits detrás y no tenía `echarts`.

## Tema desde los tokens

- **Nunca un hex en una opción.** En TRUTH, `opcion(t, tam)` recibe `TokensGrafico` ya resueltos:
  `t.color(seriesColor(i))`, `t.color(seqColor(n))`, `t.color("var(--viz-mute)")`, `t.texto`,
  `t.textoTenue`, `t.superficie`, `t.popover`, `t.sinMovimiento`. `EChart` repinta solo al cambiar
  de modo o de preset.
- **Fuera del producto**, la plantilla hace lo mismo a mano: tokens en `:root` (copiados del preset,
  oklch incluido) y `token()` los resuelve a `rgba()` con una sonda y un lienzo de 1 px, el método
  de `leerTokens()` en `echart.tsx`. ECharts no entiende `var()` ni `oklch()` por sí solo.
- Mapeo de la plantilla: contexto `--viz-mute`, acento info `--viz-2`, acento riesgo `--viz-3`,
  nodo neutro `--nodo`, texto `--foreground`, tooltip con `--foreground` de fondo. Los dos acentos
  pasan el validador de `dataviz` en claro y oscuro (ΔE CVD ≥ 24).
- Texto nunca del color de la serie; la identidad la lleva una marca (cuadro de 12 px) al lado.

## Llevar la historia al producto TRUTH

1. Registra `SankeyChart` (de `echarts/charts`) en `echart-motor.ts`: hoy sólo trae barras y mapa
   de calor, y cada tipo pesa en el chunk.
2. Escribe la forma como `GraficoSankey` en `echart-formas.tsx` sobre `EChart`: la función
   `opcion()` de la plantilla casi entera, con `t.color(...)` en lugar de `token()` y
   `t.sinMovimiento` en lugar de `matchMedia`. `alto` como función del ancho (angosto → nombres
   cortos), `etiqueta` con la frase del paso y `tabla` con los enlaces.
3. El scroll (pasos, `IntersectionObserver`, conteo) va en un componente cliente que cambia la prop
   de estado; `EChart` aplica la opción nueva.
4. Pasa `check:design`, `check:frontera`, `type-check` y la prueba `solo-echarts`. Antes de añadir
   la forma, la regla de `charts/index.ts`: un Sankey sólo con ≥ 3 niveles y flujo de muchos a muchos.

## Patrón de un paso

```js
chart.setOption(opcion(), { replaceMerge: ["series"] }); // estado completo, no parches
```
`opcion()` construye todo desde `estado` (el `data-resaltar` del paso). Con
`animationDurationUpdate: 650` ECharts anima colores y opacidades entre pasos; con movimiento
reducido, `animation: false`.

## Sankey

- `layoutIterations: 0`: respeta el orden de los datos. Sin esto el layout reordena nodos al
  cambiar el estado y la posición deja de seguir a la entidad.
- `nodeAlign: "justify"`, `draggable: false`, `emphasis: { focus: "adjacency" }` (el hover
  resalta vecinos en cualquier paso), `renderer: "svg"` (el mismo que usa el motor de TRUTH).
- Etiquetas: columnas 0 y 1 a la derecha, última a la izquierda; nombre en negrita y valor debajo;
  `textBorderColor` = fondo, ancho 3, para leer sobre las bandas.
- Tooltip de banda: `origen → destino · n / N (%) de <origen>`. De nodo: `n / total (%)`.
- Comprueba conservación (entra = sale en nodos intermedios) antes de dibujar.

## Otras formas con la misma plantilla

Sustituye `opcion()` y conserva lo demás. En TRUTH, mira primero si una `Grafico*` ya hace el
trabajo. La de la captura de Claude Data (puntos por categoría, línea de referencia al 100 % y
barra de promedio): `GraficoContraPromedio` ya cubre «cada fila contra la regla del promedio de
su misma población» con barras de tasa; la nube de puntos de cada elemento no existe y sería
una forma nueva.
