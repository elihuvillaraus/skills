# QA · deck.html

Archivo local (file://, sin servidor). Generado por `motor/qa-todo.sh`.

| Combinación | Pasos | Animación: fallas | Errores | Externas | Desbordes / recortes / tapados | Contador y respaldo |
| --- | --- | --- | --- | --- | --- | --- |
| chrome-1920x1080 | 16 | 0 | 0 | 0 | 0 | 0 |
| chrome-1440x900 | 16 | 0 | 0 | 0 | 0 | 0 |
| chrome-1536x864 | 16 | 0 | 0 | 0 | 0 | 0 |
| chrome-1280x720 | 16 | 0 | 0 | 0 | 0 | 0 |
| webkit-1920x1080 | 16 | 0 | 0 | 0 | 0 | 0 |
| webkit-1440x900 | 16 | 0 | 0 | 0 | 0 | 0 |
| webkit-1536x864 | 16 | 0 | 0 | 0 | 0 | 0 |
| webkit-1280x720 | 16 | 0 | 0 | 0 | 0 | 0 |

Veredicto: **PASA**

Capturas: `qa/anim/<nav>-<WxH>/<id>-p<k>-{mitad,final}.png`, `qa/<nav>-<WxH>/<id>-p<k>.png`; hojas de contacto `qa/hoja-*.png`.

Deck generado desde la skill el 15-nov-2026 (`cp -R plantilla` + `cp -R motor`) y probado con `bash motor/qa-todo.sh`: salida 0.
Después de la puerta, la etiqueta «Meta 600» de P04 se movió al inicio de la línea (se encimaba con «620»); P04 se volvió a probar en las 8 combinaciones: 0 fallas de animación, 0 hallazgos de diseño, 0 errores.

Controles negativos (la puerta debe fallar):
- Build con 12 defectos sembrados (nota faltante, lámina huérfana, competidor, frase en negativo, «no es X, es Y», antetítulo con clase y en mayúsculas, cifra sin fuente, pasos mal declarados, imagen de la red): los 12 detectados, salida 1.
- Pantalla: `transition:none` en el plan de P06 → `P06-p1 corrio=False`; gráfico encima del texto en P04 → 4 TAPADO.
