# Guion de pasos

Se escribe y se acuerda antes de código. Si un paso no cabe en esta ficha, sobra o son dos.

```
Historia: <la frase que afirma, con su cifra>
Datos:    <origen · periodo · N total · "ejemplo" si lo es>
Forma:    <la que dio dataviz y por qué>
Tema:     claro | oscuro · plataforma: <tokens>

Paso 1 · <etiqueta corta>
  Afirma:   <titular que dice la conclusión, no el tema>      «Las fallas técnicas escalan cuatro veces más»
  Gráfico:  <qué cambia: resalta X, atenúa el resto, filtra, reordena, hace zoom>
  Cifra:    <n / N (%)> · clave de datos: <"Origen>Destino" | "Nodo" | "total">
  Acento:   info | riesgo | ninguno
```

## Reglas del guion

- **3 a 7 pasos.** El primero orienta (qué es cada marca, cuánto es todo); el último dice lo que el
  gráfico no permite afirmar y abre la exploración libre.
- **Titular = conclusión** («Escalar es donde se pierden clientes»), nunca «Análisis de escalaciones».
  Párrafo de dos o tres frases con la cifra en negrita, como en Claude Data.
- **Un cambio visual por paso.** Si el gráfico cambia de forma (barras → puntos) es otro gráfico:
  ponlo en otra escena o en otro paso con su propia transición, no en el mismo `setOption`.
- **El gráfico no se mueve de sitio entre pasos**; cambian énfasis, filtro y anotación. La
  posición es la memoria del lector.
- **Cada comparación lleva sus dos lados**: «31 % contra 7.9 %», no «31 %».
- **Voz (visual short):** el mismo guion; la frase de cada paso es la locución y la cifra entra en
  pantalla cuando la voz la nombra. Ver `demo-studio` para la sincronía palabra por palabra.
