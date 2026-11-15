# Guion del reporte

Un solo guion alimenta los tres modos. Se escribe y se acuerda antes de código. Si un paso no
cabe en esta ficha, sobra o son dos.

```
Reporte:  <la conclusión en una frase, con su cifra>
Datos:    <origen · periodo · N total · "ejemplo" si lo es>
Tema:     claro | oscuro · plataforma: <tokens>

MODO DIRECCIÓN (una pantalla, sin scroll)
  Titular:  <la conclusión>                                   «Escalar es donde se pierden clientes»
  Cifras:   <3 × n / N (%), con su clave de datos>
  Gráfico:  <la forma ideal para la conclusión y por qué>     barras: tasa de baja por atención

SCROLLYTELLING (el porqué)
Paso 1 · <etiqueta corta>
  Afirma:   <titular que dice la conclusión del paso, no el tema>
  Forma:    <la ideal para ESTE dato, según dataviz>          sankey | barras | línea | …
  Resalta:  <qué se destaca y qué se atenúa>
  Cifra:    <n / N (%)> · clave: <"Origen>Destino" | "Nodo" | "total">
  Acento:   info | riesgo | ninguno

VIDEO NARRADO
  Locución = la frase de cada paso, en orden; la cifra entra cuando la voz la nombra.
  Apertura = titular del modo dirección; cierre = lo que el reporte no permite afirmar.
```

## Guion de una entidad (una llamada, un agente, un cliente)

En `assets/entidad/` el guion vive en `#datos` como datos puros, y la pantalla lo pinta:

```
MODO DIRECCIÓN
  Corte:     tipo e id · fecha · duración · grupo · agente
  Titular:   motivo + cifra                                   «Cargo duplicado en factura: $480»
  Bajada:    cómo quedó (el compromiso o el desenlace)
  Estados:   resolución aparente · sentimiento · riesgo, cada uno con su ID
  Cifras:    3, cada una con el paso que la explica

PASOS 1…k · momento a momento (un paso por momento con cita; no se rellenan)
  t, etq, turnos (la cita), subrayar (lo leído), frase, lecturas [campo, ID, valor], cifra de contexto

PASOS k+1… · cómo se le atendió (cambia la forma: llamada → calidad)
  calidad general contra piso y meta; luego la dimensión más baja
```

## Reglas del guion

- **3 a 7 pasos.** El primero orienta (qué es cada marca, cuánto es todo); el último dice lo que
  los datos no permiten afirmar y abre la exploración libre.
- **Titular = conclusión** («Escalar es donde se pierden clientes»), nunca «Análisis de
  escalaciones». Párrafo de dos o tres frases con la cifra en negrita.
- **Forma por paso, no por reporte.** Un flujo de muchos a muchos pide Sankey; comparar tasas pide
  barras ordenadas; una trayectoria pide línea. Cambiar de forma entre pasos es correcto cuando
  cambia el trabajo del dato; dentro de una misma forma, el gráfico no se mueve de sitio y sólo
  cambian énfasis, filtro y anotación.
- **Cada comparación lleva sus dos lados**: «35.7 % contra 7.9 %», no «35.7 %».
- **Destaca todo lo que el titular nombra**, y nada más.
- **Video:** ver `demo-studio` para la sincronía palabra por palabra y `hyperframes` para el render;
  la voz es el reloj, los visuales se acoplan a ella.
