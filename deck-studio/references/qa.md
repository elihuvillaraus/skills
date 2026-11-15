# QA · la puerta antes de enseñar nada

`bash motor/qa-todo.sh` desde la carpeta del deck. Sale con 1 si cualquier prueba falla y escribe `qa/RESUMEN-QA.md`.

## Qué corre

1. **Build con candado** (`motor/build.mjs`): términos prohibidos, antetítulos, frases en negativo, «no es X, es Y», cifras sin fuente, láminas sin nota o huérfanas, pasos declarados contra usados, assets que faltan, recursos externos.
2. **Animación por paso** (`motor/qa-anim.py`): Chrome y WebKit (motor de Safari) a 1920×1080, 1440×900, 1536×864 y 1280×720, archivo local (`file://`). Entra a cada lámina desde el último paso de la anterior con →, como en vivo. En cada paso mide la opacidad de lo que entra a los 120 ms (debe ir a medias: la transición corrió) y al final (debe estar en 1), y captura a mitad (350 ms) y al final (2.6 s): las dos capturas deben diferir. La portada se prueba sólo con mitad ≠ final (su movimiento es continuo).
3. **Diseño** (`motor/qa.py`): mismas 8 combinaciones. Por paso: elementos fuera del lienzo, recortes por `overflow:hidden`, texto visible tapado por otro elemento visible (medido en reposo), contador correcto, errores y avisos de consola, peticiones fuera de `file:`/`data:`. Prueba el respaldo: B lo abre desde la lámina 2, recorre sus pasos y B regresa a la misma lámina y paso.
4. **Hojas de contacto** (`qa/hoja-*.png`): finales a 1920 en Chrome, finales a 1280 en WebKit, mitades a 1920 en Chrome.

## Después de que pase

- **Mirar las hojas de contacto** con el visor de imágenes, no sólo el resumen. La medición no ve un logo que no cargó, una tabla que no llena su ancho, un título con aire desperdiciado debajo ni un copy flojo. (En la plantilla, la primera hoja enseñó justo eso: el logo vacío y la tabla del respaldo angosta, con 0 hallazgos medidos.)
- Prueba de cinco segundos por lámina: ¿alguien ajeno dice qué afirma?
- Contra `COBERTURA.md`: cada punto con su dueña, ningún mensaje repetido.
- Si el deck es de alto riesgo, un crítico ciego (subagente `sonnet`, sólo con las hojas de contacto y estas reglas) nombra las tres láminas más flojas.

## Acotar mientras se itera

`QA_SIZES=1920x1080 QA_BROWSERS=chrome python3 motor/qa.py P05` (una lámina, un tamaño). `DECK_SOLO=P02,P05 node motor/build.mjs` (una tanda). La puerta completa corre antes de enseñar.

## Requisitos

Python 3 con `playwright` (y `playwright install webkit`), Google Chrome instalado, `pillow`, Node 18+.
