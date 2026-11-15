---
name: deck-studio
description: El estándar de todo deck de venta, defensa de RFP, pitch o presentación (deck v6 de la defensa AMX, aprobado el 15-nov-2026). Guion primero (titular, lo que se ve, revelado, ASCII y nota por lámina) y matriz de cobertura contra el RFP o la agenda del cliente; una idea por lámina que se construye con revelado progresivo, números grandes, fondo por capítulo, réplica fiel de la UI real y copy desde el valor. Trae el motor genérico (un solo HTML sin red, pie de navegación con capítulos numerados y progreso por paso, sin riel lateral, respaldo con B, notas con N, ECharts incrustado), un build con candado (metanotas, competidores, proveedores, costo propio, frases en negativo, cifras sin fuente) y un QA en Chrome y WebKit a cuatro tamaños con captura a mitad y al final de cada paso. Usar siempre que pidan un deck, láminas, presentación, pitch, «deck de venta», «defensa», «presentación para el cliente», o rehacer un deck que salió genérico, denso, sin ritmo o con «AI slop».
---

# deck-studio

El usuario abre el deck una vez y está bien. Cada retrabajo de los decks AMX v3–v5 vino de saltarse una fase: se diseñó antes de tener guion, se repitieron mensajes, se llenó la pantalla de datos o se dejó una lámina sin contexto, se colaron metanotas y estados, y una animación que no arrancaba se «arregló» quitándola. Las fases van en orden y nadie ve nada antes de que la fase 4 pase.

Precedencia: lo que dice el usuario > la marca y la UI reales del producto > esta skill. Estándar visual de referencia: `speechlytics/docs/sales/amco/defensa-17nov/deck-v6/defensa-amx-v6.html` (abrirlo y navegarlo antes del primer deck); retro que lo originó: `deck-v5/retro/RETRO-ELIHU-15nov.md`.

## Fase 0 · Entrada

1. Leer lo que el cliente califica (RFP, guía de evaluación, agenda) y fijar el **orden del deck por el documento que califica**. Leer la marca (tokens, logos, fuentes), la UI real del producto y las cifras con su fuente. Detalle: [references/metodo.md](references/metodo.md) §1.
2. Preguntar sólo lo que de verdad falta (audiencia, duración, quién presenta, qué no puede decirse). El formato no se pregunta: un HTML local sin red.

## Fase 1 · Guion y cobertura (antes de cualquier HTML)

1. `guion.md`: por lámina, ID · capítulo, titular (y sus cambios por paso), lo que se ve, revelado paso a paso, boceto ASCII y nota del presentador. Formato: [plantilla/guion.md](plantilla/guion.md).
2. `COBERTURA.md`: agenda/temas → lámina dueña; requisitos obligatorios → lámina; **mensajes únicos** (cada uno una sola vez); cifras → fuente. Formato: [plantilla/COBERTURA.md](plantilla/COBERTURA.md).
3. Leer [references/reglas-duras.md](references/reglas-duras.md) y pasar el texto visible por `/copywriting` y `/humanizer`.
4. Visto bueno del usuario al guion (texto + ASCII). En decks grandes, prototipo de 4–5 láminas representativas antes del resto; el prototipo sólo navega lo construido (el motor lo garantiza).

## Fase 2 · Andamio

```bash
S=~/.agents/skills/deck-studio
cp -R $S/plantilla <carpeta-del-deck> && cp -R $S/motor <carpeta-del-deck>/motor
```

La copia del motor queda dentro del deck: el deck se reconstruye igual aunque la skill cambie. Luego:
- `deck.json`: título, idioma (`es-MX` coma de millares, `es-ES` punto), salida, capítulos (`caps`), respaldo, términos prohibidos del cliente (sus competidores, nombres retirados en la retro).
- `tema.css`: tokens y logos reales. `assets/`: logos e imágenes (se incrustan solos con `<img data-asset="x.svg">`).
- Borrar las láminas P01–P06 y R1 de la plantilla al reemplazarlas; las que no estén en `caps` hacen fallar el build.

## Fase 3 · Construir

Cada lámina en `laminas/<ID>.html`, `css/<ID>.css`, `js/<ID>.js` con su `NOTAS.<ID>`. Contrato y patrones (portada viva, caos → orden, lista + visual, título + ECharts, réplica + cursor, transformación, cierre con el motivo, respaldo): [references/patrones.md](references/patrones.md). Copiar el patrón de la plantilla o del v6 y adaptarlo.

- Una idea por lámina, construida con revelado (`data-p`, `data-solo`); ni muro de datos ni láminas sueltas.
- Título a la izquierda junto a su visual; arriba sólo si el visual llena la pantalla. Sin antetítulos: el capítulo vive en el pie.
- Cifra activa a 120–200 px, con contexto y `.fuente`; la proyección rotulada `cálculo`.
- Fondo por capítulo (`.oscuro`, `.noche`, `.piedra`).
- Réplica fiel de la UI real con espacio Demo y cursor, cuando el producto tiene pantallas.
- `node motor/build.mjs` tras cada tanda; `DECK_SOLO=P02,P05` para construir sólo unas.

## Fase 4 · QA (obligatoria; nadie ve el deck antes)

`bash motor/qa-todo.sh` → build con candado, animación por paso y diseño en Chrome y WebKit a 1920×1080, 1440×900, 1536×864 y 1280×720 (captura a mitad y al final de cada paso), respaldo, hojas de contacto y `qa/RESUMEN-QA.md`. Debe salir con 0: cero errores, cero peticiones externas, cero desbordes, recortes o texto tapado, cero animaciones que no arrancan. Luego **mirar las hojas de contacto**: la medición no ve un logo vacío ni una tabla angosta. Detalle: [references/qa.md](references/qa.md).

Una animación que no arranca se arregla (reflujo antes de encender lo que entra, estado inicial explícito); nunca se quita ni se cambia por un respaldo estático.

## Fase 5 · Entrega

Ruta clicable de `deck.html` y de `qa/RESUMEN-QA.md`, teclas (→ / espacio, ←, N notas, B respaldo, F pantalla completa, P oculta el pie) y, si hubo retro, `RETRO-ATENDIDA.md` (cada punto textual → qué se hizo → dónde). Si el usuario corrige el gusto, guardarlo como memoria de feedback y, si es regla general, sumarlo a `reglas-duras.md` y al candado.

## Video

Las notas son el guion de voz; el video sale con `hyperframes` y `video-storytelling` (la voz marca el ritmo). Mismas escenas, mismo mundo visual.

## Recursos

- `motor/`: `build.mjs` (un HTML sin red + candado), `base.css`, `pie.css`, `base.js`, `motor.js` (pie, revelado, respaldo, notas, escala), `fonts/` (Inter, Space Grotesk, JetBrains Mono, OFL), `vendor/echarts-5.5.1.min.js` (Apache 2.0), `qa-anim.py`, `qa.py`, `hoja.py`, `resumen.py`, `qa-todo.sh`.
- `plantilla/`: deck de muestra con datos ficticios (ORBE × Corporativo Demo, 6 láminas + respaldo) que construye y pasa el QA; su evidencia (resumen y hojas de contacto) en `evidencia-plantilla/`.
- `references/`: `metodo.md`, `reglas-duras.md`, `patrones.md`, `qa.md`.
