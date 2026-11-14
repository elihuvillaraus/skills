---
name: historias-con-datos
description: Cuenta historias con datos en cuatro formatos sobre un mismo origen, dashboard, scrollyteller (historia por scroll con gráfico fijo que se transforma por paso), visual short (video narrado) y visual analysis, para TRUTH, Apollo, Iris o cualquier plataforma, reutilizando dataviz, hyperframes, demo-studio y scroll-world en vez de duplicarlas. Trae una plantilla de scrollytelling con ECharts (Sankey interactivo, conteo de cifras, n / N, reduced-motion, móvil, tabla equivalente, HTML único sin red) y un verificador que captura cada paso a 1280 y 390. Usar cuando pidan una historia de datos, scrollytelling, scrolly, «estilo NYT», «Claude Data», convertir un dashboard o reporte en historia o en video, un Sankey o flujo narrado, o elegir el formato para presentar hallazgos.
---

# historias-con-datos

Un origen de datos, cuatro salidas. La decisión es el **formato** y el **guion**; el gráfico sale de
ahí. Origen y porqué de cada regla: `docs/research/historias-con-datos.md` en speechlytics.

## Flujo

1. **Tres preguntas antes de nada** (si el pedido no las contesta, contéstalas tú y dilas):
   qué son los datos y de dónde salen (`n`, `N`, periodo, origen); qué afirma la historia en una
   frase; claro u oscuro y para qué plataforma (sus tokens).
2. **Elige el formato** con la tabla de abajo. Si dudas entre dashboard e historia: quien explora
   sin guía → dashboard; quien tiene que entender una conclusión → scrollyteller o short.
3. **Escribe el guion de pasos** antes del código: `references/guion.md`. Cada paso = una frase que
   afirma + qué cambia en el gráfico + la cifra `n / N (%)`.
4. **Elige la forma con `dataviz`** (skill integrada: `choosing-a-form.md`, validador de paleta,
   anti-patrones). No repitas aquí sus reglas; córrelas.
5. **Construye** con la pieza que corresponde (tabla). Para scrollyteller, copia la plantilla.
6. **Verifica tú** (abajo) y entrega con recibo: criterios, evidencia (capturas), riesgo, vuelta atrás.

## Formatos → qué se usa

| Formato | Para | Construir con |
| --- | --- | --- |
| **Dashboard** | Explorar: KPIs `n / N`, filtros en una fila, tooltip en cada marca | TRUTH (producto): el primitivo `EChart` y las formas `Grafico*` de `components/cohere/charts/`, tema desde tokens. Otra plataforma: sus componentes de gráfico, si los tiene. Página autónoma: ECharts. Detalle en `references/echarts.md` |
| **Scrollyteller** | Una conclusión que se recorre paso a paso; presentación ejecutiva | `assets/scrolly-sankey/` + `references/scrollytelling.md` |
| **Visual short** | La misma historia narrada en video | `hyperframes` (render) + `demo-studio` (voz sincronizada, HTML sin red) + `media-use`. La voz es el reloj: cada cifra entra cuando la voz la dice |
| **Visual analysis** | Modo de dashboard para UNA pregunta: distribución por categoría y contrafactual («con y sin el mejor») | Igual que dashboard. No es un pipeline aparte |
| Recorrido 3D de marca | Emoción, espacio, producto físico; no datos | `scroll-world` |

## Reglas que no se negocian

- **Toda cifra es `n / N (%)`**, también en tooltip, texto y voz. Un porcentaje solo no sale.
- **Las cifras del texto salen de los datos**, no se teclean: la plantilla rellena `data-valor`
  y `data-metric` desde el JSON. Cambias los datos y la prosa se actualiza.
- **Datos de ejemplo, marcados en tres sitios** (portada, figura, pie). Nunca datos inventados
  presentados como reales; un marco vacío es mejor que un número falso.
- **Color sigue a la entidad**, en orden fijo; énfasis = un acento + gris. Un acento es para lo que
  el paso nombra, no para todo lo que toca (un nodo pintado entero afirma que todo su volumen sigue
  ese camino).
- **Tokens de la plataforma, nunca paleta Tailwind cruda** (`text-red-500` y similares). Sin
  nombres de proveedor ni IDs de modelo en pantalla.
- **Tabla equivalente** siempre presente: accesibilidad, impresión y quien quiera el número exacto.
- **Un Sankey sólo con ≥ 3 niveles y flujo real de muchos a muchos.** Con dos categóricas cruzadas
  es part-to-whole o mapa de calor (TRUTH ya retiró uno por eso). Y di lo que no conserva: la ruta
  completa de cada unidad.
- **Movimiento reducido y móvil son parte del entregable**, no un extra.

## Plantilla `assets/scrolly-sankey/`

`index.html` (fuente, ~400 líneas) + `vendor/echarts-6.1.0.min.js` (la versión que fija el
`bun.lock` de TRUTH). Para una historia nueva, copia la carpeta al proyecto (no edites la skill) y
cambia sólo: el bloque `:root` de tokens (cualquier color CSS, oklch incluido), el
`<script id="datos">` (niveles, enlaces, nombres cortos para móvil) y las `<section class="paso">`
(texto + `data-resaltar`). El motor no se toca. Otro tipo de gráfico: sustituye `opcion()` y
conserva pasos, cifras, tabla y verificación (`references/echarts.md`).

**Dentro del producto TRUTH** no se copia el HTML: la misma opción va por `EChart`
(`opcion(t, tam)`, `etiqueta`, `tabla`) y el Sankey se registra en `echart-motor.ts`. Pasos en
`references/echarts.md`.

`data-resaltar` acepta `{"acento":"info"|"riesgo","nodos":[...],"enlaces":[[origen,destino]],"conVecinos":true}`;
`{}` = todo en contexto. Claves de cifra: `"total"`, `"Nodo"` o `"Origen>Destino"` (denominador:
el origen). Enlace directo a un paso: `#paso-3`.

## Verificar (obligatorio antes de entregar)

```bash
S=~/.agents/skills/historias-con-datos/scripts
python3 -I $S/empaquetar.py <carpeta>/index.html            # → <carpeta>/dist/index.html, un solo archivo sin red
node $S/capturar.mjs <carpeta>/dist/index.html <salida>      # cada paso a 1280×800 y 390×844, claro/oscuro, reduced-motion
ghostex visual check <carpeta>/dist/index.html               # desbordes a 390 y 1280 (página completa)
```

`capturar.mjs` sale con 1 si un paso no se activa, si un texto no llega a opacidad 1, si algo
desborda en horizontal o si hay errores de consola. **Mira las capturas**: el script no ve
etiquetas encimadas ni un énfasis que dice algo falso. `ghostex visual check` fotografía la página
entera con un viewport tan alto como el documento: sirve para desbordes, no para el estado de cada
paso (las animaciones salen a medias y `dvh` se estira).
