# Patrones de lámina (código vivo en `plantilla/`)

Cada patrón está implementado en la plantilla y en el deck v6 de AMX (`speechlytics/docs/sales/amco/defensa-17nov/deck-v6/src/`). Se copia y se adapta; no se reinventa.

## Contrato del motor

- `laminas/<ID>.html`: un `<section class="lam [oscuro|noche|piedra]" id="<ID>" data-pasos="N">`. Ids `P01`, `V13`, `R1`… (letras + número).
- **Revelado**: `data-p="k"` aparece desde el paso k y se queda; `data-solo="k"` se ve sólo en el paso k (visuales que se reemplazan, fuentes por paso). La `<section>` recibe la clase `p<k>` del paso actual para estilos por paso (`#P02.p2 .t1{opacity:0}`).
- `js/<ID>.js`: `MOD.<ID> = { draw(), enter(), leave(), paso(p, adelante) }` (todo opcional) y `NOTAS.<ID> = "…"` (obligatorio). `adelante` es falso al retroceder: ahí el estado se pone sin animar.
- Utilidades de `motor/base.js`: `$`, `later(fn, ms)` (se cancela al cambiar de lámina), `fmt(n)`, `rng(seed)`, `tok("--accent")`, `cuenta(el, hasta, ms)`, `grafica(el, opcion)` (ECharts en SVG con el tema).
- `css/<ID>.css`: estilos acotados con `#<ID>`.
- `deck.json`: `titulo`, `lang`, `salida`, `icono`, `caps` (`[número, capítulo, [ids]]`; número vacío para reto/ecosistema/cierre), `respaldo`, `prohibido`, `frasesPermitidas`.
- `tema.css`: tokens de la marca (`--brand`, `--accent`, `--accent-ink`, `--stone`, `--night`, `--viz-1…6`, fuentes).

## Patrones

| La idea es… | Patrón | En la plantilla | En el v6 |
| --- | --- | --- | --- |
| Abrir con la promesa | **Portada viva**: titular de 148 px, bajada, una escena que nunca se detiene (`requestAnimationFrame` en `enter`, se cancela en `leave`) | P01 (flujo de tickets por una lente) | V01 (onda de una llamada que enciende tres momentos) |
| Un reto de muchas combinaciones | **Caos → orden**: matriz de entidades × atributos; paso 1 las fichas giran y cambian; paso 2 se aquietan y entra la banda de la solución; el titular cambia | P02 | V02 (16 países) |
| Varias cifras de escala | **Lista + visual**: filas que se acumulan a la izquierda (la activa crece a 132 px), a la derecha la forma ideal de cada cifra con `data-solo` (puntos, bloques de años, barras, arco de un día), fuente por paso | P03 | V13 |
| Un resultado en el tiempo | **Título + gráfico ECharts** que se construye por paso: serie del antes, serie del después (el color sigue a la serie), meta; la cifra grande entra a la izquierda | P04 | — |
| Cómo se usa el producto | **Réplica + cursor**: pantalla real en HTML, el cursor se mueve y hace clic por paso, el panel se abre angostando la tabla (nunca tapándola) | P05 | V12 (inicio → explorador → ficha) |
| Un caso de éxito previo que evoluciona | **Transformación**: el caso ocupa la lámina, luego se encoge a la izquierda y la propuesta se arma a la derecha | — | V03 (Chile → TRUTH, 15 casos, modalidades) |
| Ecosistema | **Tres que resuelven + los que se conectan**, con pulso de datos entre ellos | — | V04 |
| Cerrar | **El motivo regresa** (la órbita, la onda) y el siguiente paso se revela | P06 | V20 |
| Detalle que sólo se abre si preguntan | **Respaldo** (tecla B): fuera del recorrido y del contador; B o Esc regresa a la misma lámina y paso | R1 | R1 |

## Gráficos

Antes de elegir la forma, leer la skill `dataviz` (`choosing-a-form.md`). Reglas que no se relajan: el color sigue a la entidad, nunca al paso; ningún número sin contexto; serie proyectada rotulada `cálculo`. ECharts sólo se incrusta si alguna lámina lo usa (`grafica(` o `echarts.` en su js); el resto se dibuja en SVG o HTML.
