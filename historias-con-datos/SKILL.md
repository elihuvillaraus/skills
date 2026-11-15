---
name: historias-con-datos
description: Convierte un reporte o un conjunto de datos en tres modos sobre el mismo origen, para TRUTH, Apollo, Iris o cualquier plataforma. Los modos son pantalla de entrada «modo dirección» (todo de un vistazo, sin scroll), scrollytelling para supervisores (el porqué paso a paso, texto a la izquierda y gráfico fijo a la derecha) y video narrado para reuniones o como reporte dinámico. En cada paso elige el gráfico ideal para su dato. Reutiliza dataviz, hyperframes, demo-studio y scroll-world en vez de duplicarlas. Trae una plantilla con ECharts que incluye dirección + scrollytelling, Sankey y barras, n / N, reduced-motion, móvil, tabla equivalente y HTML único sin red, y un verificador que captura cada paso a 1280 y 390. Usar cuando pidan una historia de datos, scrollytelling, scrolly, «estilo NYT», «Claude Data», reporte dinámico, resumen para dirección, convertir un dashboard o reporte en historia o en video, o elegir el gráfico y el formato para presentar hallazgos.
---

# historias-con-datos

Un origen de datos, **tres modos de cada reporte**. Primero el guion; los gráficos salen de él.
Origen y porqué de cada regla: `docs/research/historias-con-datos.md` en speechlytics.

## Los tres modos (decisión de Elihu, 14-nov-2026)

| Modo | Para quién | Qué es | Construir con |
| --- | --- | --- | --- |
| **1. Modo dirección** (pantalla de entrada) | Dirección, de un vistazo | Una pantalla **sin scroll**: la conclusión como titular, 3 cifras `n / N (%)`, el gráfico ideal de esa conclusión y el enlace al porqué. Si no cabe, sobra algo | `assets/reporte/` (bloque `data-modo="direccion"`) |
| **2. Scrollytelling** | Supervisores: el porqué | Pasos: **texto a la izquierda que explica el gráfico fijo a la derecha**; en móvil, el gráfico arriba y el texto debajo. Cada paso usa la forma ideal para SU dato | `assets/reporte/` + `references/scrollytelling.md` |
| **3. Video narrado** | Reuniones rápidas, o enviarlo como reporte dinámico | El mismo guion con locución; cada cifra entra cuando la voz la dice | `hyperframes` (render) + `demo-studio` (voz sincronizada palabra por palabra) + `media-use` |

Los tres modos comparten los datos, el guion y las cifras: si cambia un número, cambia en los
tres. Un dashboard para explorar sin guía es una pantalla de producto, no un modo del reporte.

## Flujo

1. **Tres preguntas antes de nada** (si el pedido no las contesta, contéstalas tú y dilas):
   qué son los datos y de dónde salen (`n`, `N`, periodo, origen); qué afirma el reporte en una
   frase; claro u oscuro y para qué plataforma (sus tokens).
2. **Escribe el guion** (`references/guion.md`): la conclusión y las 3 cifras del modo dirección,
   luego los pasos. Cada paso = frase que afirma + la forma ideal para su dato + qué resalta + la
   cifra `n / N (%)`.
3. **Elige cada forma con `dataviz`** (skill integrada: `choosing-a-form.md`, validador de
   paleta, anti-patrones). La forma la decide el trabajo del dato en ESE paso: flujo de ≥ 3
   niveles → Sankey; comparar una tasa entre grupos → barras ordenadas; trayectoria → línea; etc.
   **Ninguna forma es la predeterminada.** El Sankey de la plantilla es un ejemplo.
4. **Construye** modo dirección y scrollytelling desde la plantilla; el video, desde el mismo guion.
5. **Relee cada titular con su forma ideal ya dibujada.** Cambiar de forma puede destapar que el
   titular era falso (ver la trampa de las barras en `references/scrollytelling.md`).
6. **Verifica tú** (abajo) y entrega con recibo: criterios, evidencia (capturas), riesgo, vuelta atrás.

## Reglas que no se negocian

- **Toda cifra es `n / N (%)`**, también en tooltip, texto y voz. Un porcentaje solo no sale.
- **Las cifras del texto salen de los datos**, no se teclean: la plantilla rellena `data-valor`
  y `data-metric` desde el JSON. Cambias los datos y la prosa se actualiza.
- **Datos de ejemplo, marcados** en el modo dirección, en cada figura y en el pie. Nunca datos
  inventados presentados como reales; un marco vacío es mejor que un número falso.
- **Color sigue a la entidad**, en orden fijo; énfasis = un acento + gris. El acento es para lo
  que el paso nombra, no para todo lo que toca.
- **Tokens de la plataforma, nunca paleta Tailwind cruda.** Sin nombres de proveedor ni IDs de
  modelo en pantalla.
- **Tabla equivalente** siempre presente.
- **Movimiento reducido y móvil son parte del entregable**, no un extra.

## Plantilla `assets/reporte/`

`index.html` (fuente) + `vendor/echarts-6.1.0.min.js` (la versión que fija el `bun.lock` de
TRUTH). Trae el modo dirección y un scrollytelling de 5 pasos con **dos formas**: Sankey (pasos
1, 2 y 5: el flujo) y barras ordenadas (pasos 3 y 4: comparar tasas). Para un reporte nuevo,
copia la carpeta al proyecto (no edites la skill) y cambia sólo:

- el bloque `:root` de tokens (cualquier color CSS, oklch incluido);
- el `<script id="datos">` (niveles, enlaces, nombres cortos para móvil);
- el modo dirección (titular, 3 `.cifra[data-metric]`, `data-estado` de su gráfico);
- las `<section class="paso">`: texto, `data-titulo` y `data-resaltar`.

Formas disponibles en `FORMAS` (añadir otra = una función que devuelve la opción de ECharts):

- `{"forma":"sankey","acento":"info"|"riesgo","nodos":[...],"enlaces":[[origen,destino]],"conVecinos":true}`
- `{"forma":"barras","de":[grupos],"a":"destino","destacar":[...],"acento":"riesgo"}`: tasa
  `de → a` por grupo, ordenada.

Claves de cifra: `"total"`, `"Nodo"` o `"Origen>Destino"` (denominador: el origen); `veces:A|B`
divide dos tasas. Enlace directo a un paso: `#paso-3`.

**Dentro del producto TRUTH** no se copia el HTML: cada forma va por `EChart` (`opcion(t, tam)`,
`etiqueta`, `tabla`) y las series nuevas se registran en `echart-motor.ts`. Pasos en
`references/echarts.md`.

## Verificar (obligatorio antes de entregar)

```bash
S=~/.agents/skills/historias-con-datos/scripts
python3 -I $S/empaquetar.py <carpeta>/index.html            # → <carpeta>/dist/index.html, un solo archivo sin red
node $S/capturar.mjs <carpeta>/dist/index.html <salida>      # dirección + cada paso a 1280×800 y 390×844, claro/oscuro, reduced-motion
ghostex visual check <carpeta>/dist/index.html               # desbordes a 390 y 1280 (página completa)
```

`capturar.mjs` sale con 1 si:

- el modo dirección no cabe en la primera pantalla;
- un paso no se activa o su texto no llega a opacidad 1;
- algo desborda en horizontal;
- hay errores de consola.

**Mira las capturas**: el script no ve etiquetas encimadas ni un titular que el gráfico desmiente.
`ghostex visual check` fotografía la página entera con un viewport tan alto como el documento:
sirve para desbordes, no para el estado de cada paso.
