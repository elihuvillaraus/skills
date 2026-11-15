# El estándar de todo reporte

De la ficha de llamada v2 de TRUTH (`docs/tasks/pantallas-v2/ficha/reporte/` y la sección «En
pantallas densas» de `docs/tasks/pantallas-v2/DIRECCION.md`, 14-nov-2026). Elihu: «Esto es lo que
quiero en TODOS los reportes». Vale igual para un reporte de agregados (`assets/reporte/`) y para el
de una entidad: una llamada, un agente, un cliente (`assets/entidad/`).

## Contenido

1. Anatomía (las cinco piezas, en orden)
2. Modo dirección
3. Los pasos
4. Formas de una entidad: `llamada` y `calidad`
5. Evidencia
6. Repaso de titulares (obligatorio)
7. El guion como datos (el contrato del video)
8. Qué no se copia nunca

## 1. Anatomía

| # | Pieza | Agregados | Una entidad |
| --- | --- | --- | --- |
| 1 | **Corte** | Línea mono: `CLIENTE · PERIODO · N LLAMADAS`; a la derecha «Ver como video» y filtros | Línea mono con la identidad: tipo e id, fecha y hora, duración, grupo, agente |
| 2 | **Modo dirección** | Conclusión + 3 cifras + gráfico ideal de la conclusión | Motivo + cifra + bajada + estados + 3 cifras + la entidad entera con sus momentos |
| 3 | **Scrollytelling** | Una historia, un gráfico fijo que cambia de forma por paso | Momento a momento sobre el eje de la entidad, y luego cómo se le atendió |
| 4 | **Consulta densa** | La tabla como cuerpo (explorador) | Lo que necesita quien revisa o corrige: transcripción que sigue al audio, extracción con su cita, todos los resultados con Aprobar / Corregir. Nada de la vista anterior se quita: baja aquí |
| 5 | **Tabla** | Cada cifra de la página con su `n`, `N` y % | Igual: una fila por paso con su cifra |

## 2. Modo dirección

- **Sin scroll** a 1440 × 900, 1280 × 800 y 390 × 844. `data-modo="direccion"`: `capturar.mjs` falla
  si no cabe. Rejilla 5 : 7, texto a la izquierda y gráfico a la derecha.
- **Titular = lo que pidió o lo que pasó, con su cifra.** Una entidad: motivo + monto
  («Cargo duplicado en factura: $480»). Agregados: la conclusión con su magnitud en palabras.
- **Bajada = cómo quedó**: el compromiso, o el desenlace. No un resumen genérico.
- **Estados** con punto de color (positivo, riesgo, cautela) y su ID: «Resolución aparente
  **resuelta** · A09».
- **3 cifras `n / N (%)`, cada una con su enlace «Ver por qué ↓» al paso que la explica.** Una
  escala (0–100) se escribe `72 / 100`, sin «%»: no es una proporción.
- **El gráfico es la entidad entera** (la llamada de 0:00 al final, la jornada del agente, la
  historia del cliente) con sus momentos numerados; cada momento lleva a su paso (o al audio en su
  segundo).
- «Ver como video» vive en el corte. La plantilla no lo trae porque el video lo produce otro
  pipeline; un botón que no hace nada no se pinta.

## 3. Los pasos

- **Texto a la izquierda, gráfico fijo a la derecha.** Rótulo con rombo numerado (el mismo número
  que en el gráfico), `m:ss · etiqueta` y contador `01 / 08` calculado.
- **Una entidad se cuenta momento a momento**: un paso por momento con cita (motivo, producto,
  sentimiento, riesgo, compromiso, cierre). Los momentos los cuenta la entidad, no el periodo: no se
  rellenan.
- El paso 1 dice lo que el titular todavía no dijo (el submotivo, si el titular ya nombra el motivo).
- **Cada paso**: titular que afirma, la cita, lo que se leyó con su ID, una cifra de contexto en
  el grupo (`n / N` de llamadas del grupo con lo mismo) y «Oír en m:ss» si hay audio.
- **Cambio de forma cuando cambia la pregunta.** De «qué pasó en la llamada» (`llamada`) a «cómo
  se le atendió» (`calidad`), con `notMerge`. Dentro de la misma forma, cambian énfasis y ventana.
- **Un acento por paso**, en lo que la frase nombra. Coral para el riesgo; el resto en contexto.
- Redondeo en palabras hacia abajo o con «casi»; el número exacto va en la cifra.

## 4. Formas de una entidad

**`llamada`**: el eje es el tiempo de la entidad.

- Onda pintada por quién habla (agente `--viz-1`, cliente `--viz-2`, sin voz `--viz-mute`). Con
  audio real, sus amplitudes por bin de 0.5 s. Sin audio, se genera de los turnos, y se dice en el pie.
- **Zoom por paso**: ventana de 60 s alrededor del segundo citado, en múltiplos de 10 s (20 s antes,
  40 después).
- El turno citado se resalta (lo demás al 22 %); en un paso de riesgo, la ventana se lava de coral.
- El segundo exacto se marca con una línea y su etiqueta `Riesgo · 3:10`.
- Momentos como rombos numerados: el del paso al 100 %, los demás al 35 %.
- **Paso de sentimiento**: vuelve a la entidad entera, atenúa la onda y dibuja inicio → punto
  crítico → cierre sobre el mismo eje.

**`calidad`**: una medida contra su piso y su meta, con sus partes.

- Barras horizontales sobre pista 0–100.
- Primer paso: la general en tinta contra piso (tenue) y meta (`--signal-positive`); las
  dimensiones en gris.
- Segundo paso: la dimensión más baja en coral, sin las líneas: las dimensiones no tienen meta propia,
  y el pie lo dice.

Otras entidades: un **agente** usa el eje de su periodo (días o llamadas) con sus momentos (mejor
llamada, peor, cambio de tendencia) y `calidad` contra la meta del equipo. Un **cliente** usa el eje
de su historia (contactos en el tiempo) con sus momentos (alta, reclamos, intención de baja).

## 5. Evidencia

- Toda afirmación sobre una entidad lleva su **cita con su segundo**: `4:10 · AGENTE`, el texto, y
  **subrayado lo que se leyó** (no la frase entera).
- Con audio: «Oír en m:ss» (en TRUTH, `CallPlayback`); cada rombo y cada momento del modo dirección
  lleva al audio a ese segundo.
- En agregados, una llamada del periodo cita lo que el paso afirma (ver paso 4 de `assets/reporte/`).
- Lo que se leyó va con su **ID** (`A02`, `X04`) para que quien corrige sepa qué analítico tocar.

## 6. Repaso de titulares (obligatorio)

Cada titular se relee **con su gráfico ya dibujado y contra el resto de los pasos**. En la ficha
real esto cambió dos cosas, y son el patrón:

- **El resumen automático no va de titular.** Afirmaba algo que el momento 5 desmentía (una
  cancelación todavía pendiente). El titular pasó a ser motivo + monto, y el compromiso, a la bajada.
- **«Resolución aparente», nunca «resuelta» a secas.** El analítico mide lo que parece al colgar;
  si hay un compromiso pendiente, el cierre dice «Resolución aparente: resuelta, con un ajuste
  pendiente».
- **Lo que dice una sola parte se atribuye**: «un plan que el cliente dice no haber pedido», no «que
  no pidió».
- **Destaca todo lo que el titular nombra**; si nombra algo que el gráfico no puede mostrar, la
  cifra del paso lo lleva.

## 7. El guion como datos

Los pasos son **datos puros**, sin markup: `frase` (afirma, una cifra ancla), `cifra` (clave a
`{ n, N, contexto }`), `t` (segundo), `turnos` (la cita), `lecturas` (campo, ID, valor) y el
estado del gráfico. La pantalla los pinta; el video los lee en el mismo orden. Una escena cuyos
pasos sólo existen en el HTML no tiene video. Frases que se puedan decir: cortas, sin paréntesis;
el `n / N (%)` exacto va en su campo, no dentro de la frase. Las cifras de un texto se rellenan
desde los datos (`{calidad.meta}`).

## 8. Qué no se copia nunca

Un reporte real se estudia por su forma. A una plantilla, un ejemplo o una skill no pasan su
transcripción, montos, nombres, IDs, audio ni capturas: se inventan datos equivalentes y se marcan
como ejemplo en el corte, en cada figura y en el pie.
