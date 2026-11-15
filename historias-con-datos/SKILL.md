---
name: historias-con-datos
description: El estándar de TODO reporte (TRUTH, Apollo, Iris o cualquier plataforma), de agregados o de una entidad (una llamada, un agente, un cliente). Tres modos sobre el mismo origen. Modo dirección es la entrada sin scroll, con titular de motivo y cifra y 3 cifras n / N enlazadas a su paso. Scrollytelling pone texto a la izquierda y gráfico a la derecha que cambia de forma; en una entidad va momento a momento, con zoom, cita con su segundo y calidad contra piso y meta. Video narrado sale del mismo guion. Reutiliza dataviz, hyperframes y demo-studio. Trae dos plantillas ECharts con datos de ejemplo (agregados; entidad), un verificador a 1280 y 390, y salida en HTML único sin red. Usar cuando pidan un reporte, una ficha de llamada, agente o cliente, una historia de datos, scrollytelling, «Claude Data», reporte dinámico, resumen para dirección, convertir un dashboard en historia o video, o elegir el gráfico para presentar hallazgos.
---

# historias-con-datos

Un origen de datos, **tres modos de cada reporte**. Primero el guion; los gráficos salen de él.
**El estándar de todo reporte es el de la ficha de llamada v2** (Elihu, 15-nov-2026: «esto es lo
que quiero en TODOS los reportes»): léelo en `references/estandar-reporte.md` antes de empezar.
Origen y porqué de cada regla: `docs/research/historias-con-datos.md` en speechlytics.

## Los tres modos (decisión de Elihu, 14-nov-2026)

| Modo | Para quién | Qué es |
| --- | --- | --- |
| **1. Modo dirección** (pantalla de entrada) | Dirección, de un vistazo | Una pantalla **sin scroll**. Lleva corte, titular con su cifra, bajada con cómo quedó, 3 cifras `n / N (%)` (cada una con «Ver por qué ↓» a su paso) y el gráfico ideal. Si no cabe, sobra algo |
| **2. Scrollytelling** | Supervisores: el porqué | **Texto a la izquierda que explica el gráfico fijo a la derecha** (5 : 7); en móvil, el gráfico arriba. Cada paso usa la forma ideal para SU dato y cambia de forma cuando cambia la pregunta |
| **3. Video narrado** | Reuniones rápidas, o enviarlo como reporte dinámico | Los mismos pasos, leídos en voz alta; cada cifra entra cuando la voz la dice. `hyperframes` + `demo-studio` + `media-use`. En producto, «Ver como video» vive en el corte |

Debajo de los tres, la **consulta densa** para quien revisa o corrige, y la **tabla** con cada cifra.

## Dos plantillas: elige por lo que cuenta el reporte

| Reporte | Plantilla | Formas que trae |
| --- | --- | --- |
| **De agregados**: un periodo, una campaña, un corte | `assets/reporte/` | `sankey` (flujo de ≥ 3 niveles), `barras` (comparar una tasa entre grupos) |
| **De una entidad**: una llamada, un agente, un cliente | `assets/entidad/` | `llamada` (la entidad en su tiempo: zoom a cada momento, turno resaltado, segundo marcado, sentimiento), `calidad` (contra piso y meta, con sus dimensiones) |

Las dos comparten motor (pasos, línea de activación, conteo, cifras desde los datos, tokens →
rgba, `notMerge` al cambiar de forma) y `assets/vendor/echarts-6.1.0.min.js` (la versión del
`bun.lock` de TRUTH). Copia la carpeta de la plantilla **y** `assets/vendor/` al proyecto (no edites
la skill). Cambia sólo los tokens de `:root` (oklch incluido) y el `<script id="datos">`; en
agregados, también el modo dirección y las `<section class="paso">`.

- **Agregados**: `data-resaltar` acepta
  `{"forma":"sankey","acento":"info"|"riesgo","nodos":[...],"enlaces":[[o,d]],"conVecinos":true}` o
  `{"forma":"barras","de":[grupos],"a":"destino","destacar":[...],"acento":"riesgo"}`. Claves de
  cifra: `"total"`, `"Nodo"`, `"Origen>Destino"`; `veces:A|B` divide dos tasas.
- **Entidad**: todo sale de `#datos`: `entidad` (el corte), `titular`, `bajada`, `estados`,
  `respuestas` (las 3 cifras con su paso), `cifras` (con nombre), `turnos`, `sentimiento`,
  `calidad` y **`pasos` como datos puros** (`etq`, `t`, `turnos`, `subrayar`, `frase`, `lecturas`,
  `cifra`, `forma`). `{calidad.meta}` en un texto se rellena desde los datos. Con `"audio": "<url>"`
  aparecen «Oír en m:ss» y cada rombo salta a su segundo.
- Una forma nueva = una función en `FORMAS`. Enlace directo a un paso: `#paso-3`.

**Dentro del producto TRUTH** no se copia el HTML: cada forma va por `EChart` (`opcion(t, tam)`,
`etiqueta`, `tabla`) y las series nuevas se registran en `echart-motor.ts`
(`references/echarts.md`).

## Flujo

1. **Tres preguntas antes de nada** (si el pedido no las contesta, contéstalas tú y dilas): qué son
   los datos y de dónde salen (`n`, `N`, periodo, origen); qué afirma el reporte en una frase;
   claro u oscuro y para qué plataforma (sus tokens).
2. **Elige la plantilla** (agregados o entidad) y **escribe el guion** (`references/guion.md`).
3. **Elige cada forma con `dataviz`** (skill integrada: `choosing-a-form.md`, validador,
   anti-patrones). **Ninguna forma es la predeterminada**; las de las plantillas son ejemplos.
4. **Construye** modo dirección, pasos, consulta y tabla; el video, desde los mismos pasos.
5. **Repasa cada titular contra su gráfico y contra los demás pasos** (`estandar-reporte.md` § 6).
   Hacerlo cambió dos titulares de la ficha real y uno de cada plantilla.
6. **Verifica tú** (abajo) y entrega con recibo: criterios, evidencia (capturas), riesgo, vuelta atrás.

## Reglas que no se negocian

- **Toda cifra es `n / N (%)`**, también en tooltip, texto y voz. Una escala se escribe `72 / 100`.
- **Las cifras del texto salen de los datos**, no se teclean.
- **Toda afirmación sobre una entidad lleva su cita con su segundo**, con lo leído subrayado y su ID.
- **«Resolución aparente», nunca «resuelta» a secas.** El resumen automático no va de titular.
  Lo que dice una sola parte se atribuye.
- **Datos de ejemplo inventados y marcados** (corte, cada figura, pie). De un reporte real se
  aprende la forma; nunca pasan a la skill su transcripción, montos, nombres, IDs, audio ni capturas.
- **Color sigue a la entidad**; un acento por paso, en lo que la frase nombra.
- **Tokens de la plataforma, nunca paleta Tailwind cruda.** Sin nombres de proveedor ni de modelo.
- **Tabla equivalente** siempre. **Movimiento reducido y móvil** son parte del entregable.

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
